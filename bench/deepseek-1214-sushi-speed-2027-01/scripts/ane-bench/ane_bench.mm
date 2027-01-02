// Time and error of the fixed projections of DeepSeek-V4.1-Flash on the Neural Engine (stage 2 of plan-ane.md).
// It uses the client of Splash 1.9.3 (runtime/ane/Program.mm, Apache 2.0), which build.sh compiles from a checkout of Splash.
//
// usage: ane_bench --data FILE [--layers 5] [--ops wq_a,wq_b,wo_a,wo_b,shared] [--tokens 1024,2048,4096] [--kinds int8,fp16,int8x]
//                  [--segment 0] [--count N] [--seconds S] [--start-file FILE]
//   --data     safetensors with the F32 weights of the layers
//   --kinds    int8: INT8 weights, FP16 values. fp16: both FP16. int8x: both INT8 (not for shared)
//   --segment  a matrix with more inputs than this runs as a sum of parts (0: never). Its use is in Splash: smaller parts are faster
//   --count    evaluations of each measurement
//   --seconds  repeat the whole list for this time, and print each round: the use beside a model server
//   --start-file  compile first, then write FILE.ready and wait for FILE
// One JSON line for each measurement on stdout. "calls" says how many calls the whole projection needs for these tokens.
#include "AwakeClock.hpp"
#include "ane/Program.hpp"

#import <Accelerate/Accelerate.h>
#import <Foundation/Foundation.h>

#include <algorithm>
#include <cmath>
#include <condition_variable>
#include <cstdio>
#include <cstring>
#include <fstream>
#include <iostream>
#include <map>
#include <mutex>
#include <random>
#include <sstream>
#include <thread>

using namespace splash;
using ane::Surface;
using Element = ane::Surface::Element;

