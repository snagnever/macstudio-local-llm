// Run the text functions of a Core ML package of EmbeddingGemma 2 on the Neural Engine. ane_server.py starts it.
//
// usage: ane_worker <package folder> <compiled model>          serve calls from stdin, answers to stdout, in order
//        ane_worker <package folder> <compiled model> plan <function>...   print the device of each operation
// A call, in little-endian UInt32: length of the name, the name (bytes), number of texts, the length of each text, all token
// ids. No text: only load the function. The answer: status (0 is good), then 768 Float32 for each text.
// The masks and the pooling follow README.md and manifest.json of the package.
import CoreML
import Foundation

let args = CommandLine.arguments
let package = URL(fileURLWithPath: args[1]), compiled = URL(fileURLWithPath: args[2])
let width = 512, dims = 768, blocked = Float16(-10000)
func log(_ text: String) { FileHandle.standardError.write((text + "\n").data(using: .utf8)!) }

if !FileManager.default.fileExists(atPath: compiled.path) {
    let start = Date()
    let made = try await MLModel.compileModel(at: package.appendingPathComponent("EmbeddingGemma2Text.mlpackage"))
    try FileManager.default.moveItem(at: made, to: compiled)
    log("compiled the package in \(Date().timeIntervalSince(start)) s")
}
func configuration(_ name: String) -> MLModelConfiguration {
    let c = MLModelConfiguration()
    c.computeUnits = .cpuAndNeuralEngine
    c.functionName = name
    return c
}

if args.count > 4, args[3] == "plan" {
    for name in args[4...] {
        let plan = try await MLComputePlan.load(contentsOf: compiled, configuration: configuration(name))
        guard case .program(let program) = plan.modelStructure, let main = program.functions[name] ?? program.functions["main"]
        else { fatalError("no function \(name)") }
        var count: [String: Int] = [:], cost: [String: Double] = [:]
        func visit(_ block: MLModelStructure.Program.Block) {
            for op in block.operations {
                if let use = plan.deviceUsage(for: op) {
                    let device: String
                    switch use.preferred {
                    case .cpu: device = "cpu"
                    case .gpu: device = "gpu"
                    case .neuralEngine: device = "neural engine"
                    @unknown default: device = "unknown"
                    }
                    count[device, default: 0] += 1
                    cost[device, default: 0] += plan.estimatedCost(of: op)?.weight ?? 0
                }
                op.blocks.forEach(visit)
            }
        }
        visit(main.block)
        print(name, "operations:", count, "share of the estimated cost:", cost)
    }
    exit(0)
}

let table = try Data(contentsOf: package.appendingPathComponent("embeddings.bf16"), options: .alwaysMapped)

/// One loaded function and its free sets of input arrays.
final class Function {
    let model: MLModel, size: Int, slots: Int, inputs: [String: [Int]]
    private var free: [[String: MLMultiArray]] = []
    private let lock = NSLock()

    init(_ name: String) throws {
        model = try MLModel(contentsOf: compiled, configuration: configuration(name))
        inputs = model.modelDescription.inputDescriptionsByName.mapValues { $0.multiArrayConstraint!.shape.map(\.intValue) }
        size = inputs["inputs_embeds"]![1]
        slots = inputs["pool"]![0]
    }

    func take() throws -> [String: MLMultiArray] {
        lock.lock()
        defer { lock.unlock() }
        if let set = free.popLast() { return set }
        return try inputs.mapValues { try MLMultiArray(shape: $0.map { NSNumber(value: $0) }, dataType: .float16) }
    }

    func give(_ set: [String: MLMultiArray]) {
        lock.lock()
        free.append(set)
        lock.unlock()
    }

