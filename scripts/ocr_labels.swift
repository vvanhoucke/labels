import AppKit
import CoreGraphics
import Foundation
import Vision

struct ManifestEntry: Decodable {
    let id: String
    let path: String
}

struct OcrLine: Encodable {
    let t: String
    let c: Double
    let y: Double
    let h: Double
}

struct OcrRecord: Encodable {
    let id: String
    let w: Int
    let h: Int
    let colors: [String]
    let lines: [OcrLine]
}

func extractDominantColors(from cgImage: CGImage) -> [String] {
    let size = 24
    let bytesPerPixel = 4
    let bytesPerRow = size * bytesPerPixel
    var rawData = [UInt8](repeating: 0, count: size * bytesPerRow)
    guard let colorSpace = CGColorSpace(name: CGColorSpace.sRGB),
          let context = CGContext(
              data: &rawData,
              width: size,
              height: size,
              bitsPerComponent: 8,
              bytesPerRow: bytesPerRow,
              space: colorSpace,
              bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue
          )
    else {
        return ["#E8DFD1"]
    }
    context.interpolationQuality = .medium
    context.draw(cgImage, in: CGRect(x: 0, y: 0, width: size, height: size))

    var buckets: [UInt32: (count: Int, rSum: Int, gSum: Int, bSum: Int)] = [:]
    var fallbackBuckets: [UInt32: (count: Int, rSum: Int, gSum: Int, bSum: Int)] = [:]

    for y in 2..<(size - 2) {
        for x in 2..<(size - 2) {
            let idx = y * bytesPerRow + x * bytesPerPixel
            let r = Int(rawData[idx])
            let g = Int(rawData[idx + 1])
            let b = Int(rawData[idx + 2])
            let qr = UInt32(r / 32)
            let qg = UInt32(g / 32)
            let qb = UInt32(b / 32)
            let key = (qr << 10) | (qg << 5) | qb

            let fb = fallbackBuckets[key] ?? (0, 0, 0, 0)
            fallbackBuckets[key] = (fb.count + 1, fb.rSum + r, fb.gSum + g, fb.bSum + b)

            // Exclude near-white background margins when richer colors exist
            if !(r > 238 && g > 238 && b > 235) {
                let cur = buckets[key] ?? (0, 0, 0, 0)
                buckets[key] = (cur.count + 1, cur.rSum + r, cur.gSum + g, cur.bSum + b)
            }
        }
    }

    let source = buckets.isEmpty ? fallbackBuckets : buckets
    let top = source.values.sorted { $0.count > $1.count }.prefix(3)
    return top.map { b in
        let r = max(0, min(255, b.rSum / b.count))
        let g = max(0, min(255, b.gSum / b.count))
        let bl = max(0, min(255, b.bSum / b.count))
        return String(format: "#%02X%02X%02X", r, g, bl)
    }
}

func processEntry(_ entry: ManifestEntry) -> OcrRecord {
    let url = URL(fileURLWithPath: entry.path)
    guard let src = CGImageSourceCreateWithURL(url as CFURL, nil),
          let cgImg = CGImageSourceCreateImageAtIndex(src, 0, nil)
    else {
        return OcrRecord(id: entry.id, w: 0, h: 0, colors: ["#E8DFD1"], lines: [])
    }

    let width = cgImg.width
    let height = cgImg.height
    let colors = extractDominantColors(from: cgImg)

    let request = VNRecognizeTextRequest()
    request.recognitionLevel = .accurate
    request.recognitionLanguages = ["fr-FR", "en-US", "de-DE", "it-IT", "es-ES", "pt-PT"]
    request.usesLanguageCorrection = true

    var lines: [OcrLine] = []
    let handler = VNImageRequestHandler(cgImage: cgImg, options: [:])
    do {
        try handler.perform([request])
        if let results = request.results {
            for obs in results {
                guard let top = obs.topCandidates(1).first else { continue }
                let text = top.string.trimmingCharacters(in: .whitespacesAndNewlines)
                if text.isEmpty { continue }
                let box = obs.boundingBox
                let topY = max(0.0, min(1.0, 1.0 - (box.origin.y + box.size.height)))
                lines.append(
                    OcrLine(
                        t: text,
                        c: (Double(top.confidence) * 1000.0).rounded() / 1000.0,
                        y: (Double(topY) * 10000.0).rounded() / 10000.0,
                        h: (Double(box.size.height) * 10000.0).rounded() / 10000.0
                    )
                )
            }
            lines.sort { $0.y < $1.y }
        }
    } catch {
        // Return visual metadata with empty OCR lines on error rather than crashing batch
    }

    return OcrRecord(id: entry.id, w: width, h: height, colors: colors, lines: lines)
}

let args = CommandLine.arguments
if args.count < 3 {
    fputs("Usage: ocr_labels <manifest.json> <output.jsonl> [maxCount]\n", stderr)
    exit(1)
}

let manifestURL = URL(fileURLWithPath: args[1])
let outputURL = URL(fileURLWithPath: args[2])
let maxCount = args.count >= 4 ? (Int(args[3]) ?? Int.max) : Int.max

let manifestData = try Data(contentsOf: manifestURL)
let entries = try JSONDecoder().decode([ManifestEntry].self, from: manifestData)

var completedIDs = Set<String>()
if FileManager.default.fileExists(atPath: outputURL.path) {
    if let existingText = try? String(contentsOf: outputURL, encoding: .utf8) {
        for line in existingText.split(separator: "\n") {
            if let data = line.data(using: .utf8),
               let obj = try? JSONSerialization.jsonObject(with: data) as? [String: Any],
               let id = obj["id"] as? String {
                completedIDs.insert(id)
            }
        }
    }
}

let allRemaining = entries.filter { !completedIDs.contains($0.id) }
let remaining = Array(allRemaining.prefix(maxCount))
print("Total entries: \(entries.count), already completed: \(completedIDs.count), remaining: \(allRemaining.count), batch: \(remaining.count)")
fflush(stdout)

if remaining.isEmpty {
    print("Nothing to do.")
    exit(0)
}

let parentDir = outputURL.deletingLastPathComponent()
try FileManager.default.createDirectory(at: parentDir, withIntermediateDirectories: true)
if !FileManager.default.fileExists(atPath: outputURL.path) {
    FileManager.default.createFile(atPath: outputURL.path, contents: nil)
}

let fileHandle = try FileHandle(forWritingTo: outputURL)
try fileHandle.seekToEnd()

let encoder = JSONEncoder()
encoder.outputFormatting = [.withoutEscapingSlashes]

var processedCount = 0
var buffer = Data()
let totalToProcess = remaining.count

for entry in remaining {
    autoreleasepool {
        let record = processEntry(entry)
        if let encoded = try? encoder.encode(record) {
            buffer.append(encoded)
            buffer.append(0x0A)
            processedCount += 1
            if processedCount % 10 == 0 || processedCount == totalToProcess {
                fileHandle.write(buffer)
                buffer.removeAll(keepingCapacity: true)
            }
            if processedCount % 50 == 0 || processedCount == totalToProcess {
                print("OCR progress: \(processedCount)/\(totalToProcess) (total done: \(completedIDs.count + processedCount)/\(entries.count))")
                fflush(stdout)
            }
        }
    }
}

if !buffer.isEmpty {
    fileHandle.write(buffer)
    buffer.removeAll()
}
try fileHandle.close()
print("OCR complete!")
