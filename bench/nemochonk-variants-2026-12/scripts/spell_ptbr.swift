// Words of stdin that the macOS pt_BR spell checker rejects. Input: one "<id>\t<text>" per line.
// Output: one "<id>\t<word>" per rejected word. Build: swiftc scripts/spell_ptbr.swift -o <file>
import AppKit
let checker = NSSpellChecker.shared
while let line = readLine() {
    let parts = line.split(separator: "\t", maxSplits: 1).map(String.init)
    guard parts.count == 2 else { continue }
    let text = parts[1] as NSString
    var at = 0
    while at < text.length {
        let r = checker.checkSpelling(of: parts[1], startingAt: at, language: "pt_BR", wrap: false,
                                      inSpellDocumentWithTag: 0, wordCount: nil)
        if r.length == 0 || r.location == NSNotFound { break }
        print("\(parts[0])\t\(text.substring(with: r))")
        at = r.location + r.length
    }
}
