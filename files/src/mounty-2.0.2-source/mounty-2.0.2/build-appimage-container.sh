#!/usr/bin/env bash
set -Eeuo pipefail
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
ENGINE="${CONTAINER_ENGINE:-}"
if [[ -z "$ENGINE" ]]; then
    if command -v podman >/dev/null; then ENGINE=podman
    elif command -v docker >/dev/null; then ENGINE=docker
    else echo "Install Podman or Docker, or run ./build-appimage.sh natively." >&2; exit 1
    fi
fi
IMAGE="mounty-appimage-builder:24.04"
CONTAINERFILE="$ROOT/build/Containerfile.appimage"
mkdir -p "$ROOT/build" "$ROOT/dist"
cat > "$CONTAINERFILE" <<'DOCKER'
FROM ubuntu:24.04
RUN apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
    python3 python3-gi python3-cairo gir1.2-gtk-4.0 gir1.2-adw-1 \
    libgtk-4-dev libadwaita-1-dev rsync curl file patchelf desktop-file-utils \
    libfuse2 ca-certificates squashfs-tools && rm -rf /var/lib/apt/lists/*
WORKDIR /src
DOCKER
"$ENGINE" build -t "$IMAGE" -f "$CONTAINERFILE" "$ROOT"
"$ENGINE" run --rm -e ARCH=x86_64 -v "$ROOT:/src:Z" "$IMAGE" bash -lc './build-appimage.sh'
