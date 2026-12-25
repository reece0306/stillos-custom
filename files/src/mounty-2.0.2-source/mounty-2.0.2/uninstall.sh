#!/usr/bin/env bash
set -Eeuo pipefail
if [[ $EUID -ne 0 ]]; then exec sudo -- "$0" "$@"; fi
systemctl stop mountyd.service 2>/dev/null || true
rm -f /usr/bin/mounty
rm -rf /usr/lib/mounty /usr/libexec/mounty
rm -f /usr/share/applications/io.pmhs.Mounty.desktop
rm -f /usr/share/metainfo/io.pmhs.Mounty.metainfo.xml
rm -f /usr/share/icons/hicolor/scalable/apps/io.pmhs.Mounty.svg
rm -f /usr/share/icons/hicolor/symbolic/apps/io.pmhs.Mounty-symbolic.svg
rm -f /usr/share/dbus-1/system-services/io.pmhs.Mounty.Service.service
rm -f /usr/share/dbus-1/system.d/io.pmhs.Mounty.Service.conf
rm -f /usr/share/polkit-1/actions/io.pmhs.Mounty.policy
rm -f /usr/lib/systemd/system/mountyd.service /lib/systemd/system/mountyd.service
rm -rf /usr/share/mounty /usr/share/doc/mounty
systemctl daemon-reload
printf 'Mounty application and service removed.\n'
printf 'Managed share configuration remains in /etc/mounty and /etc/fstab.\n'
