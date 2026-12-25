#!/usr/bin/env bash
set -Eeuo pipefail
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
VERSION=2.0.2
ARCH="${ARCH:-x86_64}"
PYTHON="${PYTHON:-$(command -v python3 || true)}"
BUILD="$ROOT/build/appimage"
APPDIR="$BUILD/Mounty.AppDir"
TOOLS="$BUILD/tools"
DIST="$ROOT/dist"

fail() { echo "ERROR: $*" >&2; exit 1; }
[[ -n "$PYTHON" ]] || fail "python3 was not found."
command -v rsync >/dev/null || fail "rsync is required."
"$PYTHON" - <<'PY' >/dev/null 2>&1 || fail "PyGObject, GTK 4 or libadwaita is missing. Run ./run-from-source.sh for the correct package command."
import gi
gi.require_version('Gtk', '4.0')
gi.require_version('Adw', '1')
from gi.repository import Gtk, Adw
assert hasattr(Adw, "AlertDialog"), "libadwaita 1.5 or newer is required"
PY

mkdir -p "$TOOLS" "$DIST"
LINUXDEPLOY="${LINUXDEPLOY:-$TOOLS/linuxdeploy-$ARCH.AppImage}"
GTK_PLUGIN="${GTK_PLUGIN:-$TOOLS/linuxdeploy-plugin-gtk.sh}"
if [[ ! -x "$LINUXDEPLOY" ]]; then
    command -v curl >/dev/null || fail "curl is required to download linuxdeploy, or set LINUXDEPLOY=/path/to/linuxdeploy."
    curl -fL "https://github.com/linuxdeploy/linuxdeploy/releases/download/continuous/linuxdeploy-$ARCH.AppImage" -o "$LINUXDEPLOY"
    chmod +x "$LINUXDEPLOY"
fi
if [[ ! -x "$GTK_PLUGIN" ]]; then
    command -v curl >/dev/null || fail "curl is required to download the GTK deployment plugin, or set GTK_PLUGIN=/path/to/plugin."
    curl -fL "https://raw.githubusercontent.com/tauri-apps/linuxdeploy-plugin-gtk/master/linuxdeploy-plugin-gtk.sh" -o "$GTK_PLUGIN"
    chmod +x "$GTK_PLUGIN"
fi

rm -rf "$APPDIR"
mkdir -p "$APPDIR/usr/bin" "$APPDIR/usr/lib/mounty" "$APPDIR/usr/share/mounty" \
    "$APPDIR/usr/share/applications" "$APPDIR/usr/share/metainfo" \
    "$APPDIR/usr/share/icons/hicolor/scalable/apps"

PYVER="$($PYTHON -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")')"
STDLIB="$($PYTHON -c 'import sysconfig; print(sysconfig.get_paths()["stdlib"])')"
PURELIB="$($PYTHON -c 'import sysconfig; print(sysconfig.get_paths()["purelib"])')"
PLATLIB="$($PYTHON -c 'import sysconfig; print(sysconfig.get_paths()["platlib"])')"
install -m 0755 -D "$(readlink -f "$PYTHON")" "$APPDIR/usr/bin/python3"
printf '%s\n' "$PYVER" > "$APPDIR/usr/lib/mounty/python-version"
mkdir -p "$APPDIR/usr/lib/python$PYVER" "$APPDIR/usr/lib/python$PYVER/site-packages"
rsync -a --delete-excluded --exclude='__pycache__' --exclude='site-packages' "$STDLIB/" "$APPDIR/usr/lib/python$PYVER/"

copy_python_module() {
    local module="$1" path
    path="$($PYTHON - "$module" <<'PY'
import importlib, pathlib, sys
m=importlib.import_module(sys.argv[1])
p=pathlib.Path(m.__file__).resolve()
print(p.parent if p.name == '__init__.py' else p)
PY
)"
    if [[ -d "$path" ]]; then
        rsync -a --exclude='__pycache__' "$path" "$APPDIR/usr/lib/python$PYVER/site-packages/"
    else
        cp -a "$path" "$APPDIR/usr/lib/python$PYVER/site-packages/"
    fi
}
copy_python_module gi
$PYTHON -c 'import cairo' >/dev/null 2>&1 && copy_python_module cairo || true

