#!/usr/bin/env bash
set -Eeuo pipefail

found=false
for file in \
    "${XDG_CONFIG_HOME:-$HOME/.config}/gtk-4.0/settings.ini" \
    "${XDG_CONFIG_HOME:-$HOME/.config}/gtk-4.0/settings.ini.d"/*.ini; do
    [[ -e "$file" ]] || continue
    if grep -nH -E '^[[:space:]]*gtk-application-prefer-dark-theme[[:space:]]*=' "$file"; then
        found=true
    fi
done

if $found; then
    cat <<'MSG'

The lines above use a deprecated GTK setting. Libadwaita applications obtain
appearance through AdwStyleManager and the desktop Settings portal instead.
Remove or comment only those gtk-application-prefer-dark-theme lines if you
want to eliminate the terminal warning. Mounty does not change this setting.
MSG
    exit 1
fi

echo "No deprecated GTK 4 dark-theme setting was found."
