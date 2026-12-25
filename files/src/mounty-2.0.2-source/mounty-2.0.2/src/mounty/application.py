from __future__ import annotations

import sys

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gio, Gtk

from . import APP_ID, APP_NAME, APP_VERSION
from .window import MountyWindow


class MountyApplication(Adw.Application):
    def __init__(self) -> None:
        super().__init__(application_id=APP_ID, flags=Gio.ApplicationFlags.DEFAULT_FLAGS)

        # Libadwaita owns application appearance. Do not use the deprecated
        # GtkSettings:gtk-application-prefer-dark-theme property. DEFAULT
        # follows the desktop portal/system preference.
        self.style_manager = Adw.StyleManager.get_default()
        self.style_manager.set_color_scheme(Adw.ColorScheme.DEFAULT)

        self.window: MountyWindow | None = None
        self.menu_model = Gio.Menu()
        self.menu_model.append("About Mounty", "app.about")
        self.menu_model.append("Quit", "app.quit")

        quit_action = Gio.SimpleAction.new("quit", None)
        quit_action.connect("activate", lambda *_: self._quit_requested())
        self.add_action(quit_action)
        self.set_accels_for_action("app.quit", ["<Primary>q"])

        about_action = Gio.SimpleAction.new("about", None)
        about_action.connect("activate", lambda *_: self._show_about())
        self.add_action(about_action)

    def do_activate(self) -> None:
        if self.window is None:
            self.window = MountyWindow(self)
        self.window.present()

    def _quit_requested(self) -> None:
        if self.window:
            self.window.request_quit()
        else:
            self.quit()

    def _show_about(self) -> None:
        about = Adw.AboutDialog(
            application_name=APP_NAME,
            application_icon=APP_ID,
            version=APP_VERSION,
            developer_name="PM Home Solutions",
            copyright="© 2026 Peter Haworth",
            license_type=Gtk.License.MIT_X11,
            comments="A safe graphical manager for persistent NFS, SMB/CIFS and iSCSI storage on Linux.",
            website="https://pmhs.au",
        )
        about.add_credit_section("Built for", ["Linux storage administrators and home-lab users"])
        if self.window:
            about.present(self.window)


def main() -> int:
    application = MountyApplication()
    return application.run(sys.argv)