rsync -a --exclude='__pycache__' "$ROOT/src/mounty" "$APPDIR/usr/lib/python$PYVER/site-packages/"
install -m 0644 "$ROOT/data/style.css" "$APPDIR/usr/share/mounty/style.css"
install -m 0644 "$ROOT/data/io.pmhs.Mounty.desktop" "$APPDIR/usr/share/applications/io.pmhs.Mounty.desktop"
install -m 0644 "$ROOT/data/io.pmhs.Mounty.metainfo.xml" "$APPDIR/usr/share/metainfo/io.pmhs.Mounty.metainfo.xml"
install -m 0644 "$ROOT/data/icons/hicolor/scalable/apps/io.pmhs.Mounty.svg" "$APPDIR/usr/share/icons/hicolor/scalable/apps/io.pmhs.Mounty.svg"
install -m 0755 "$ROOT/packaging/appimage/AppRun" "$APPDIR/AppRun"
ln -sfn usr/share/applications/io.pmhs.Mounty.desktop "$APPDIR/io.pmhs.Mounty.desktop"
ln -sfn usr/share/icons/hicolor/scalable/apps/io.pmhs.Mounty.svg "$APPDIR/io.pmhs.Mounty.svg"
ln -sfn io.pmhs.Mounty.svg "$APPDIR/.DirIcon"

SERVICE="$APPDIR/usr/share/mounty/service"
mkdir -p "$SERVICE/daemon"
cp -a "$ROOT/daemon/mountyd" "$ROOT/daemon/mounty-worker" \
    "$ROOT/daemon/io.pmhs.Mounty.Service.service" "$ROOT/daemon/io.pmhs.Mounty.Service.conf" \
    "$ROOT/daemon/io.pmhs.Mounty.policy" "$ROOT/daemon/mountyd.service" "$SERVICE/daemon/"
install -m 0755 "$ROOT/packaging/appimage/install-service" "$SERVICE/install-service"
install -m 0755 "$ROOT/packaging/appimage/uninstall-service" "$SERVICE/uninstall-service"

export PATH="$TOOLS:$PATH"
export NO_STRIP=1
export OUTPUT="Mounty-$VERSION-$ARCH.AppImage"
mapfile -t PYTHON_LIBS < <(find "$APPDIR/usr/lib/python$PYVER/site-packages" -type f -name '*.so' -print)
args=(--appdir "$APPDIR" --executable "$APPDIR/usr/bin/python3" \
      --desktop-file "$APPDIR/usr/share/applications/io.pmhs.Mounty.desktop" \
      --icon-file "$APPDIR/usr/share/icons/hicolor/scalable/apps/io.pmhs.Mounty.svg")
for library in "${PYTHON_LIBS[@]}"; do args+=(--library "$library"); done
args+=(--plugin gtk --output appimage)

if [[ "$LINUXDEPLOY" == *.AppImage ]]; then
    (cd "$DIST" && "$LINUXDEPLOY" --appimage-extract-and-run "${args[@]}")
else
    (cd "$DIST" && "$LINUXDEPLOY" "${args[@]}")
fi

output="$DIST/$OUTPUT"
[[ -f "$output" ]] || {
    found="$(find "$DIST" -maxdepth 1 -type f \
        \( -name '*Mounty*.AppImage' -o -name 'Mounty*.AppImage' \) | head -n1)"
    [[ -n "$found" ]] && mv "$found" "$output"
}
[[ -f "$output" ]] || fail "linuxdeploy completed without producing $OUTPUT"
chmod +x "$output"
sha256sum "$output" > "$output.sha256"
echo "Built: $output"
echo "Install the service once with: $output --install-service"
