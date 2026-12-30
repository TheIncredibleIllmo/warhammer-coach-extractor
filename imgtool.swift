// Text recognition and cropping with macOS built-in frameworks (no installs needed).
import Foundation
import Vision
import AppKit
import CoreImage

func load(_ path: String) -> CGImage {
    // applyOrientationProperty keeps iPhone photos the right way up
    guard let ci = CIImage(contentsOf: URL(fileURLWithPath: path), options: [.applyOrientationProperty: true]),
          let cg = CIContext().createCGImage(ci, from: ci.extent) else {
        FileHandle.standardError.write("cannot open \(path)\n".data(using: .utf8)!)
        exit(1)
    }
    return cg
}

func scaled(_ image: CGImage, toWidth target: Int) -> CGImage {
    let w = target, h = image.height * target / image.width
    let ctx = CGContext(data: nil, width: w, height: h, bitsPerComponent: 8, bytesPerRow: 0,
                        space: CGColorSpaceCreateDeviceRGB(),
                        bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue)!
    ctx.interpolationQuality = .high
    ctx.draw(image, in: CGRect(x: 0, y: 0, width: w, height: h))
    return ctx.makeImage()!
}

let args = CommandLine.arguments
let source = load(args[2])

if args[1] == "ocr" {
    let request = VNRecognizeTextRequest()
    request.recognitionLevel = .accurate
    request.usesLanguageCorrection = true
    let image = source.width < 2000 ? scaled(source, toWidth: 2000) : source
    try! VNImageRequestHandler(cgImage: image).perform([request])
    let lines: [[String: Any]] = (request.results ?? []).map { o in
        let b = o.boundingBox
        return ["t": o.topCandidates(1)[0].string, "x": b.minX, "y": 1 - b.maxY, "w": b.width, "h": b.height]
    }
    print(String(data: try! JSONSerialization.data(withJSONObject: lines), encoding: .utf8)!)
} else {
    // crop <image> <out.png> x y w h   (fractions of the image, origin top left)
    let v = args[4...7].map { Double($0)! }
    let W = Double(source.width), H = Double(source.height)
    let part = source.cropping(to: CGRect(x: v[0] * W, y: v[1] * H, width: v[2] * W, height: v[3] * H))!
    let big = scaled(part, toWidth: max(part.width, min(1600, part.width * 4)))
    let png = NSBitmapImageRep(cgImage: big).representation(using: .png, properties: [:])!
    try! png.write(to: URL(fileURLWithPath: args[3]))
}
