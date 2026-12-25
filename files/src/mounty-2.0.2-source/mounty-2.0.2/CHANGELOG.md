# Changelog

## 2.0.2 — 2026-07-21

- Fixed libadwaita critical warnings when refreshing Managed Shares or Diagnostics.
- Replaced dynamic `AdwPreferencesGroup.remove()` calls with stable `AdwBin` content hosts.
- Explicitly routes appearance through `AdwStyleManager` rather than deprecated GTK dark-theme settings.
- Added a GTK settings checker for systems that still set `gtk-application-prefer-dark-theme`.
- Added regression tests covering dynamic content replacement and appearance API usage.

## 2.0.1 — 2026-07-21

- Fixed `tools/deps.sh` failing under `set -u` with `id: unbound variable`.
- Isolated `/etc/os-release` parsing so it cannot overwrite installer variables.
- Added executable distribution-detection regression tests for CachyOS/Arch, Fedora and Debian.
- Added an explicit dependency-command preflight before package installation.

## 2.0.0 — 2026-07-21

- Rebuilt the interface with GTK 4 and libadwaita.
- Replaced terminal and Tk control flow with finite background D-Bus jobs.
- Added a privileged, allow-listed system service with polkit authorization.
- Added NFS export, SMB share and iSCSI target/filesystem discovery.
- Added atomic fstab management, rollback, diagnostics and repair.