namespace {

constexpr uint32_t kChecked = 128; // tokens compared with the 32-bit result

std::vector<std::string> split(const std::string &text) {
  std::vector<std::string> out;
  std::stringstream in(text);
  for (std::string part; std::getline(in, part, ',');) out.push_back(part);
  return out;
}

struct Tensor final {
  std::vector<uint32_t> shape;
  std::vector<float> values;
};

// The F32 tensors of a safetensors file, read one at a time.
class Weights final {
public:
  explicit Weights(const std::string &path) : file_(path, std::ios::binary) {
    uint64_t size = 0;
    if (!file_.read(reinterpret_cast<char *>(&size), 8)) throw std::runtime_error("cannot read " + path);
    NSMutableData *text = [NSMutableData dataWithLength:size];
    file_.read(static_cast<char *>(text.mutableBytes), static_cast<std::streamsize>(size));
    header_ = [NSJSONSerialization JSONObjectWithData:text options:0 error:nil];
    if (!header_) throw std::runtime_error("no header in " + path);
    base_ = 8 + size;
  }
  Tensor read(const std::string &name) {
    NSDictionary *entry = header_[@(name.c_str())];
    if (!entry || ![entry[@"dtype"] isEqual:@"F32"]) throw std::runtime_error("no F32 tensor " + name);
    Tensor out;
    size_t count = 1;
    for (NSNumber *dimension in entry[@"shape"]) {
      out.shape.push_back(dimension.unsignedIntValue);
      count *= dimension.unsignedIntValue;
    }
    out.values.resize(count);
    file_.seekg(static_cast<std::streamoff>(base_ + [entry[@"data_offsets"][0] unsignedLongLongValue]));
    if (!file_.read(reinterpret_cast<char *>(out.values.data()), static_cast<std::streamsize>(count * 4)))
      throw std::runtime_error("short tensor " + name);
    return out;
  }

private:
  std::ifstream file_;
  NSDictionary *header_ = nil;
  uint64_t base_ = 0;
};

// The weights.bin of a program: a header, then a record of 64 bytes and the data of each constant.
class Blob final {
public:
  Blob() : bytes_(64) {}
  // Returns the offset for MIL. type: 1 fp16, 4 int8.
  uint64_t add(const void *data, uint64_t size, uint32_t type) {
    const uint64_t record = (bytes_.size() + 63) / 64 * 64, start = record + 64;
    bytes_.resize(start + size);
    const auto put = [&](uint64_t offset, auto value) { std::memcpy(bytes_.data() + offset, &value, sizeof value); };
    put(record, uint32_t{0xdeadbeef});
    put(record + 4, type);
    put(record + 8, size);
    put(record + 16, start);
    std::memcpy(bytes_.data() + start, data, size);
    put(0, ++count_);
    put(4, uint32_t{2});
    return record;
  }
  [[nodiscard]] const std::vector<uint8_t> &bytes() const { return bytes_; }

private:
  std::vector<uint8_t> bytes_;
  uint32_t count_ = 0;
};

// outputs x inputs of each group; `groups` of them one after the other.
struct Matrix final {
  uint32_t groups, outputs, inputs;
  std::vector<float> values;
};

// One call of the Neural Engine. gate and up are empty in a plain projection.
struct Operation final {
  std::string name;
  uint32_t calls; // calls for the whole projection
  Matrix down;
  std::optional<Matrix> gate, up;
  [[nodiscard]] uint32_t inputs() const { return gate ? gate->inputs : down.groups * down.inputs; }
  [[nodiscard]] uint32_t outputs() const { return down.groups * down.outputs; }
};

// Keeps `outputs` rows, or `groups` groups, from the start of a tensor of [outputs, inputs] or [groups, outputs, inputs].
Matrix matrix(Tensor tensor, uint32_t outputs, uint32_t inputs, uint32_t groups = 1) {
  const uint64_t count = uint64_t{groups} * outputs * inputs;
  if (tensor.values.size() < count) throw std::runtime_error("a tensor is too small");
  // bento writes [inputs, outputs] when the last dimension is not the inputs.
  const uint32_t rows = tensor.shape[tensor.shape.size() - 2], columns = tensor.shape.back();
  Matrix out{groups, outputs, inputs, {}};
  if (columns == inputs && rows >= outputs) {
    for (uint32_t g = 0; g < groups; ++g) {
      const float *from = tensor.values.data() + uint64_t{g} * rows * columns;
      out.values.insert(out.values.end(), from, from + uint64_t{outputs} * inputs);
    }
    return out;
  }
  throw std::runtime_error("a tensor has another shape: " + std::to_string(rows) + " x " + std::to_string(columns));
}

Operation operation(Weights &weights, const std::string &name, const std::string &layer) {
  const std::string attention = "layers." + layer + ".attn.", shared = "layers." + layer + ".ffn.shared_experts.";
  // An IOSurface has at most 16,384 rows, and some compilers stop there too: wq_b and wo_a run as two halves.
  if (name == "wq_a") return {name, 1, matrix(weights.read(attention + "wq_a"), 1280, 5120), {}, {}};
  if (name == "wq_b") return {name, 2, matrix(weights.read(attention + "wq_b"), 16384, 1280), {}, {}};
  if (name == "wo_a") return {name, 2, matrix(weights.read(attention + "wo_a"), 1024, 4096, 4), {}, {}};
  if (name == "wo_b") return {name, 1, matrix(weights.read(attention + "wo_b"), 5120, 8192), {}, {}};
  if (name == "shared")
    return {name, 1, matrix(weights.read(shared + "w2"), 5120, 2304), matrix(weights.read(shared + "w1"), 2304, 5120),
            matrix(weights.read(shared + "w3"), 2304, 5120)};
  throw std::invalid_argument("no operation " + name);
}

std::string number(double value) {
  char text[32];
  std::snprintf(text, sizeof text, "%a", value);
  return std::string("fp16(") + text + ")";
}
std::string tensorType(const std::string &type, uint32_t channels, uint32_t tokens) {
  return "tensor<" + type + ", [1, " + std::to_string(channels) + ", 1, " + std::to_string(tokens) + "]>";
}
std::string strides(const Surface &surface, uint32_t channels) {
  const uint64_t stride = surface.strideBytes / (surface.element == Element::Int8 ? 1 : 2);
  return "[" + std::to_string(stride * channels) + ", " + std::to_string(stride) + ", " + std::to_string(stride) + ", 1]";
}
std::string bufferType(const Surface &surface, uint32_t channels, uint32_t tokens) {
  return std::string("tensor_buffer<") + Surface::milType(surface.element) + ", shape=[1, " + std::to_string(channels) + ", 1, " +
         std::to_string(tokens) + "], strides=" + strides(surface, channels) + ", interleave_factors=[1, 1, 1, 1]>";
}

// A convolution of 1x1 with the matrix as its constant weights. INT8 has one scale for each output.
std::string convolution(const Matrix &m, const std::string &name, const std::string &input, uint32_t tokens, bool int8, Blob &blob) {
  const uint32_t rows = m.groups * m.outputs;
  const std::string shape = "[" + std::to_string(rows) + ", " + std::to_string(m.inputs) + ", 1, 1]", w = name + "_w";
  const auto constant = [](const std::string &type, const std::string &label, uint64_t offset) {
    return type + "(BLOBFILE(path = string(\"@model_path/weights.bin\"), offset = uint64(" + std::to_string(offset) + ")))" + label;
  };
  std::string text;
  if (int8) {
    std::vector<int8_t> codes(m.values.size());
    const uint32_t block = m.inputs;
    std::vector<_Float16> scales(codes.size() / block);
    for (uint64_t k = 0; k < scales.size(); ++k) {
      const float *from = m.values.data() + k * block;
      float peak = 0;
      vDSP_maxmgv(from, 1, &peak, block);
      scales[k] = _Float16(std::max(peak / 127, 1e-7f));
      const float inverse = 1 / float(scales[k]);
      for (uint32_t i = 0; i < block; ++i) codes[k * block + i] = int8_t(std::clamp(std::nearbyint(from[i] * inverse), -127.0f, 127.0f));
    }
    const std::string data = "tensor<int8, " + shape + ">", scale = "tensor<fp16, [" + std::to_string(rows) + ", 1, 1, 1]>";
    const uint64_t dataAt = blob.add(codes.data(), codes.size(), 4), scaleAt = blob.add(scales.data(), scales.size() * 2, 1);
    text = "        tensor<fp16, " + shape + "> " + w + " = constexpr_blockwise_shift_scale(data = " + constant(data, "", dataAt) + ", scale = " +
           constant(scale, "", scaleAt) + ")[name = string(\"" + w + "\")];\n";
  } else {
    std::vector<_Float16> half(m.values.begin(), m.values.end());
    text = "        tensor<fp16, " + shape + "> " + w + " = const()[name = string(\"" + w + "\"), val = " +
           constant("tensor<fp16, " + shape + ">", "", blob.add(half.data(), half.size() * 2, 1)) + "];\n";
  }
  return text + "        " + tensorType("fp16", rows, tokens) + " " + name +
         " = conv(dilations = tensor<int32, [2]>([1, 1]), groups = int32(" + std::to_string(m.groups) +
         "), pad = tensor<int32, [4]>([0, 0, 0, 0]), pad_type = string(\"valid\"), strides = tensor<int32, [2]>([1, 1]), weight = " + w +
         ", x = " + input + ");\n";
}

// The projection, in parts of `segment` inputs when it has more. `input` has the inputs of the matrix.
std::string projection(const Matrix &m, const std::string &name, const std::string &input, uint32_t tokens, bool int8, uint32_t segment, Blob &blob) {
  if (!segment || m.groups > 1 || m.inputs <= segment) return convolution(m, name, input, tokens, int8, blob);
  std::string text, total;
  for (uint32_t begin = 0; begin < m.inputs; begin += segment) {
    const uint32_t width = std::min(segment, m.inputs - begin);
    const std::string part = name + "_p" + std::to_string(begin / segment), sum = name + "_s" + std::to_string(begin / segment);
    Matrix cut{1, m.outputs, width, {}};
    for (uint32_t row = 0; row < m.outputs; ++row) {
      const float *from = m.values.data() + uint64_t{row} * m.inputs + begin;
      cut.values.insert(cut.values.end(), from, from + width);
    }
    text += "        " + tensorType("fp16", width, tokens) + " " + part + "_x = slice_by_size(x = " + input + ", begin = tensor<int32, [4]>([0, " +
            std::to_string(begin) + ", 0, 0]), size = tensor<int32, [4]>([1, " + std::to_string(width) + ", 1, " + std::to_string(tokens) + "]));\n" +
            convolution(cut, part, part + "_x", tokens, int8, blob);
    const bool last = begin + width == m.inputs;
    if (!total.empty())
      text += "        " + tensorType("fp16", m.outputs, tokens) + " " + (last ? name : sum) + " = add(x = " + total + ", y = " + part + ");\n";
    total = total.empty() ? part : sum;
  }
  return text;
}

// y = m x, over the first kChecked tokens, in 32 bits. x is [inputs, kChecked].
std::vector<float> product(const Matrix &m, const std::vector<float> &x) {
  std::vector<float> y(uint64_t{m.groups} * m.outputs * kChecked);
  for (uint32_t g = 0; g < m.groups; ++g)
    cblas_sgemm(CblasRowMajor, CblasNoTrans, CblasNoTrans, int(m.outputs), int(kChecked), int(m.inputs), 1,
                m.values.data() + uint64_t{g} * m.outputs * m.inputs, int(m.inputs), x.data() + uint64_t{g} * m.inputs * kChecked, int(kChecked), 0,
                y.data() + uint64_t{g} * m.outputs * kChecked, int(kChecked));
  return y;
}

class Measurement final {
public:
  Measurement(metal::MetalBackend &backend, const Operation &op, const std::string &layer, const std::string &kind, uint32_t tokens, uint32_t segment)
      : layer_(layer), kind_(kind), tokens_(tokens), segment_(segment), name_(op.name), calls_(op.calls), event_(backend.newSharedEvent()) {
    const bool int8x = kind == "int8x";
    x_ = Surface::create(backend, op.inputs(), tokens, int8x ? Element::Int8 : Element::Float16);
    y_ = Surface::create(backend, op.outputs(), tokens, Element::Float16);
    fill(op);
    Blob blob;
    const bool int8 = kind != "fp16";
    std::string body = "        " + tensorType(Surface::milType(x_.element), op.inputs(), tokens) + " xt = tensor_buffer_to_tensor<ios17>(input = x);\n";
    std::string input = "xt";
    if (int8x) {
      body += "        " + tensorType("fp16", op.inputs(), tokens) + " xd = dequantize(input = xt, scale = " + number(unit_) + ");\n";
      input = "xd";
    }
    if (op.gate) {
      const uint32_t middle = op.gate->outputs;
      body += projection(*op.gate, "g", input, tokens, int8, segment, blob) + projection(*op.up, "u", input, tokens, int8, segment, blob);
      const auto line = [&](const std::string &name, const std::string &expression) {
        body += "        " + tensorType("fp16", middle, tokens) + " " + name + " = " + expression + ";\n";
      };
      // silu(g) = g/2 (1 + tanh(g/2)), as Splash writes it: the sigmoid of the Neural Engine is too coarse for small values.
      line("gh", "mul(x = g, y = " + number(0.5) + ")");
      line("th", "tanh(x = gh)");
      line("tp", "add(x = th, y = " + number(1) + ")");
      line("si", "mul(x = gh, y = tp)");
      line("h", "mul(x = si, y = u)");
      input = "h";
    }
    body += projection(op.down, "yt", input, tokens, int8, segment, blob);
    const std::string mil = "program(1.3)\n{\n    func f<ios18>(" + bufferType(x_, op.inputs(), tokens) + " x) {\n" + body + "        " +
                            bufferType(y_, op.outputs(), tokens) +
                            " y = tensor_to_tensor_buffer<ios17>(input = yt, interleave_factors = tensor<uint8, [4]>([1, 1, 1, 1]), strides = "
                            "tensor<int64, [4]>(" + strides(y_, op.outputs()) + "));\n    } -> (y);\n}\n";
    const auto start = AwakeClock::now();
    const char *cache = std::getenv("ANE_BENCH_CACHE");
    program_ = std::make_unique<ane::Program>(mil, blob.bytes(), ane::Program::Limits{std::chrono::seconds(120), {}},
                                              cache ? std::filesystem::path(cache) : ane::cacheDirectory() / "bench");
    compileS_ = millisecondsSince(start) / 1000;
    weightsMb_ = double(blob.bytes().size()) / 1e6;
    binding_.emplace(program_->bind(program_->procedure("f"), std::vector<Surface>{x_}, y_));
    inputs_ = op.inputs();
    outputs_ = op.outputs();
  }

