#!/usr/bin/env bash
set -Eeuo pipefail
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=tools/deps.sh
source "$ROOT/tools/deps.sh"
PYTHON="${PYTHON:-$(command -v python3 || true)}"

if [[ -z "$PYTHON" ]]; then
    echo "Python 3 is not installed." >&2
    mounty_print_install_hint >&2
    exit 1
fi

if ! "$PYTHON" - <<'PY' >/dev/null 2>&1
import gi
gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Gtk, Adw
assert hasattr(Adw, "AlertDialog"), "libadwaita 1.5 or newer is required"
PY
then
    echo "GTK 4, libadwaita or PyGObject is missing." >&2
    echo "Install with:" >&2
    mounty_print_install_hint >&2
    echo >&2
    echo "Or run: sudo ./install-app.sh" >&2
    exit 1
fi

if ! gdbus call --system \
    --dest io.pmhs.Mounty.Service \
    --object-path /io/pmhs/Mounty/Service \
    --method io.pmhs.Mounty.Service1.GetVersion >/dev/null 2>&1; then
    echo "Warning: the Mounty system service is not installed or not running." >&2
    echo "Install it with: sudo ./install-system-service.sh" >&2
fi

export PYTHONPATH="$ROOT/src${PYTHONPATH:+:$PYTHONPATH}"
export MOUNTY_DATA_DIR="$ROOT/data"
cd "$ROOT"
exec "$PYTHON" -m mounty "$@"
