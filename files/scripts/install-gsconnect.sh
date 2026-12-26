#!/usr/bin/env bash
set -eoux pipefail

# Install tooling
dnf -y install glib2-devel meson sassc cmake dbus-devel

# GSConnect (commented out until G49 support)
meson setup --prefix=/usr /usr/share/gnome-shell/extensions/gsconnect@andyholmes.github.io /usr/share/gnome-shell/extensions/gsconnect@andyholmes.github.io/_build
meson install -C /usr/share/gnome-shell/extensions/gsconnect@andyholmes.github.io/_build --skip-subprojects
# GSConnect installs schemas to /usr/share/glib-2.0/schemas and meson compiles them automatically

# Cleanup
dnf -y remove glib2-devel meson sassc cmake dbus-devel