  void run(uint32_t count, int round) {
    const double began = [NSDate date].timeIntervalSince1970;
    std::vector<double> alone;
    for (uint32_t n = 0; n < count; ++n) alone.push_back(evaluate(1));
    std::ranges::sort(alone);
    const double queued = evaluate(count) / count;
    std::printf("{\"op\": \"%s\", \"layer\": \"%s\", \"kind\": \"%s\", \"tokens\": %u, \"segment\": %u, \"calls\": %u, \"round\": %d, \"count\": %u, \"ms\": %.4f, "
                "\"ms_min\": %.4f, \"ms_queued\": %.4f, \"error\": %.6f, \"compile_s\": %.2f, \"weights_mb\": %.1f, \"data_mb\": %.1f, \"wall_start\": %.3f, \"wall_end\": %.3f}\n",
                name_.c_str(), layer_.c_str(), kind_.c_str(), tokens_, segment_, calls_, round, count, alone[alone.size() / 2], alone.front(), queued, error(),
                compileS_, weightsMb_, double(tokens_) * (inputs_ * (x_.element == Element::Int8 ? 1 : 2) + outputs_ * 2.0) / 1e6,
                began, [NSDate date].timeIntervalSince1970);
    std::fflush(stdout);
  }

private:
  // Normal values, so that a projection adds as many terms as with a real prompt. The real prompt is stage 3.
  void fill(const Operation &op) {
    std::mt19937 random(42);
    std::normal_distribution<float> normal;
    const uint32_t inputs = op.inputs();
    std::vector<float> x(uint64_t{inputs} * kChecked);
    for (float &value : x) value = normal(random);
    if (x_.element == Element::Int8) {
      const float peak = std::fabs(*std::ranges::max_element(x, {}, [](float v) { return std::fabs(v); }));
      unit_ = float(_Float16(peak / 127));
    }
    for (uint32_t row = 0; row < inputs; ++row)
      for (uint32_t token = 0; token < tokens_; ++token) {
        const float value = x[uint64_t{row} * kChecked + token % kChecked];
        auto *line = static_cast<uint8_t *>(x_.buffer.contents()) + uint64_t{row} * x_.strideBytes;
        if (x_.element == Element::Int8) reinterpret_cast<int8_t *>(line)[token] = int8_t(std::clamp(std::nearbyint(value / unit_), -127.0f, 127.0f));
        else reinterpret_cast<_Float16 *>(line)[token] = _Float16(value);
      }
    if (op.gate) {
      std::vector<float> gate = product(*op.gate, x), up = product(*op.up, x);
      for (size_t i = 0; i < gate.size(); ++i) gate[i] = gate[i] / (1 + std::exp(-gate[i])) * up[i];
      x = std::move(gate);
    }
    expected_ = product(op.down, x);
  }

