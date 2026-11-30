import AppKit

final class ProgressWindow: NSObject, NSWindowDelegate {
    let root: URL
    let job: String
    let panel = NSPanel(contentRect: NSRect(x: 0, y: 0, width: 425, height: 169),
                      styleMask: [.titled, .closable, .nonactivatingPanel], backing: .buffered, defer: false)
    let titleLabel = NSTextField(labelWithString: "")
    let detail = NSTextField(wrappingLabelWithString: "")
    let progress = NSProgressIndicator()
    var timer: Timer?
    let start = Date()

    init(root: URL, job: String) {
        self.root = root
        self.job = job
        super.init()
        panel.title = "SubAssist Sync"
        panel.level = .floating
        panel.hidesOnDeactivate = false
        panel.isReleasedWhenClosed = false
        panel.delegate = self
        let content = NSView()
        panel.contentView = content
        titleLabel.font = .systemFont(ofSize: 17, weight: .semibold)
        detail.textColor = .secondaryLabelColor
        detail.maximumNumberOfLines = 3
        progress.minValue = 0
        progress.maxValue = 5
        progress.isIndeterminate = false
        let close = NSButton(title: "Dismiss", target: self, action: #selector(dismiss))
        let stack = NSStackView(views: [titleLabel, detail, progress, close])
        stack.orientation = .vertical
        stack.alignment = .leading
        stack.spacing = 10
        stack.translatesAutoresizingMaskIntoConstraints = false
        content.addSubview(stack)
        NSLayoutConstraint.activate([
            stack.leadingAnchor.constraint(equalTo: content.leadingAnchor, constant: 20),
            stack.trailingAnchor.constraint(equalTo: content.trailingAnchor, constant: -20),
            stack.topAnchor.constraint(equalTo: content.topAnchor, constant: 18),
            progress.widthAnchor.constraint(equalTo: stack.widthAnchor),
            detail.widthAnchor.constraint(equalTo: stack.widthAnchor)
        ])
        panel.center()
        refresh()
        panel.orderFrontRegardless()
        timer = .scheduledTimer(withTimeInterval: 0.35, repeats: true) { [weak self] _ in self?.refresh() }
    }

    @objc func dismiss() { NSApp.terminate(nil) }
    func windowWillClose(_ notification: Notification) { dismiss() }

    func refresh() {
        let jobs = root.appendingPathComponent("jobs")
        let folder = jobs.appendingPathComponent(job)
        let fm = FileManager.default
        func has(_ name: String) -> Bool { fm.fileExists(atPath: folder.appendingPathComponent(name).path) }
        func marker(_ suffix: String) -> Bool { fm.fileExists(atPath: jobs.appendingPathComponent(job + "-" + suffix + ".drp").path) }
        if marker("opened") {
            show("Completed", "The corrected project is open on Resolve’s Edit page.", 5)
        } else if has("failed.flag") {
            let log = folder.appendingPathComponent("Error.txt")
            let lastLine = (try? String(contentsOf: log, encoding: .utf8))?.split(separator: "\n").last
            show("Failed", lastLine.map(String.init) ?? "The local worker stopped. See the job’s Error.txt.", 0)
        } else if let failure = (try? fm.contentsOfDirectory(atPath: jobs.path))?.first(where: { $0.hasPrefix(job + "-failed-") }) {
            let marker = failure.dropFirst(job.count + 8).dropLast(4)
            let parts = marker.split(separator: "-", maxSplits: 1)
            let stage = parts.first.map(String.init) ?? ""
            var bytes: [UInt8] = []
            if parts.count == 2 {
                let hex = Array(parts[1].utf8)
                for i in stride(from: 0, to: hex.count - 1, by: 2) {
                    if let byte = UInt8(String(decoding: hex[i...i+1], as: UTF8.self), radix: 16) {
                        bytes.append(byte)
                    }
                }
            }
            let explanation = String(decoding: bytes, as: UTF8.self)
            let messages = [
                "audio": "Resolve could not extract the timeline audio.",
                "handoff": "Resolve could not hand the timeline audio to WhisperX.",
                "opening": "Resolve could not open the corrected project. The export is in Corrected Projects.",
                "setup": "Resolve could not prepare the timeline. Save a timeline with an editable SubAssist track and retry."
            ]
            let fallback = messages[stage] ?? "The workflow stopped in Resolve."
            show("Failed", (explanation.isEmpty ? fallback : explanation) + " See Workspace → Console for details.", 0)
        } else if Date().timeIntervalSince(start) > 3700 {
            show("Failed", "The workflow timed out. See Resolve’s Workspace → Console and the local worker log.", 0)
        } else if has("done.flag") {
            show("Opening corrected timeline", "Resolve is importing and opening the editable copy.", 4)
        } else if has("creating.flag") {
            show("Creating corrected project", "Checking the editable Text+ keyframes and saving the project copy.", 3)
        } else if has("synchronizing.flag") {
            show("Synchronizing captions", "Moving the existing word animation curves into sync.", 2)
        } else if has("analyzing.flag") {
            let file = folder.appendingPathComponent("Alignment.progress")
            let counts = (try? String(contentsOf: file, encoding: .ascii))?
                .split(whereSeparator: \.isWhitespace).compactMap { Int($0) } ?? []
            if counts.count == 2, counts[0] >= 0, counts[0] <= counts[1], counts[1] > 0 {
                let aligned = counts[0], total = counts[1]
                let modified = try? file.resourceValues(forKeys: [.contentModificationDateKey]).contentModificationDate
                let age = max(0, Int(Date().timeIntervalSince(modified ?? Date())))
                show("Analyzing speech", "\(aligned) of \(total) captions aligned. Last update \(age)s ago.",
                     1 + Double(aligned) / Double(total))
            } else {
                show("Analyzing speech", "WhisperX is preparing the captions and audio for alignment.", 1)
            }
        } else {
            show("Extracting audio", "Resolve is rendering the timeline audio from a temporary project copy.", 0)
        }
    }

    func show(_ title: String, _ message: String, _ step: Double) {
        titleLabel.stringValue = title
        detail.stringValue = message
        progress.doubleValue = step
    }
}

let args = CommandLine.arguments
guard args.count == 3 else { exit(2) }
let app = NSApplication.shared
app.setActivationPolicy(.accessory)
let window = ProgressWindow(root: URL(fileURLWithPath: args[1]), job: args[2])
withExtendedLifetime(window) { app.run() }
