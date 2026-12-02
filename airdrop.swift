import AppKit
let urls = CommandLine.arguments.dropFirst().map { URL(fileURLWithPath: $0) }
let app = NSApplication.shared
app.setActivationPolicy(.accessory)
class D: NSObject, NSSharingServiceDelegate {
  func sharingService(_ s: NSSharingService, didShareItems items: [Any]) { print("gesendet"); exit(0) }
  func sharingService(_ s: NSSharingService, didFailToShareItems items: [Any], error: Error) { print("abgebrochen: \(error.localizedDescription)"); exit(1) }
}
let d = D()
guard let s = NSSharingService(named: .sendViaAirDrop) else { print("kein AirDrop"); exit(1) }
s.delegate = d
DispatchQueue.main.async { app.activate(ignoringOtherApps: true); s.perform(withItems: urls) }
app.run()
