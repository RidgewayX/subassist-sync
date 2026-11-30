#!/bin/bash
set -euo pipefail
bundle="${1:?Supply an output app path}"
here="$(cd "$(dirname "$0")" && pwd)"
mkdir -p "$bundle/Contents/MacOS"
xcrun swiftc -module-cache-path "${TMPDIR:-/tmp}/subassist-sync-swift-cache" -target arm64-apple-macos15.0 "$here/Progress.swift" -o "$bundle/Contents/MacOS/SubAssistSyncProgress"
cat > "$bundle/Contents/Info.plist" <<'PLIST'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>CFBundleIdentifier</key><string>com.ridgewayx.subassist-sync.progress</string>
<key>CFBundleName</key><string>SubAssist Sync Progress</string>
<key>CFBundleExecutable</key><string>SubAssistSyncProgress</string>
<key>CFBundlePackageType</key><string>APPL</string>
<key>LSUIElement</key><true/>
</dict></plist>
PLIST
codesign --force --sign - "$bundle"