  // The relative error, over the first and the last tokens. Not finite when a value of the output is not.
  double error() const {
    double difference = 0, size = 0;
    for (uint32_t row = 0; row < outputs_; ++row) {
      const auto *line = reinterpret_cast<const _Float16 *>(static_cast<const uint8_t *>(y_.buffer.contents()) + uint64_t{row} * y_.strideBytes);
      for (uint32_t token = 0; token < 2 * kChecked; ++token) {
        const uint32_t at = token < kChecked ? token : tokens_ - 2 * kChecked + token;
        const double right = expected_[uint64_t{row} * kChecked + at % kChecked], got = double(line[at]);
        difference += (got - right) * (got - right);
        size += right * right;
      }
    }
    return std::sqrt(difference / size);
  }

  // Milliseconds from the start signal to the end of `count` evaluations in the queue.
  double evaluate(uint32_t count) {
    struct State final {
      std::mutex mutex;
      std::condition_variable changed;
      uint32_t left;
      bool failed = false;
    };
    const auto state = std::make_shared<State>();
    state->left = count;
    const uint64_t go = ++value_;
    for (uint32_t n = 0; n < count; ++n) {
      const uint64_t wait = value_, signal = ++value_;
      program_->enqueue(*binding_, event_, wait, signal, [state](bool success) {
        std::lock_guard lock(state->mutex);
        state->failed |= !success;
        --state->left;
        state->changed.notify_all();
      });
    }
    const auto start = AwakeClock::now();
    event_.signal(go);
    std::unique_lock lock(state->mutex);
    if (!state->changed.wait_for(lock, std::chrono::seconds(20), [&] { return state->left == 0; })) throw std::runtime_error(name_ + ": no answer in 20 s");
    if (state->failed) throw std::runtime_error(name_ + ": an evaluation failed");
    return millisecondsSince(start);
  }

