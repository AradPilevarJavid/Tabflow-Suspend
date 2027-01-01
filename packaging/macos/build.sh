#!/usr/bin/env bash
set -euo pipefail

VERSION="${1:-1.0.2}"
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT"

ARCH="$(uname -m)"
DIST="$ROOT/dist"
BUILD="$ROOT/build/pyinstaller-macos"
mkdir -p "$DIST"

python3 -m PyInstaller --noconfirm --clean --onefile --console \
  --name tabflow-suspend --distpath "$DIST" --workpath "$BUILD" --specpath "$BUILD" \
  --paths "$ROOT" main.py

BIN="$DIST/tabflow-suspend"
chmod 755 "$BIN"
codesign --force --sign - "$BIN" >/dev/null 2>&1 || true

STAGE="$(mktemp -d)"
trap 'rm -rf "$STAGE"' EXIT
install -d "$STAGE/usr/local/bin"
install -m 755 "$BIN" "$STAGE/usr/local/bin/tabflow-suspend"
pkgbuild --root "$STAGE" --identifier "com.tabflow.suspend" --version "$VERSION" \
  --ownership recommended --install-location "/" \
  "$DIST/TabFlow-Suspend-$VERSION-macos-$ARCH.pkg"

DMG="$(mktemp -d)"
trap 'rm -rf "$STAGE" "$DMG"' EXIT
install -m 755 "$BIN" "$DMG/tabflow-suspend"
cp "$ROOT/LICENSE" "$DMG/LICENSE"
cp "$ROOT/README.md" "$DMG/README.md"
cat > "$DMG/INSTALL.txt" <<'TXT'
TabFlow-Suspend CLI for macOS

Option 1: install TabFlow-Suspend-<version>-macos-<arch>.pkg and run:
  tabflow-suspend --help

Option 2: drag tabflow-suspend into a directory on your PATH, for example:
  sudo cp tabflow-suspend /usr/local/bin/

The command-line app uses only the bundled Python runtime and the standard library.
TXT
hdiutil create -volname "TabFlow-Suspend $VERSION" -srcfolder "$DMG" -ov -format UDZO \
  "$DIST/TabFlow-Suspend-$VERSION-macos-$ARCH.dmg"
