// swift-tools-version: 5.9
import PackageDescription

let package = Package(
    name: "DevBridgeApp",
    platforms: [.macOS(.v13)],
    products: [
        .executable(name: "DevBridgeApp", targets: ["DevBridgeApp"]),
    ],
    targets: [
        .executableTarget(
            name: "DevBridgeApp",
            path: "Sources"
        )
    ]
)
