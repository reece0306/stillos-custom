#!/usr/bin/env bash
set -Eeuo pipefail
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
if [[ $EUID -ne 0 ]]; then exec sudo -- "$0" "$@"; fi

"$ROOT/install-system-service.sh" "$@"
install -d -m 0755 /usr/lib/mounty /usr/share/mounty
rm -rf /usr/lib/mounty/mounty
cp -a "$ROOT/src/mounty" /usr/lib/mounty/mounty
find /usr/lib/mounty/mounty -type d -exec chmod 0755 {} +
find /usr/lib/mounty/mounty -type f -exec chmod 0644 {} +
install -o root -g root -m 0644 "$ROOT/data/style.css" /usr/share/mounty/style.css

cat > /usr/bin/mounty <<'LAUNCHER'
#!/usr/bin/env bash
set -Eeuo pipefail
export PYTHONPATH=/usr/lib/mounty${PYTHONPATH:+:$PYTHONPATH}
export MOUNTY_DATA_DIR=/usr/share/mounty
exec python3 -m mounty "$@"
LAUNCHER
chmod 0755 /usr/bin/mounty

install -D -m 0644 "$ROOT/data/io.pmhs.Mounty.desktop" /usr/share/applications/io.pmhs.Mounty.desktop
install -D -m 0644 "$ROOT/data/io.pmhs.Mounty.metainfo.xml" /usr/share/metainfo/io.pmhs.Mounty.metainfo.xml
install -D -m 0644 "$ROOT/data/icons/hicolor/scalable/apps/io.pmhs.Mounty.svg" /usr/share/icons/hicolor/scalable/apps/io.pmhs.Mounty.svg
install -D -m 0644 "$ROOT/data/icons/hicolor/symbolic/apps/io.pmhs.Mounty-symbolic.svg" /usr/share/icons/hicolor/symbolic/apps/io.pmhs.Mounty-symbolic.svg

# Not needed in the container environment
#command -v gtk-update-icon-cache >/dev/null && gtk-update-icon-cache -f -t /usr/share/icons/hicolor >/dev/null 2>&1 || true
#command -v update-desktop-database >/dev/null && update-desktop-database /usr/share/applications >/dev/null 2>&1 || true

echo "Mounty 2.0.2 installed."
