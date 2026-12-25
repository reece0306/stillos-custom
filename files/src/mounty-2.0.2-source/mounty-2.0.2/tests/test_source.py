from __future__ import annotations

import ast
import pathlib
import subprocess
import unittest
import xml.etree.ElementTree as ET

ROOT = pathlib.Path(__file__).resolve().parents[1]


class SourceTests(unittest.TestCase):
    def test_python_sources_parse(self) -> None:
        paths = list((ROOT / "src").rglob("*.py")) + [ROOT / "daemon" / "mountyd", ROOT / "daemon" / "mounty-worker"]
        for path in paths:
            with self.subTest(path=path):
                ast.parse(path.read_text(encoding="utf-8"))

    def test_shell_sources_parse(self) -> None:
        paths = [
            ROOT / "run-from-source.sh",
            ROOT / "install-app.sh",
            ROOT / "install-system-service.sh",
            ROOT / "uninstall.sh",
            ROOT / "build-appimage.sh",
            ROOT / "build-appimage-container.sh",
            ROOT / "build-flatpak.sh",
            ROOT / "tools" / "deps.sh",
            ROOT / "tools" / "check-gtk-settings.sh",
            ROOT / "packaging" / "appimage" / "AppRun",
            ROOT / "packaging" / "appimage" / "install-service",
            ROOT / "packaging" / "appimage" / "uninstall-service",
            ROOT / "packaging" / "flatpak" / "mounty-launcher",
        ]
        for path in paths:
            with self.subTest(path=path):
                subprocess.run(["bash", "-n", str(path)], check=True)

    def test_xml_files_parse(self) -> None:
        paths = [
            ROOT / "data" / "io.pmhs.Mounty.metainfo.xml",
            ROOT / "daemon" / "io.pmhs.Mounty.policy",
            ROOT / "daemon" / "io.pmhs.Mounty.Service.conf",
            ROOT / "daemon" / "io.pmhs.Mounty.Service.xml",
        ]
        for path in paths:
            with self.subTest(path=path):
                ET.parse(path)

    def test_gui_actions_are_wired_to_worker(self) -> None:
        gui = (ROOT / "src" / "mounty" / "window.py").read_text()
        worker = (ROOT / "daemon" / "mounty-worker").read_text()
        for action in (
            "status", "install-dependencies", "nfs-discover", "add-nfs",
            "cifs-discover", "add-cifs", "iscsi-discover", "iscsi-devices",
            "add-iscsi", "inventory", "mount", "unmount", "remove", "diagnose",
        ):
            with self.subTest(action=action):
                self.assertIn(action, gui)
                self.assertIn(f'"{action}"', worker)


    def test_distribution_detection_is_nounset_safe(self) -> None:
        cases = {
            "cachyos": ("ID=cachyos\nID_LIKE=arch\n", "arch"),
            "arch": ("ID=arch\n", "arch"),
            "fedora": ("ID=fedora\n", "fedora"),
            "debian": ("ID=debian\n", "debian"),
        }
        import tempfile
        for name, (contents, expected) in cases.items():
            with self.subTest(name=name), tempfile.TemporaryDirectory() as temporary:
                os_release = pathlib.Path(temporary) / "os-release"
                os_release.write_text(contents, encoding="utf-8")
                command = (
                    "set -Eeuo pipefail; "
                    f"source {str(ROOT / 'tools' / 'deps.sh')!r}; "
                    f"MOUNTY_OS_RELEASE={str(os_release)!r} mounty_detect_family"
                )
                result = subprocess.run(
                    ["bash", "-c", command],
                    check=True,
                    text=True,
                    capture_output=True,
                )
                self.assertEqual(result.stdout.strip(), expected)

    def test_distribution_detection_does_not_leak_os_release_variables(self) -> None:
        import tempfile
        with tempfile.TemporaryDirectory() as temporary:
            os_release = pathlib.Path(temporary) / "os-release"
            os_release.write_text("ID=cachyos\nID_LIKE=arch\nNAME=Injected\n", encoding="utf-8")
            command = (
                "set -Eeuo pipefail; unset ID ID_LIKE NAME || true; "
                f"source {str(ROOT / 'tools' / 'deps.sh')!r}; "
                f"MOUNTY_OS_RELEASE={str(os_release)!r} mounty_detect_family >/dev/null; "
                "[[ -z ${ID+x} && -z ${ID_LIKE+x} && -z ${NAME+x} ]]"
            )
            subprocess.run(["bash", "-c", command], check=True)

    def test_version_is_consistent(self) -> None:
        expected = "2.0.2"
        checks = [
            ROOT / "src" / "mounty" / "__init__.py",
            ROOT / "daemon" / "mountyd",
            ROOT / "daemon" / "mounty-worker",
            ROOT / "build-appimage.sh",
            ROOT / "build-flatpak.sh",
            ROOT / "install-app.sh",
            ROOT / "install-system-service.sh",
            ROOT / "README.md",
        ]
        for path in checks:
            with self.subTest(path=path):
                self.assertIn(expected, path.read_text(encoding="utf-8"))

    def test_no_hardcoded_python_minor(self) -> None:
        scripts = "\n".join(path.read_text() for path in ROOT.glob("*.sh"))
        self.assertNotIn("/usr/bin/python3.13", scripts)
        self.assertNotIn("/usr/bin/python3.14", scripts)


    def test_dynamic_preferences_content_uses_stable_bins(self) -> None:
        window = (ROOT / "src" / "mounty" / "window.py").read_text()
        self.assertIn("self.shares_content = Adw.Bin()", window)
        self.assertIn("self.diagnostic_content = Adw.Bin()", window)
        self.assertIn("self.shares_content.set_child", window)
        self.assertIn("self.diagnostic_content.set_child", window)
        self.assertNotIn("self.shares_group.remove", window)
        self.assertNotIn("self.diagnostic_group.remove", window)

    def test_appearance_uses_libadwaita_style_manager(self) -> None:
        application = (ROOT / "src" / "mounty" / "application.py").read_text()
        self.assertIn("Adw.StyleManager.get_default()", application)
        self.assertIn("Adw.ColorScheme.DEFAULT", application)
        self.assertNotIn("Gtk.Settings", application)
        self.assertNotIn("gtk_application_prefer_dark_theme", application)

    def test_runtime_uses_dbus_not_repeated_pkexec(self) -> None:
        backend = (ROOT / "src" / "mounty" / "backend.py").read_text()
        self.assertIn("Gio.DBusProxy", backend)
        self.assertNotIn("pkexec", backend)

    def test_password_is_json_payload_not_process_argument(self) -> None:
        backend = (ROOT / "src" / "mounty" / "backend.py").read_text()
        self.assertIn("json.dumps(payload", backend)
        self.assertNotIn('payload["password"]', backend)

    def test_service_uses_system_bus_name_for_polkit(self) -> None:
        service = (ROOT / "daemon" / "mountyd").read_text()
        self.assertIn("--system-bus-name", service)
        self.assertIn("--allow-user-interaction", service)

    def test_service_cancels_abandoned_client_jobs(self) -> None:
        service = (ROOT / "daemon" / "mountyd").read_text()
        self.assertIn("NameOwnerChanged", service)
        self.assertIn("_terminate_job", service)


if __name__ == "__main__":
    unittest.main()
