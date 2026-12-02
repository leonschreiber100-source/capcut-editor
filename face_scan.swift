// Gesichter in einem Video finden (Apple Vision), alle `step` Sekunden.
// Aufruf: face_scan <video.mp4> [step=0.5]  -> schreibt <video>.faces.json
// Format: {"w":W,"h":H,"step":s,"samples":[{"t":0.0,"faces":[[cx,cy,bw,bh],...]}]}  (cx/cy/bw/bh in 0..1, y von oben)
import AVFoundation
import Vision
import Foundation

let args = CommandLine.arguments
guard args.count >= 2 else { print("face_scan <video> [step]"); exit(1) }
let url = URL(fileURLWithPath: args[1])
let step = args.count > 2 ? Double(args[2])! : 0.5
let asset = AVURLAsset(url: url)
let dur = CMTimeGetSeconds(asset.duration)
let gen = AVAssetImageGenerator(asset: asset)
gen.appliesPreferredTrackTransform = true
gen.requestedTimeToleranceBefore = CMTime(seconds: 0.1, preferredTimescale: 600)
gen.requestedTimeToleranceAfter = CMTime(seconds: 0.1, preferredTimescale: 600)
gen.maximumSize = CGSize(width: 960, height: 960)
var samples: [[String: Any]] = []
var W = 0, H = 0
var t = 0.0
while t < dur - 0.05 {
    if let img = try? gen.copyCGImage(at: CMTime(seconds: t, preferredTimescale: 600), actualTime: nil) {
        W = img.width; H = img.height
        let req = VNDetectFaceRectanglesRequest()
        try? VNImageRequestHandler(cgImage: img, options: [:]).perform([req])
        let faces: [[Double]] = (req.results ?? []).map { f in
            let b = f.boundingBox
            return [Double(b.midX), Double(1 - b.midY), Double(b.width), Double(b.height)].map { ($0 * 1000).rounded() / 1000 }
        }
        samples.append(["t": (t * 100).rounded() / 100, "faces": faces])
    }
    t += step
}
let out: [String: Any] = ["w": W, "h": H, "step": step, "samples": samples]
let data = try! JSONSerialization.data(withJSONObject: out)
try! data.write(to: URL(fileURLWithPath: args[1] + ".faces.json"))
print("\(url.lastPathComponent): \(samples.count) Bilder, \(samples.filter { ($0["faces"] as! [[Double]]).count == 1 }.count) mit genau 1 Gesicht")
