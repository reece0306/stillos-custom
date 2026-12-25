from __future__ import annotations

import importlib.machinery
import importlib.util
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKER = ROOT / "daemon" / "mounty-worker"
loader = importlib.machinery.SourceFileLoader("mounty_worker", str(WORKER))
spec = importlib.util.spec_from_loader(loader.name, loader)
assert spec is not None
worker = importlib.util.module_from_spec(spec)
loader.exec_module(worker)


class WorkerTests(unittest.TestCase):
    def test_fstab_escape_round_trip(self) -> None:
        value = r"//server/My Share\folder"
        self.assertEqual(worker.fstab_unescape(worker.fstab_escape(value)), value)

    def test_mount_target_validation(self) -> None:
        self.assertEqual(worker.validate_mount_target("/mnt/example"), "/mnt/example")
        for value in ("/", "relative", "/etc/test", "/usr/local/share"):
            with self.subTest(value=value):
                with self.assertRaises(worker.MountyError):
                    worker.validate_mount_target(value)

    def test_mount_target_rejects_symlink_component(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            real = root / "real"
            real.mkdir()
            link = root / "link"
            link.symlink_to(real, target_is_directory=True)
            with self.assertRaises(worker.MountyError):
                worker.validate_mount_target(str(link / "share"))

    def test_nfs_ipv6_source(self) -> None:
        self.assertEqual(
            worker.normalized_nfs_source("2001:db8::1", "/tank/share"),
            "[2001:db8::1]:/tank/share",
        )

    def test_showmount_parser(self) -> None:
        output = "Export list for nas:\n/tank/media 192.168.1.0/24\n/tank/backups *\n/tank/media 192.168.1.0/24\n"
        exports = worker.parse_showmount_exports(output)
        self.assertEqual([item["path"] for item in exports], ["/tank/media", "/tank/backups"])

    def test_smb_parser_only_returns_disks(self) -> None:
        output = "Disk|Media|Movies\nIPC|IPC$|IPC\nPrinter|Office|Printer\nDisk|Backups$|Hidden\n"
        shares = worker.parse_smbclient_shares(output)
        self.assertEqual([item["name"] for item in shares], ["Media", "Backups$"])
        self.assertTrue(shares[1]["hidden"])

    def test_iscsi_discovery_parser_deduplicates(self) -> None:
        output = (
            "192.168.1.9:3260,1 iqn.2026-01.local:test\n"
            "192.168.1.9:3260,1 iqn.2026-01.local:test\n"
            "192.168.1.10:3260,1 iqn.2026-01.local:other\n"
        )
        targets = worker.parse_discovery(output)
        self.assertEqual(len(targets), 2)

    def test_secret_preserves_spaces(self) -> None:
        self.assertEqual(worker.secret_text("  secret  ", "password"), "  secret  ")

    def test_iscsi_fstab_has_service_ordering(self) -> None:
        entry = worker.record_fstab_entry({
            "type": "iscsi",
            "source": "UUID=abc",
            "target": "/mnt/iscsi",
            "fstype": "ext4",
            "automount": True,
        })
        self.assertIn("x-systemd.requires=iscsi.service", entry)
        self.assertIn("x-systemd.automount", entry)

    def test_incomplete_managed_block_is_not_removed(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            fstab = root / "fstab"
            original = "# BEGIN MOUNTY broken nfs\nserver:/share /mnt/share nfs defaults 0 0\n"
            fstab.write_text(original)
            old = (worker.FSTAB, worker.CONFIG_DIR, worker.STATE_FILE, worker.CREDENTIAL_DIR, worker.BACKUP_DIR, worker.RUN_DIR)
            try:
                worker.FSTAB = fstab
                worker.CONFIG_DIR = root / "config"
                worker.STATE_FILE = worker.CONFIG_DIR / "shares.json"
                worker.CREDENTIAL_DIR = worker.CONFIG_DIR / "credentials"
                worker.BACKUP_DIR = worker.CONFIG_DIR / "backups"
                worker.RUN_DIR = root / "run"
                with self.assertRaises(worker.MountyError):
                    worker.remove_managed_block("broken")
                self.assertEqual(fstab.read_text(), original)
            finally:
                (worker.FSTAB, worker.CONFIG_DIR, worker.STATE_FILE, worker.CREDENTIAL_DIR, worker.BACKUP_DIR, worker.RUN_DIR) = old


if __name__ == "__main__":
    unittest.main()