    func fill(_ set: [String: MLMultiArray], _ texts: [[UInt32]]) {
        func pointer(_ key: String) -> UnsafeMutablePointer<Float16>? {
            guard let array = set[key] else { return nil }
            let p = array.dataPointer.bindMemory(to: Float16.self, capacity: array.count)
            p.update(repeating: key.hasSuffix("_bias") ? blocked : 0, count: array.count)
            return p
        }
        let rows = pointer("inputs_embeds")!, pool = pointer("pool")!
        let global = pointer("global_bias"), local = pointer("local_bias"), band = pointer("band_bias"), key = pointer("key_bias")
        var begin = 0
        var ranges: [Range<Int>] = []
        table.withUnsafeBytes { raw in
            let source = raw.bindMemory(to: UInt16.self)
            let scale = Float(width).squareRoot()
            for (slot, text) in texts.enumerated() {
                for (i, id) in text.enumerated() {
                    let from = source.baseAddress! + Int(id) * width, to = rows + (begin + i) * width
                    for d in 0..<width { to[d] = Float16(Float(bitPattern: UInt32(from[d]) << 16) * scale) }
                    pool[slot * size + begin + i] = key == nil ? 1 / Float16(text.count) : 0x1p-10
                }
                ranges.append(begin..<begin + text.count)
                begin += text.count
            }
        }
        // A row after the last text sees only itself. A long function has one text, and there the text owns every rule.
        for r in begin..<max(begin, size) { ranges.append(r..<r + 1) }
        for range in ranges {
            for r in range {
                if let global { (global + r * size + range.lowerBound).update(repeating: 0, count: range.count) }
                let low = max(range.lowerBound, r - 512), high = min(range.upperBound, r + 513)
                if let local { (local + r * size + low).update(repeating: 0, count: high - low) }
                if let band { (band + r * 1536 + low - ((r / 512) * 512 - 512)).update(repeating: 0, count: high - low) }
            }
        }
        if let key { key.update(repeating: 0, count: begin) }
    }

    func run(_ texts: [[UInt32]]) throws -> Data {
        guard texts.count <= slots, texts.reduce(0, { $0 + $1.count }) <= size else { throw CocoaError(.coderInvalidValue) }
        let set = try take()
        defer { give(set) }
        fill(set, texts)
        let output = try model.prediction(from: MLDictionaryFeatureProvider(dictionary: set))
        let array = output.featureValue(for: "embedding")!.multiArrayValue!
        let step = array.strides[0].intValue
        var data = Data(capacity: texts.count * dims * 4)
        array.withUnsafeBytes { raw in
            for slot in 0..<texts.count { data.append(contentsOf: raw[(slot * step * 4)..<(slot * step * 4 + dims * 4)]) }
        }
        return data
    }
}

func read(_ count: Int) -> [UInt32]? {
    var out = [UInt32](repeating: 0, count: count)
    let got = out.withUnsafeMutableBytes { fread($0.baseAddress!, 4, count, stdin) }
    return got == count ? out : nil
}

var functions: [String: Function] = [:]
let work = DispatchQueue(label: "work", attributes: .concurrent), writer = DispatchQueue(label: "writer")
let room = DispatchSemaphore(value: 2)  // two calls at a time: one prepares its input while the other computes
while let head = read(1) {
    var name = [UInt8](repeating: 0, count: Int(head[0]))
    guard fread(&name, 1, name.count, stdin) == name.count, let count = read(1), let lengths = read(Int(count[0])) else { break }
    let texts = lengths.map { read(Int($0))! }, key = String(decoding: name, as: UTF8.self)
    if functions[key] == nil {
        let start = Date()
        do { functions[key] = try Function(key) } catch { log("\(key): \(error)") }
        log("loaded \(key) in \(Date().timeIntervalSince(start)) s")
    }
    let function = functions[key], done = DispatchSemaphore(value: 0)
    var answer: Data?
    room.wait()
    work.async {
        if texts.isEmpty { answer = function == nil ? nil : Data() } else {
            do { answer = try function?.run(texts) } catch { log("\(key): \(error)") }
        }
        room.signal()
        done.signal()
    }
    writer.async {
        done.wait()
        var status: UInt32 = answer == nil ? 1 : 0
        fwrite(&status, 4, 1, stdout)
        answer?.withUnsafeBytes { _ = fwrite($0.baseAddress, 1, $0.count, stdout) }
        fflush(stdout)
    }
}
writer.sync {}
