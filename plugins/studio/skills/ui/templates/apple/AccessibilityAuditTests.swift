// AccessibilityAuditTests.swift
//
// Copy this file into the project's UI test target (iOS 17+, macOS 14+).
// Edit `screens` so each entry opens one screen from launch.
//
// Run all:   xcodebuild test -scheme <Scheme> -destination '<dest>' \
//              -only-testing:<UITestTarget>/AccessibilityAuditTests \
//              -resultBundlePath out.xcresult
// Export:    xcrun xcresulttool export attachments --path out.xcresult \
//              --output-path attachments/
//
// API source: XCUIAutomation.framework headers in Xcode 27.2,
// XCUIApplication.h and XCUIAccessibilityAuditTypes.h.

import XCTest

final class AccessibilityAuditTests: XCTestCase {

    // Screens to audit and dump. Each closure starts from a fresh launch
    // and navigates to one screen. Example:
    //   ("settings", { app in app.buttons["settings"].tap() }),
    let screens: [(name: String, open: (XCUIApplication) -> Void)] = [
        ("launch", { _ in }),
    ]

    // Audit scope. `.all` runs every type the platform supports.
    // Narrow it while fixing one class of issue, for example
    // `[.contrast, .hitRegion]`. iOS only: .dynamicType, .textClipped,
    // .trait. macOS only: .action, .parentChild.
    let auditTypes: XCUIAccessibilityAuditType = .all

    // Issues to skip. Key is the element identifier, or for an issue with
    // no element or no identifier, "-:" plus its compactDescription, as in
    // "-:Contrast nearly passed". Each needs a reason, and the /ui report
    // lists every entry.
    let ignored: [String: String] = [:]

    override func setUpWithError() throws {
        continueAfterFailure = true
    }

    // Audit every screen at the default text size.
    @MainActor
    func testAuditDefaultText() throws {
        for screen in screens {
            let app = launch()
            screen.open(app)
            try audit(app, label: "\(screen.name)-default")
        }
    }

    #if os(iOS)
    // Audit every screen at the largest Dynamic Type size.
    @MainActor
    func testAuditLargestText() throws {
        for screen in screens {
            let app = launch(contentSize: "UICTContentSizeCategoryAccessibilityXXXL")
            screen.open(app)
            try audit(app, label: "\(screen.name)-ax-xxxl")
        }
    }
    #endif

    // Wiring dump. Writes identifiers, labels and types of the controls
    // on each screen to stdout and to an attachment. Run before and after
    // a redesign, then diff the two files.
    @MainActor
    func testWiringDump() throws {
        var out: [[String: Any]] = []
        for screen in screens {
            let app = launch()
            screen.open(app)
            var rows: [[String: String]] = []
            collect(try app.snapshot(), into: &rows)
            out.append(["screen": screen.name, "elements": rows])
        }
        let data = try JSONSerialization.data(
            withJSONObject: out, options: [.prettyPrinted, .sortedKeys])
        print("WIRING-DUMP-BEGIN\n\(String(decoding: data, as: UTF8.self))\nWIRING-DUMP-END")
        let attachment = XCTAttachment(
            data: data, uniformTypeIdentifier: "public.json")
        attachment.name = "wiring.json"
        attachment.lifetime = .keepAlways
        add(attachment)
    }

    // MARK: Helpers

    @MainActor
    private func launch(contentSize: String? = nil) -> XCUIApplication {
        let app = XCUIApplication()
        if let contentSize {
            // UIKit reads this launch argument as the preferred
            // content size category for this launch only.
            app.launchArguments += ["-UIPreferredContentSizeCategoryName", contentSize]
        }
        app.launch()
        return app
    }

    @MainActor
    private func audit(_ app: XCUIApplication, label: String) throws {
        attachScreenshot(app, name: label)
        try app.performAccessibilityAudit(for: auditTypes) { issue in
            var id = issue.element?.identifier ?? ""
            if id.isEmpty { id = "-:" + issue.compactDescription }
            if let reason = self.ignored[id] {
                print("A11Y-IGNORED \(label) [\(id)] \(issue.compactDescription): \(reason)")
                return true
            }
            print("A11Y-ISSUE \(label) [\(id)] '\(issue.element?.label ?? "")' "
                + "\(issue.compactDescription): \(issue.detailedDescription)")
            return false  // false records a test failure for this issue
        }
    }

    @MainActor
    private func attachScreenshot(_ app: XCUIApplication, name: String) {
        let shot = XCTAttachment(screenshot: app.screenshot())
        shot.name = name
        shot.lifetime = .keepAlways  // default deletes on success
        add(shot)
    }

    // Element types to record, with readable names. String(describing:)
    // prints only a raw value, so the names are listed here.
    private static let wiredTypes: [XCUIElement.ElementType: String] = [
        .button: "button", .link: "link", .textField: "textField",
        .secureTextField: "secureTextField", .searchField: "searchField",
        .textView: "textView", .switch: "switch", .toggle: "toggle",
        .slider: "slider", .stepper: "stepper", .picker: "picker",
        .segmentedControl: "segmentedControl", .menuItem: "menuItem",
        .menuBarItem: "menuBarItem", .tab: "tab", .staticText: "staticText",
        .navigationBar: "navigationBar",
    ]

    private func collect(_ node: XCUIElementSnapshot, into rows: inout [[String: String]]) {
        let placeholder = node.placeholderValue ?? ""
        if let type = Self.wiredTypes[node.elementType],
           !(node.identifier.isEmpty && node.label.isEmpty && placeholder.isEmpty) {
            rows.append([
                "type": type,
                "id": node.identifier,
                "label": node.label,
                "placeholder": placeholder,
                "enabled": node.isEnabled ? "true" : "false",
            ])
        }
        for child in node.children { collect(child, into: &rows) }
    }
}
