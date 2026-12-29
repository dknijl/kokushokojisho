import AppKit
import SwiftUI

private let resources = Bundle.main.resourceURL!

private struct Source: Codable, Identifiable {
    let id: String
    let title: String
    let book: String
    let preview: Bool
    let pages: [Int]
    let folder: String
    let initial: Int
}

private enum ViewMode: String, CaseIterable {
    case text = "Text", check = "Checks", tiers = "Tiers"

    var options: [String] {
        switch self {
        case .text: return []
        case .check: return ["--check"]
        case .tiers: return ["--tiers"]
        }
    }
}

private struct Request: Equatable {
    let source: String
    let page: Int
    let mode: ViewMode
    let refresh: Int
}

// Keep recognition in the same Lispect executable used by the command line.
// Drain the pipe before waiting so long reports cannot block the child.
private func recognize(book: String, preview: Bool, page: Int, mode: ViewMode) throws -> String {
    let process = Process()
    process.executableURL = resources.appendingPathComponent(".runtime/lispect-ocr")
    process.currentDirectoryURL = resources
    process.arguments = [book, String(page)] + (preview ? ["--preview"] : []) + mode.options
    let pipe = Pipe()
    process.standardOutput = pipe
    process.standardError = pipe
    try process.run()
    pipe.fileHandleForWriting.closeFile()
    let bytes = pipe.fileHandleForReading.readDataToEndOfFile()
    process.waitUntilExit()
    let text = String(decoding: bytes, as: UTF8.self)
    guard process.terminationStatus == 0 else {
        throw NSError(domain: "LispectOCR", code: Int(process.terminationStatus),
                      userInfo: [NSLocalizedDescriptionKey: text.isEmpty ? "Recognition failed." : text])
    }
    return text
}

private struct Reading: NSViewRepresentable {
    let content: String
    let mode: ViewMode

    func makeNSView(context: Context) -> NSScrollView {
        let scroll = NSTextView.scrollableTextView()
        let text = scroll.documentView as! NSTextView
        text.isEditable = false
        text.isSelectable = true
        text.usesFindBar = true
        text.textContainerInset = NSSize(width: 16, height: 16)
        text.textContainer?.widthTracksTextView = true
        text.isHorizontallyResizable = false
        return scroll
    }

    func updateNSView(_ scroll: NSScrollView, context: Context) {
        let text = scroll.documentView as! NSTextView
        guard text.string != content else { return }
        let style = NSMutableParagraphStyle()
        style.lineSpacing = 6
        style.paragraphSpacing = 10
        let font = mode == .text ? NSFont.systemFont(ofSize: 18) : NSFont.monospacedSystemFont(ofSize: 14, weight: .regular)
        text.textStorage?.setAttributedString(NSAttributedString(string: content, attributes: [
            .font: font, .foregroundColor: NSColor.textColor, .paragraphStyle: style
        ]))
        text.scrollToBeginningOfDocument(nil)
    }
}

private struct ReaderView: View {
    let sources: [Source]
    @State private var selection = 0
    @State private var page = 401
    @State private var entry = "401"
    @State private var mode = ViewMode.text
    @State private var refresh = 0
    @State private var zoom = 1.0
    @State private var output = ""
    @State private var issue = ""
    @State private var invalid = false
    @State private var busy = true
    @State private var copied = false
    @State private var image: NSImage?
    @FocusState private var editing: Bool

    private var source: Source { sources[selection] }
    private var index: Int { source.pages.firstIndex(of: page) ?? 0 }
    private var request: Request { Request(source: source.id, page: page, mode: mode, refresh: refresh) }
    private var scan: URL { resources.appendingPathComponent(source.folder).appendingPathComponent("\(page).jpg") }

    private func go(_ number: Int) {
        guard source.pages.contains(number) else { invalid = true; return }
        page = number
        entry = String(number)
        editing = false
        invalid = false
        zoom = 1
    }

    private func move(_ delta: Int) {
        let next = index + delta
        if source.pages.indices.contains(next) { go(source.pages[next]) }
    }

    private func save() {
        let panel = NSSavePanel()
        panel.nameFieldStringValue = "\(source.id)-\(page)-\(mode.rawValue.lowercased()).txt"
        guard panel.runModal() == .OK, let url = panel.url else { return }
        do { try output.write(to: url, atomically: true, encoding: .utf8) }
        catch { NSAlert(error: error).runModal() }
    }

