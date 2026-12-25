#!/usr/bin/env bash
set -Eeuo pipefail
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
MANIFEST="$ROOT/packaging/flatpak/io.pmhs.Mounty.yml"
BUILD_DIR="$ROOT/build/flatpak"
REPO="$ROOT/build/repo"
DIST="$ROOT/dist"
command -v flatpak-builder >/dev/null || { echo "flatpak-builder is not installed." >&2; exit 1; }
command -v flatpak >/dev/null || { echo "flatpak is not installed." >&2; exit 1; }
mkdir -p "$DIST"
flatpak install --user -y flathub org.gnome.Platform//50 org.gnome.Sdk//50
flatpak-builder --user --force-clean --default-branch=stable --repo="$REPO" "$BUILD_DIR" "$MANIFEST"
flatpak build-bundle "$REPO" "$DIST/Mounty-2.0.2.flatpak" io.pmhs.Mounty stable
sha256sum "$DIST/Mounty-2.0.2.flatpak" > "$DIST/Mounty-2.0.2.flatpak.sha256"
echo "Built: $DIST/Mounty-2.0.2.flatpak"
echo "The host service must also be installed: sudo ./install-system-service.sh"
