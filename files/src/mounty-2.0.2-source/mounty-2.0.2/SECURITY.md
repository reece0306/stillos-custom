# Mounty security model

## Privilege boundary

The graphical process is never root. It sends an allow-listed action and a JSON object to the root system D-Bus service. The service validates the action, obtains the caller identity from the system bus and uses polkit for changes that require administrative authority.

The service starts `/usr/libexec/mounty/mounty-worker`, which must be owned by root and must not be group- or world-writable. The worker accepts exactly one action and one bounded JSON request on standard input.

## Secrets

SMB passwords are carried in the local D-Bus request and worker standard input. They are not placed in process arguments. Persistent credentials are stored as root-owned mode `0600` files. Temporary `smbclient` authentication files are stored below `/run/mounty` and removed after use.

## Configuration writes

Mounty manages marked blocks in `/etc/fstab`. Before each change it:

1. Checks for malformed or overlapping Mounty blocks.
2. Creates a timestamped backup.
3. Writes through a temporary file and atomic rename.
4. Runs `findmnt --verify`.
5. Rolls back both fstab and Mounty state when validation or final mounting fails.

## Path validation

Mount points must be absolute, cannot be `/`, cannot resolve through symbolic links and cannot be below critical system trees such as `/etc`, `/usr`, `/boot`, `/proc`, `/sys` or `/dev`.

## Job lifetime

Only one storage job runs at a time. Each host command has a timeout. The D-Bus service tracks the calling unique bus name and terminates the worker when that client disconnects. The GUI can explicitly cancel a job, which terminates the worker process group.

## iSCSI

Mounty never formats or partitions disks. It operates only on an explicitly selected target and an existing filesystem UUID. Non-filesystem block signatures are excluded.

## Reporting issues

Do not include passwords, credential files or complete private network inventories in reports. Include the relevant Activity output and `journalctl -u mountyd.service -b` with sensitive values removed.