    private var controls: some View {
        HStack(spacing: 12) {
            Picker("Dictionary", selection: $selection) {
                ForEach(sources.indices, id: \.self) { i in Text(sources[i].title).tag(i) }
            }
            .labelsHidden().frame(width: 201)
            .onChange(of: selection) { _, _ in
                if source.book == "jirin" && mode == .tiers { mode = .text }
                go(source.initial)
            }
            Divider().frame(height: 18)
            Text("Scan")
            HStack(spacing: 5) {
                Button { move(-1) } label: { Image(systemName: "chevron.left") }
                    .disabled(index == 0).keyboardShortcut("[", modifiers: .command).help("Previous available scan")
                TextField("Scan", text: $entry)
                    .frame(width: 58).multilineTextAlignment(.center).focused($editing)
                    .onSubmit { go(Int(entry) ?? -1) }
                Button { move(1) } label: { Image(systemName: "chevron.right") }
                    .disabled(index + 1 >= source.pages.count).keyboardShortcut("]", modifiers: .command)
                    .help("Next available scan")
            }
            if entry != String(page) {
                Button("Go") { go(Int(entry) ?? -1) }
            }
            Spacer()
            if busy { ProgressView().controlSize(.small) }
            Button { refresh += 1 } label: { Label("Read again", systemImage: "arrow.clockwise") }
                .disabled(busy).keyboardShortcut("r", modifiers: .command)
        }
        .padding(.horizontal, 18).padding(.vertical, 12)
    }

    private var original: some View {
        VStack(spacing: 0) {
            HStack {
                Text("Original · \(page)").font(.headline)
                Spacer()
                Image(systemName: "magnifyingglass")
                Slider(value: $zoom, in: 1...7).frame(width: 108).accessibilityLabel("Zoom")
                Button("Fit") { zoom = 1 }
                Button { NSWorkspace.shared.open(scan) } label: { Image(systemName: "arrow.up.right.square") }
                    .help("Open scan in the default image viewer")
            }.padding(.horizontal, 16).frame(height: 50)
            Divider()
            GeometryReader { geo in
                ScrollView([.horizontal, .vertical]) {
                    if let image {
                        Image(nsImage: image).resizable().scaledToFit()
                            .frame(width: max(1, geo.size.width - 32) * zoom)
                            .shadow(color: .black.opacity(0.16), radius: 5, y: 2)
                            .padding(16).frame(minHeight: geo.size.height)
                    }
                }.id(scan).defaultScrollAnchor(.center)
            }.background(Color.secondary.opacity(0.08))
        }.frame(minWidth: 320, idealWidth: 540)
    }

    private var result: some View {
        VStack(spacing: 0) {
            HStack {
                Picker("Result", selection: $mode) {
                    ForEach(ViewMode.allCases, id: \.self) { item in
                        if item != .tiers || source.book == "genkai" { Text(item.rawValue).tag(item) }
                    }
                }.labelsHidden().pickerStyle(.segmented).frame(maxWidth: 222)
                Spacer()
                Button {
                    NSPasteboard.general.clearContents()
                    NSPasteboard.general.setString(output, forType: .string)
                    copied = true
                } label: {
                    Label(copied ? "Copied" : "Copy", systemImage: copied ? "checkmark" : "doc.on.doc")
                }.disabled(busy || output.isEmpty)
                Button { save() } label: { Image(systemName: "square.and.arrow.down") }
                    .keyboardShortcut("s", modifiers: .command).disabled(busy || output.isEmpty).help("Save as UTF-8 text")
            }.padding(.horizontal, 16).frame(height: 50)
            Divider()
            if !issue.isEmpty {
                ContentUnavailableView("Couldn’t read scan", systemImage: "exclamationmark.triangle", description: Text(issue))
            } else {
                Reading(content: output, mode: mode)
            }
        }.frame(minWidth: 415, idealWidth: 500)
    }

    var body: some View {
        VStack(spacing: 0) {
            controls
            if invalid {
                Text("Scan unavailable in this collection. Use the arrows to step through available scans.")
                    .foregroundStyle(.orange).padding(.bottom, 8)
            }
            Divider()
            HSplitView { original; result }
            Divider()
            HStack {
                Text("\(source.title) · Scan \(page) · \(source.pages.count) scans available").monospacedDigit()
                Spacer()
                Text("Unreviewed OCR · Verify against the scan")
            }.font(.callout).foregroundStyle(.secondary).padding(.horizontal, 16).padding(.vertical, 9)
        }
        .frame(minWidth: 830, minHeight: 480)
        .onChange(of: entry) { _, _ in invalid = false }
        .task(id: request) {
            busy = true; copied = false; output = ""; issue = ""
            let item = source, number = page, viewMode = mode
            image = NSImage(contentsOf: scan)
            do {
                try await Task.sleep(for: .milliseconds(120))
                let result = try await Task.detached {
                    try recognize(book: item.book, preview: item.preview, page: number, mode: viewMode)
                }.value
                guard !Task.isCancelled else { return }
                output = result
            } catch {
                guard !Task.isCancelled else { return }
                issue = error.localizedDescription
            }
            busy = false
        }
    }
}

@main
struct LispectOCR: App {
    private let sources = try? JSONDecoder().decode([Source].self, from: Data(contentsOf: resources.appendingPathComponent("sources.json")))
    var body: some Scene {
        Window("Lispect OCR", id: "reader") {
            if let sources, !sources.isEmpty {
                ReaderView(sources: sources)
            } else {
                ContentUnavailableView("Missing scan catalog", systemImage: "exclamationmark.triangle")
            }
        }.defaultSize(width: 1150, height: 735)
    }
}
