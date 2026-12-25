#!/usr/bin/env bash
set -Eeuo pipefail

mounty_detect_family() {
    local os_release="${MOUNTY_OS_RELEASE:-/etc/os-release}"
    [[ -r "$os_release" ]] || { echo "Cannot read $os_release" >&2; return 1; }

    # Read os-release in a subshell so it cannot overwrite variables in the
    # calling installer. Keep each assignment separate so this remains safe
    # with `set -u` (nounset).
    local -a release_values=()
    mapfile -t release_values < <(
        set +u
        # shellcheck disable=SC1090
        source "$os_release"
        printf '%s\n%s\n' "${ID:-}" "${ID_LIKE:-}"
    )

    local distro_id="${release_values[0]:-}"
    local distro_like="${release_values[1]:-}"
    local all="${distro_id} ${distro_like}"

    if [[ "$all" =~ (arch|cachyos|endeavouros|manjaro) ]]; then
        printf 'arch\n'
    elif [[ "$all" =~ (fedora|rhel|centos|nobara|bazzite) ]]; then
        printf 'fedora\n'
    elif [[ "$all" =~ (debian|ubuntu|linuxmint|pop) ]]; then
        printf 'debian\n'
    else
        printf 'unknown\n'
    fi
}

mounty_package_command() {
    local family="$1"
    case "$family" in
        arch)
            printf '%s\0' pacman -S --needed --noconfirm \
                python python-gobject gtk4 libadwaita polkit \
                nfs-utils cifs-utils smbclient open-iscsi util-linux iproute2
            ;;
        fedora)
            printf '%s\0' dnf install -y \
                python3 python3-gobject gtk4 libadwaita polkit \
                nfs-utils cifs-utils samba-client iscsi-initiator-utils util-linux iproute
            ;;
        debian)
            printf '%s\0' apt-get install -y \
                python3 python3-gi gir1.2-gtk-4.0 gir1.2-adw-1 policykit-1 \
                nfs-common cifs-utils smbclient open-iscsi util-linux iproute2
            ;;
        *) return 1 ;;
    esac
}

mounty_print_install_hint() {
    local family
    family="$(mounty_detect_family)"
    case "$family" in
        arch) echo 'sudo pacman -S --needed python python-gobject gtk4 libadwaita polkit nfs-utils cifs-utils smbclient open-iscsi util-linux iproute2' ;;
        fedora) echo 'sudo dnf install python3 python3-gobject gtk4 libadwaita polkit nfs-utils cifs-utils samba-client iscsi-initiator-utils util-linux iproute' ;;
        debian) echo 'sudo apt update && sudo apt install python3 python3-gi gir1.2-gtk-4.0 gir1.2-adw-1 policykit-1 nfs-common cifs-utils smbclient open-iscsi util-linux iproute2' ;;
        *) echo 'Install Python 3, PyGObject, GTK 4, libadwaita, polkit, nfs-utils/nfs-common, cifs-utils, smbclient and open-iscsi.' ;;
    esac
}
