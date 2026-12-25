#!/usr/bin/env bash
set -Eeuo pipefail

ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=tools/deps.sh
source "$ROOT/tools/deps.sh"
INSTALL_PACKAGES=true
[[ "${1:-}" == "--no-packages" ]] && INSTALL_PACKAGES=false

if [[ $EUID -ne 0 ]]; then
    exec sudo -- "$0" "$@"
fi

if $INSTALL_PACKAGES; then
    family="$(mounty_detect_family)"
    if [[ "$family" == "unknown" ]]; then
        echo "Unsupported distribution for automatic package installation." >&2
        mounty_print_install_hint >&2
        exit 1
    fi
    if [[ "$family" == "debian" ]]; then
        export DEBIAN_FRONTEND=noninteractive
        apt-get update
    fi
    package_command=()
    mapfile -d '' -t package_command < <(mounty_package_command "$family")
    if (( ${#package_command[@]} == 0 )); then
        echo "Could not determine the dependency installation command for: $family" >&2
        exit 1
    fi
    printf 'Installing Mounty dependencies for %s...\n' "$family"
    "${package_command[@]}"
fi

install -d -m 0755 /usr/libexec/mounty
install -o root -g root -m 0755 "$ROOT/daemon/mountyd" /usr/libexec/mounty/mountyd
install -o root -g root -m 0755 "$ROOT/daemon/mounty-worker" /usr/libexec/mounty/mounty-worker

install -d -m 0755 /usr/share/dbus-1/system-services /usr/share/dbus-1/system.d
install -o root -g root -m 0644 "$ROOT/daemon/io.pmhs.Mounty.Service.service" /usr/share/dbus-1/system-services/
install -o root -g root -m 0644 "$ROOT/daemon/io.pmhs.Mounty.Service.conf" /usr/share/dbus-1/system.d/

install -d -m 0755 /usr/share/polkit-1/actions
install -o root -g root -m 0644 "$ROOT/daemon/io.pmhs.Mounty.policy" /usr/share/polkit-1/actions/

systemd_dir=/usr/lib/systemd/system
[[ -d /lib/systemd/system && ! -d /usr/lib/systemd/system ]] && systemd_dir=/lib/systemd/system
install -d -m 0755 "$systemd_dir"
install -o root -g root -m 0644 "$ROOT/daemon/mountyd.service" "$systemd_dir/mountyd.service"

install -d -m 0755 /usr/share/doc/mounty
install -o root -g root -m 0644 "$ROOT/README.md" /usr/share/doc/mounty/README.md
install -o root -g root -m 0644 "$ROOT/SECURITY.md" /usr/share/doc/mounty/SECURITY.md

# Handle service stuff in the build process
#systemctl daemon-reload
#systemctl restart mountyd.service 2>/dev/null || true
#systemctl enable --now iscsid.service 2>/dev/null || true
#systemctl enable iscsi.service 2>/dev/null || true

echo "Mounty system service 2.0.2 installed."
echo "Check it with: gdbus call --system --dest io.pmhs.Mounty.Service --object-path /io/pmhs/Mounty/Service --method io.pmhs.Mounty.Service1.GetVersion"
