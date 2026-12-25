# Mounty 2.0.2

Mounty is a GTK 4 and libadwaita desktop application for discovering, mounting and repairing persistent NFS, SMB/CIFS and iSCSI storage on Linux.

Version 2.0 replaces the terminal-menu and Tk prototypes with a real desktop architecture:

- A normal unprivileged GTK/libadwaita GUI.
- A root-owned system D-Bus service.
- Per-operation polkit authorization.
- A separate allow-listed worker for finite storage jobs.
- Live progress and log events over D-Bus.
- Automatic cancellation if the GUI disconnects.

The GUI never edits `/etc/fstab`, runs a package manager or invokes mount tools directly.

## Features

- Discover NFS exports from a specified server with `showmount`.
- Discover authenticated or guest SMB disk shares with `smbclient`.
- Discover iSCSI targets, explicitly select a target, then select an existing filesystem by UUID.
- Create local mount folders with appropriate ownership and permissions.
- Optional systemd automounts with network-aware timeouts.
- Root-only CIFS credential files under `/etc/mounty/credentials`.
- Atomic, validated `/etc/fstab` updates with timestamped rollback copies.
- Mount, unmount and remove Mounty-managed entries.
- Read-only diagnostics or bounded automatic repair.
- A failed share never stops diagnostics for the remaining shares.
- No disk partitioning or formatting.

## CachyOS / Arch quick start from source

```bash
cd mounty-2.0.2
sudo ./install-system-service.sh
./run-from-source.sh
```

`install-system-service.sh` detects Arch/CachyOS, Fedora/Nobara and Debian/Ubuntu package families. It does not contain a hard-coded Python minor version.

For a normal system installation:

```bash
sudo ./install-app.sh
mounty
```

## AppImage

The AppImage contains the GUI runtime. The privileged service is installed once because mount, iSCSI, package-manager and `/etc/fstab` operations must run on the host rather than inside a portable application image.

Recommended reproducible build:

```bash
./build-appimage-container.sh
```

Native build, when GTK 4, libadwaita 1.5+, PyGObject, `rsync` and the build tools are installed:

```bash
./build-appimage.sh
```

The output is written to `dist/Mounty-2.0.2-x86_64.AppImage`.

Install the service once, then launch normally:

```bash
chmod +x dist/Mounty-2.0.2-x86_64.AppImage
dist/Mounty-2.0.2-x86_64.AppImage --install-service
dist/Mounty-2.0.2-x86_64.AppImage
```

Remove only the service with:

```bash
dist/Mounty-2.0.2-x86_64.AppImage --uninstall-service
```

Mount configurations under `/etc/mounty` and `/etc/fstab` are deliberately retained.

## Flatpak

```bash
./build-flatpak.sh
sudo ./install-system-service.sh
flatpak install --user ./dist/Mounty-2.0.2.flatpak
flatpak run io.pmhs.Mounty
```

The Flatpak has permission to talk only to `io.pmhs.Mounty.Service` on the system bus. It does not receive broad host filesystem access.

## NFS discovery notes

NFS discovery uses `showmount -e SERVER`, which depends on rpcbind/mountd advertisement. Some NFSv4-only servers do not expose an export list through this interface. Manual export entry remains available for those servers.

## SMB discovery notes

SMB discovery uses `smbclient -g -L SERVER`. Credentials are written to a temporary root-only authentication file for the duration of discovery and deleted immediately afterward. Passwords are not placed in command-line arguments or logs.

## iSCSI safety

Mounty performs SendTargets discovery, requires an explicit IQN selection and lists only recognised filesystems with UUIDs. It rejects swap, LUKS containers, LVM members, RAID members, ZFS members, bcache and similar non-mountable block signatures. It never partitions or formats a device.

## Files and services

| Path | Purpose |
|---|---|
| `/usr/libexec/mounty/mountyd` | Root system D-Bus service |
| `/usr/libexec/mounty/mounty-worker` | Allow-listed storage worker |
| `/etc/mounty/shares.json` | Root-only managed-share state |
| `/etc/mounty/credentials/` | Root-only CIFS credentials |
| `/etc/mounty/backups/` | Timestamped fstab backups |
| `/run/mounty/` | Temporary runtime files |
| `mountyd.service` | D-Bus-activated systemd unit |

Service logs:

```bash
journalctl -u mountyd.service -b
```

## GTK/libadwaita terminal messages

Mounty uses `AdwStyleManager` for system light/dark appearance. On some KDE or custom GTK setups, a user configuration file may still contain the deprecated GTK 4 key `gtk-application-prefer-dark-theme`. Libadwaita prints a warning when that external setting is present; Mounty does not set it.

Check the current user configuration with:

```bash
./tools/check-gtk-settings.sh
```

The checker only reports matching files and lines. It does not edit desktop settings. Removing or commenting the reported GTK 4 key allows the desktop Settings portal to provide the appearance preference.

## Validation

```bash
./tools/validate-source.sh
```

The validation suite covers source parsing, shell syntax, XML, action wiring, D-Bus/polkit architecture, unsafe mount paths, NFS/SMB/iSCSI parsers, fstab escaping and damaged managed-block protection.

## Removal

```bash
sudo ./uninstall.sh
```

This removes the application and service but intentionally keeps managed storage configuration. Remove shares inside Mounty before uninstalling when you also want their managed fstab blocks removed.

## License

MIT. See `LICENSE`.
