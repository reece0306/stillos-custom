#!/usr/bin/env bash
set -Eeuo pipefail
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
python3 -m unittest discover -s "$ROOT/tests" -v
python3 -m py_compile "$ROOT"/src/mounty/*.py "$ROOT"/daemon/mountyd "$ROOT"/daemon/mounty-worker
for script in "$ROOT"/*.sh "$ROOT"/tools/*.sh "$ROOT"/packaging/appimage/* "$ROOT"/packaging/flatpak/mounty-launcher; do
    [[ -f "$script" ]] || continue
    bash -n "$script"
done
if command -v desktop-file-validate >/dev/null; then
    desktop-file-validate "$ROOT/data/io.pmhs.Mounty.desktop"
fi
if command -v appstreamcli >/dev/null; then
    appstreamcli validate --no-net "$ROOT/data/io.pmhs.Mounty.metainfo.xml"
fi
echo "Mounty source validation passed."