  std::string layer_, kind_;
  uint32_t tokens_, segment_;
  std::string name_;
  uint32_t calls_, inputs_ = 0, outputs_ = 0;
  float unit_ = 1;
  Surface x_, y_;
  std::vector<float> expected_;
  metal::SharedEvent event_;
  std::unique_ptr<ane::Program> program_;
  std::optional<ane::Program::Binding> binding_;
  uint64_t value_ = 0;
  double compileS_ = 0, weightsMb_ = 0;
};

} // namespace

int main(int argc, char **argv) {
  @autoreleasepool {
    std::map<std::string, std::string> options{{"--layers", "5"}, {"--ops", "wq_a,wq_b,wo_a,wo_b,shared"}, {"--tokens", "1024,2048,4096"},
                                               {"--kinds", "int8,fp16,int8x"}, {"--count", "20"}, {"--segment", "0"}, {"--seconds", "0"}, {"--start-file", ""}, {"--data", ""}};
    for (int i = 1; i < argc; i += 2) {
      if (i + 1 == argc || !options.contains(argv[i])) {
        std::cerr << "ane_bench: unknown or incomplete option " << argv[i] << "\n";
        return 64;
      }
      options[argv[i]] = argv[i + 1];
    }
    int failures = 0;
    try {
      if (const auto reason = ane::unavailable()) throw std::runtime_error(*reason);
      metal::MetalBackend backend;
      Weights weights(options["--data"]);
      const auto count = uint32_t(std::stoul(options["--count"]));
      const auto segment = uint32_t(std::stoul(options["--segment"]));
      const double seconds = std::stod(options["--seconds"]);
      std::vector<std::unique_ptr<Measurement>> kept;
      for (const std::string &layer : split(options["--layers"]))
        for (const std::string &name : split(options["--ops"])) {
          const Operation op = operation(weights, name, layer);
          for (const std::string &kind : split(options["--kinds"])) {
            if (kind == "int8x" && op.gate) continue;
            for (const std::string &tokens : split(options["--tokens"])) {
              try {
                auto one = std::make_unique<Measurement>(backend, op, layer, kind, uint32_t(std::stoul(tokens)), segment);
                if (seconds > 0) kept.push_back(std::move(one));
                else one->run(count, 0);
              } catch (const std::exception &error) {
                ++failures;
                std::cerr << "ane_bench: " << name << " " << kind << " " << tokens << ": " << error.what() << "\n";
              }
            }
          }
        }
      if (!options["--start-file"].empty()) {
        std::ofstream(options["--start-file"] + ".ready") << "ready\n";
        while (!std::filesystem::exists(options["--start-file"])) std::this_thread::sleep_for(std::chrono::milliseconds(20));
      }
      const auto start = AwakeClock::now();
      for (int round = 1; millisecondsSince(start) < seconds * 1000; ++round)
        for (const auto &one : kept) one->run(count, round);
    } catch (const std::exception &error) {
      std::cerr << "ane_bench: " << error.what() << "\n";
      return 1;
    }
    return failures ? 2 : 0;
  }
}
