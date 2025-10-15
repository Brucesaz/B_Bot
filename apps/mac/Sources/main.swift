import SwiftUI
import Foundation

@main
struct DevBridgeApp: App {
    var body: some Scene {
        MenuBarExtra("Bridge", systemImage: "hammer") {
            Button("Open Console") {
                if let url = URL(string: "http://localhost:3111") {
                    NSWorkspace.shared.open(url)
                }
            }
            Divider()
            Button("Ping Agent") {
                let url = URL(string: "http://localhost:3112/api/health")!
                let task = URLSession.shared.dataTask(with: url) { _,_,_ in }
                task.resume()
            }
            Divider()
            Button("Quit") { NSApplication.shared.terminate(nil) }
        }
    }
}
