from __future__ import annotations

import datetime as dt
import json
from typing import Any, Callable

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, GLib, Gtk, Pango

from . import APP_NAME, APP_VERSION
from .backend import BackendRunner


class MountyWindow(Adw.ApplicationWindow):
    def __init__(self, application: Adw.Application) -> None:
        super().__init__(application=application, title=APP_NAME)
        self.set_default_size(1100, 760)
        self.set_size_request(760, 560)

        self.runner = BackendRunner()
        self._helper_available = self.runner.helper_installed()
        self._helper_trusted = False
        self._force_closing = False
        self._current_action = ""
        self._last_summary: dict[str, Any] | None = None
        self._refresh_after_job = False
        self._task_buttons: list[Gtk.Widget] = []
        self._dynamic_task_buttons: list[Gtk.Widget] = []
        self._shares: list[dict[str, Any]] = []
        self._nfs_exports: list[dict[str, str]] = []
        self._cifs_shares: list[dict[str, Any]] = []
        self._iscsi_targets: list[dict[str, str]] = []
        self._iscsi_devices: list[dict[str, Any]] = []

        self.toast_overlay = Adw.ToastOverlay()
        self.stack = Adw.ViewStack()
        self.stack.set_vexpand(True)

        self._build_pages()
        self._build_window_chrome()
        self._load_css()
        self._update_helper_state()
        self.connect("close-request", self._on_close_request)
        if self._helper_available:
            GLib.idle_add(self._startup_status_check)

    # ---------- Window and common widgets ----------

    def _build_window_chrome(self) -> None:
        header = Adw.HeaderBar()
        title = Adw.WindowTitle(title="Mounty", subtitle="Network storage manager")
        header.set_title_widget(title)

        self.header_spinner = Gtk.Spinner()
        self.header_spinner.set_tooltip_text("A storage operation is running")
        header.pack_start(self.header_spinner)

        menu_button = Gtk.MenuButton(icon_name="open-menu-symbolic", tooltip_text="Main menu")
        menu_button.set_menu_model(self.get_application().menu_model)
        header.pack_end(menu_button)

        body = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        sidebar = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        sidebar.add_css_class("mounty-sidebar")
        sidebar.set_size_request(230, -1)

        brand = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        brand.set_margin_top(18)
        brand.set_margin_bottom(14)
        brand.set_margin_start(18)
        brand.set_margin_end(18)
        brand_icon = Gtk.Image.new_from_icon_name("io.pmhs.Mounty")
        brand_icon.set_pixel_size(42)
        brand.append(brand_icon)
        brand_text = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        brand_title = Gtk.Label(label="Mounty", xalign=0)
        brand_title.add_css_class("title-3")
        brand_subtitle = Gtk.Label(label="Storage manager  •  2.0", xalign=0)
        brand_subtitle.add_css_class("dim-label")
        brand_text.append(brand_title)
        brand_text.append(brand_subtitle)
        brand.append(brand_text)
        sidebar.append(brand)

        self.navigation = Gtk.ListBox(selection_mode=Gtk.SelectionMode.SINGLE)
        self.navigation.add_css_class("navigation-sidebar")
        self.navigation.set_margin_start(10)
        self.navigation.set_margin_end(10)
        pages = (
            ("overview", "Overview", "go-home-symbolic"),
            ("add", "Add storage", "list-add-symbolic"),
            ("shares", "Managed shares", "drive-harddisk-symbolic"),
            ("diagnostics", "Diagnostics", "system-run-symbolic"),
            ("activity", "Activity", "utilities-terminal-symbolic"),
        )
        self._nav_names: list[str] = []
        for name, label, icon_name in pages:
            row = Gtk.ListBoxRow()
            item = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
            item.set_margin_top(10)
            item.set_margin_bottom(10)
            item.set_margin_start(10)
            item.set_margin_end(10)
            item.append(Gtk.Image.new_from_icon_name(icon_name))
            text = Gtk.Label(label=label, xalign=0)
            text.set_hexpand(True)
            item.append(text)
            row.set_child(item)
            self.navigation.append(row)
            self._nav_names.append(name)
        self.navigation.connect("row-selected", self._navigation_changed)
        sidebar.append(self.navigation)

        spacer = Gtk.Box()
        spacer.set_vexpand(True)
        sidebar.append(spacer)
        self.sidebar_status = Gtk.Label(label="●  Connecting to system service…", xalign=0)
        self.sidebar_status.add_css_class("dim-label")
        self.sidebar_status.set_margin_start(20)
        self.sidebar_status.set_margin_end(20)
        self.sidebar_status.set_margin_bottom(18)
        sidebar.append(self.sidebar_status)

        body.append(sidebar)
        separator = Gtk.Separator(orientation=Gtk.Orientation.VERTICAL)
        body.append(separator)
        self.stack.set_hexpand(True)
        body.append(self.stack)
        self.navigation.select_row(self.navigation.get_row_at_index(0))

        toolbar = Adw.ToolbarView()
        toolbar.add_top_bar(header)
        toolbar.set_content(body)
        self.toast_overlay.set_child(toolbar)
        self.set_content(self.toast_overlay)

    def _navigation_changed(self, _listbox: Gtk.ListBox, row: Gtk.ListBoxRow | None) -> None:
        if row is None:
            return
        index = row.get_index()
        if 0 <= index < len(self._nav_names):
            self.stack.set_visible_child_name(self._nav_names[index])

    def _show_page(self, name: str) -> None:
        self.stack.set_visible_child_name(name)
        if hasattr(self, "_nav_names") and name in self._nav_names:
            row = self.navigation.get_row_at_index(self._nav_names.index(name))
            if row is not None:
                self.navigation.select_row(row)

    def _build_pages(self) -> None:
        self.overview_page = self._build_overview_page()
        self.add_page = self._build_add_page()
        self.shares_page = self._build_shares_page()
        self.diagnostics_page = self._build_diagnostics_page()
        self.activity_page = self._build_activity_page()

        self.stack.add_titled_with_icon(self.overview_page, "overview", "Overview", "go-home-symbolic")
        self.stack.add_titled_with_icon(self.add_page, "add", "Add Share", "list-add-symbolic")
        self.stack.add_titled_with_icon(self.shares_page, "shares", "Shares", "drive-harddisk-symbolic")
        self.stack.add_titled_with_icon(self.diagnostics_page, "diagnostics", "Diagnostics", "system-run-symbolic")
        self.stack.add_titled_with_icon(self.activity_page, "activity", "Activity", "utilities-terminal-symbolic")

    def _load_css(self) -> None:
        provider = Gtk.CssProvider()
        import os
        data_dir = os.environ.get("MOUNTY_DATA_DIR", "")
        candidates = [
            os.path.join(data_dir, "style.css") if data_dir else "",
            "/app/share/mounty/style.css",
            "/usr/share/mounty/style.css",
            str(GLib.get_current_dir()) + "/data/style.css",
        ]
        for candidate in candidates:
            if not candidate:
                continue
            try:
                provider.load_from_path(candidate)
                display = Gdk.Display.get_default()
                if display:
                    Gtk.StyleContext.add_provider_for_display(
                        display, provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
                    )
                break
            except GLib.Error:
                continue

    @staticmethod
    def _button(label: str, callback: Callable[..., None], *, icon: str | None = None, style: str | None = None) -> Gtk.Button:
        button = Gtk.Button()
        if icon:
            button.set_child(Adw.ButtonContent(icon_name=icon, label=label))
        else:
            button.set_label(label)
        if style:
            button.add_css_class(style)
        button.set_valign(Gtk.Align.CENTER)
        button.connect("clicked", callback)
        return button

    def _task_button(
        self,
        label: str,
        callback: Callable[..., None],
        *,
        icon: str | None = None,
        style: str | None = None,
        dynamic: bool = False,
    ) -> Gtk.Button:
        button = self._button(label, callback, icon=icon, style=style)
        (self._dynamic_task_buttons if dynamic else self._task_buttons).append(button)
        button.set_sensitive(self._helper_available and self._helper_trusted and not self.runner.busy)
        return button

    def _all_task_buttons(self) -> list[Gtk.Widget]:
        return [*self._task_buttons, *self._dynamic_task_buttons]

    def _sync_task_sensitivity(self, installed: bool | None = None) -> None:
        if installed is None:
            installed = self._helper_available
        enabled = installed and self._helper_trusted and not self.runner.busy
        for button in self._all_task_buttons():
            button.set_sensitive(enabled)
        if hasattr(self, "status_button"):
            self.status_button.set_sensitive(installed and not self.runner.busy)
        if hasattr(self, "iscsi_probe_button"):
            self.iscsi_probe_button.set_sensitive(enabled and bool(self._iscsi_targets))
        if hasattr(self, "iscsi_add_button"):
            self.iscsi_add_button.set_sensitive(enabled and bool(self._iscsi_devices))

    @staticmethod
    def _entry(title: str, example: str = "") -> Adw.EntryRow:
        row = Adw.EntryRow(title=title)
        if example:
            row.set_tooltip_text(f"Example: {example}")
        return row

    @staticmethod
    def _switch(title: str, subtitle: str, active: bool = True) -> Adw.SwitchRow:
        row = Adw.SwitchRow(title=title, subtitle=subtitle)
        row.set_active(active)
        return row

    @staticmethod
    def _action_row(title: str, subtitle: str, button: Gtk.Widget, icon: str | None = None) -> Adw.ActionRow:
        row = Adw.ActionRow(title=title, subtitle=subtitle)
        if icon:
            row.add_prefix(Gtk.Image.new_from_icon_name(icon))
        row.add_suffix(button)
        row.set_activatable_widget(button)
        return row

    def _toast(self, message: str, timeout: int = 4) -> None:
        toast = Adw.Toast(title=message)
        toast.set_timeout(timeout)
        self.toast_overlay.add_toast(toast)

    def _alert(self, heading: str, body: str) -> None:
        dialog = Adw.AlertDialog(heading=heading, body=body)
        dialog.add_response("ok", "OK")
        dialog.set_default_response("ok")
        dialog.set_close_response("ok")
        dialog.present(self)

    def _confirm(self, heading: str, body: str, confirm_label: str, callback: Callable[[], None], destructive: bool = False) -> None:
        dialog = Adw.AlertDialog(heading=heading, body=body)
        dialog.add_response("cancel", "Cancel")
        dialog.add_response("confirm", confirm_label)
        dialog.set_default_response("cancel")
        dialog.set_close_response("cancel")
        if destructive:
            dialog.set_response_appearance("confirm", Adw.ResponseAppearance.DESTRUCTIVE)

        def response(_: Adw.AlertDialog, response_id: str) -> None:
            if response_id == "confirm":
                callback()

        dialog.connect("response", response)
        dialog.present(self)

    # ---------- Overview ----------

    def _build_overview_page(self) -> Adw.PreferencesPage:
        page = Adw.PreferencesPage()

        hero = Adw.PreferencesGroup()
        hero_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=24)
        hero_box.add_css_class("mounty-hero")
        hero_box.set_margin_top(12)
        hero_box.set_margin_bottom(12)
        hero_box.set_margin_start(12)
        hero_box.set_margin_end(12)
        icon = Gtk.Image.new_from_icon_name("io.pmhs.Mounty")
        icon.set_pixel_size(88)
        hero_box.append(icon)
        text = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        text.set_valign(Gtk.Align.CENTER)
        title = Gtk.Label(label="Network storage, without the guesswork", xalign=0)
        title.add_css_class("title-1")
        title.set_wrap(True)
        description = Gtk.Label(
            label="Configure NFS, SMB/CIFS and iSCSI with safe persistence, clear diagnostics and automatic repair.",
            xalign=0,
        )
        description.add_css_class("dim-label")
        description.set_wrap(True)
        text.append(title)
        text.append(description)
        hero_box.append(text)
        hero.add(hero_box)
        page.add(hero)

        self.helper_banner = Adw.Banner(title="The Mounty system service is not installed. Storage actions are unavailable.")
        self.helper_banner.set_button_label("Installation help")
        self.helper_banner.connect("button-clicked", lambda *_: self._show_helper_help())

        status_group = Adw.PreferencesGroup(
            title="Host readiness",
            description="A root-owned D-Bus service performs only allow-listed storage operations after polkit authorization.",
        )
        self.helper_status_row = Adw.ActionRow(title="System service", subtitle="Checking installation…")
        self.helper_status_icon = Gtk.Image.new_from_icon_name("content-loading-symbolic")
        self.helper_status_row.add_prefix(self.helper_status_icon)
        status_group.add(self.helper_status_row)

        self.dependency_status_row = Adw.ActionRow(title="Storage dependencies", subtitle="Status not checked yet")
        self.dependency_status_icon = Gtk.Image.new_from_icon_name("dialog-question-symbolic")
        self.dependency_status_row.add_prefix(self.dependency_status_icon)
        self.status_button = self._task_button("Check", lambda *_: self.run_job("status", {}), icon="view-refresh-symbolic")
        self.dependency_status_row.add_suffix(self.status_button)
        self.dependency_status_row.set_activatable_widget(self.status_button)
        status_group.add(self.dependency_status_row)

        install_button = self._task_button(
            "Install or repair",
            lambda *_: self._confirm(
                "Install host dependencies?",
                "Mounty will use the host package manager to install NFS, CIFS and iSCSI client packages. Existing packages are kept.",
                "Install",
                lambda: self.run_job("install-dependencies", {}),
            ),
            icon="system-software-install-symbolic",
            style="suggested-action",
        )
        status_group.add(self._action_row(
            "Install dependencies",
            "Supports Arch/CachyOS, Fedora/Nobara and Debian/Ubuntu families.",
            install_button,
            "package-x-generic-symbolic",
        ))
        page.add(status_group)

        quick = Adw.PreferencesGroup(title="Quick actions")
        add_button = self._button("Add a share", lambda *_: self._show_page("add"), icon="list-add-symbolic", style="suggested-action")
        quick.add(self._action_row("Add network storage", "Set up NFS, SMB/CIFS or iSCSI.", add_button, "folder-remote-symbolic"))
        refresh_button = self._task_button("Refresh", lambda *_: self._open_and_refresh_shares(), icon="view-refresh-symbolic")
        quick.add(self._action_row("Managed shares", "View mount state and perform mount, unmount or removal actions.", refresh_button, "drive-harddisk-symbolic"))
        diagnose_button = self._task_button("Diagnose", lambda *_: self._open_diagnostics(False), icon="system-run-symbolic")
        quick.add(self._action_row("Check all shares", "Run bounded checks without changing configuration.", diagnose_button, "emblem-system-symbolic"))
        exit_button = self._button("Exit", lambda *_: self.request_quit(), icon="system-shutdown-symbolic")
        quick.add(self._action_row("Exit Mounty", "Close the application cleanly. Active operations require confirmation.", exit_button, "application-exit-symbolic"))
        page.add(quick)

        safety = Adw.PreferencesGroup(title="Safety by design")
        for title_text, subtitle_text, icon_name in (
            ("Atomic fstab updates", "Every change is validated, backed up and rolled back if it fails.", "document-save-symbolic"),
            ("Secrets stay out of process arguments", "SMB passwords travel through standard input and are stored in root-only files.", "channel-secure-symbolic"),
            ("No disk formatting", "iSCSI only exposes existing filesystems with a UUID; it never partitions or formats devices.", "security-high-symbolic"),
            ("Finite repairs", "Each share has timeouts and an independent error boundary, so one failure cannot trap the application.", "alarm-symbolic"),
        ):
            row = Adw.ActionRow(title=title_text, subtitle=subtitle_text)
            row.add_prefix(Gtk.Image.new_from_icon_name(icon_name))
            safety.add(row)
        page.add(safety)
        wrapper = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        wrapper.append(self.helper_banner)
        wrapper.append(page)
        return wrapper

    def _startup_status_check(self) -> bool:
        if not self.runner.busy and self._helper_available:
            self.run_job("status", {})
        return False

    def _show_helper_help(self) -> None:
        import os
        appimage = os.environ.get("APPIMAGE", "")
        if appimage:
            command = f'"{appimage}" --install-service'
            origin = "Open a terminal and run"
        else:
            command = "sudo ./install-system-service.sh"
            origin = "From the extracted source folder, run"
        self._alert(
            "Install the Mounty system service",
            f"{origin}:\n\n{command}\n\n"
            "This is a one-time installation of the root-owned D-Bus service, worker, systemd unit and polkit policy. Runtime operations then use D-Bus rather than repeatedly launching pkexec.",
        )

    def _update_helper_state(self) -> None:
        installed = self.runner.helper_installed()
        self._helper_available = installed
        self.helper_banner.set_revealed(not installed)
        if installed:
            if self._helper_trusted:
                self.helper_status_row.set_subtitle("Installed securely and ready")
                self.helper_status_icon.set_from_icon_name("emblem-ok-symbolic")
            else:
                self.helper_status_row.set_subtitle("Installed; checking ownership and permissions…")
                self.helper_status_icon.set_from_icon_name("emblem-system-symbolic")
        else:
            self._helper_trusted = False
            self.helper_status_row.set_subtitle("Not installed")
            self.helper_status_icon.set_from_icon_name("dialog-warning-symbolic")
        if hasattr(self, "sidebar_status"):
            if installed and self._helper_trusted:
                self.sidebar_status.set_text("●  System service ready")
                self.sidebar_status.add_css_class("success")
            elif installed:
                self.sidebar_status.set_text("●  Checking system service…")
                self.sidebar_status.remove_css_class("success")
            else:
                self.sidebar_status.set_text("●  System service unavailable")
                self.sidebar_status.remove_css_class("success")
        self._sync_task_sensitivity(installed)

    # ---------- Add share page ----------

    def _build_add_page(self) -> Gtk.Box:
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        header.set_margin_top(12)
        header.set_margin_start(18)
        header.set_margin_end(18)
        title = Gtk.Label(label="Add network storage", xalign=0)
        title.add_css_class("title-2")
        title.set_hexpand(True)
        header.append(title)

        self.protocol_stack = Adw.ViewStack()
        protocol_switcher = Adw.ViewSwitcher()
        protocol_switcher.set_stack(self.protocol_stack)
        protocol_switcher.set_policy(Adw.ViewSwitcherPolicy.WIDE)
        header.append(protocol_switcher)
        root.append(header)

        self.protocol_stack.add_titled_with_icon(self._build_nfs_form(), "nfs", "NFS", "network-server-symbolic")
        self.protocol_stack.add_titled_with_icon(self._build_cifs_form(), "cifs", "SMB", "folder-remote-symbolic")
        self.protocol_stack.add_titled_with_icon(self._build_iscsi_form(), "iscsi", "iSCSI", "drive-harddisk-symbolic")
        self.protocol_stack.set_vexpand(True)
        root.append(self.protocol_stack)
        return root

    def _build_nfs_form(self) -> Adw.PreferencesPage:
        page = Adw.PreferencesPage()
        group = Adw.PreferencesGroup(
            title="NFS share",
            description="Mount an export from a Linux, TrueNAS or other NFS server.",
        )
        self.nfs_server = self._entry("Server hostname or IP", "192.168.1.9")
        self.nfs_server.connect("notify::text", lambda *_: self._reset_nfs_discovery())
        group.add(self.nfs_server)
        discover = self._task_button("Discover exports", self._discover_nfs, icon="edit-find-symbolic", style="suggested-action")
        group.add(self._action_row(
            "Browse NFS exports",
            "Queries rpcbind/mountd on the selected server. NFSv4-only exports can still be entered manually.",
            discover,
            "network-server-symbolic",
        ))
        self.nfs_export_combo = Adw.ComboRow(title="Discovered export", subtitle="Run discovery or enter a path manually")
        self.nfs_export_combo.set_model(Gtk.StringList.new([]))
        self.nfs_export_combo.set_sensitive(False)
        self.nfs_export_combo.connect("notify::selected", self._nfs_export_selected)
        group.add(self.nfs_export_combo)
        self.nfs_export = self._entry("Export path", "/mnt/tank/documents")
        self.nfs_target = self._entry("Local mount folder", "/mnt/nfs-documents")
        self.nfs_version = Adw.ComboRow(title="NFS protocol version", subtitle="Automatic negotiation is recommended.")
        self.nfs_versions = ["Automatic", "4", "3"]
        self.nfs_version.set_model(Gtk.StringList.new(self.nfs_versions))
        self.nfs_version.set_selected(0)
        self.nfs_automount = self._switch("Automount after boot", "Use a systemd automount and mount on first access.", True)
        self.nfs_verify = self._switch("Verify before saving", "Test the export first and roll back if the final mount fails.", True)
        for row in (self.nfs_export, self.nfs_target, self.nfs_version, self.nfs_automount, self.nfs_verify):
            group.add(row)
        add = self._task_button("Add NFS share", self._add_nfs, icon="list-add-symbolic", style="suggested-action")
        group.add(self._action_row("Apply configuration", "Creates the folder, writes a managed fstab block and verifies the result.", add))
        page.add(group)
        return page

    def _password_row(self) -> tuple[Adw.ActionRow, Gtk.PasswordEntry]:
        row = Adw.ActionRow(title="Password")
        entry = Gtk.PasswordEntry(show_peek_icon=True, hexpand=True)
        entry.set_valign(Gtk.Align.CENTER)
        entry.set_width_chars(28)
        row.add_suffix(entry)
        row.set_activatable_widget(entry)
        return row, entry

    def _build_cifs_form(self) -> Adw.PreferencesPage:
        page = Adw.PreferencesPage()
        group = Adw.PreferencesGroup(
            title="SMB / CIFS share",
            description="Mount a Windows, Samba, TrueNAS or NAS share with credentials stored outside /etc/fstab.",
        )
        self.cifs_server = self._entry("Server hostname or IP", "192.168.1.9")
        self.cifs_server.connect("notify::text", lambda *_: self._reset_cifs_discovery())
        self.cifs_guest = self._switch("Guest access", "Connect without a username or stored credential file.", False)
        self.cifs_guest.connect("notify::active", lambda *_: (self._sync_cifs_auth_fields(), self._reset_cifs_discovery()))
        self.cifs_username = self._entry("Username")
        password_row, self.cifs_password = self._password_row()
        self.cifs_password_row = password_row
        self.cifs_domain = self._entry("Domain or workgroup (optional)")
        self.cifs_version = Adw.ComboRow(title="SMB protocol version", subtitle="3.0 is compatible with most current NAS systems.")
        self.cifs_versions = ["Default negotiation", "2.0", "2.1", "3.0", "3.02", "3.1.1"]
        self.cifs_version.set_model(Gtk.StringList.new(self.cifs_versions))
        self.cifs_version.set_selected(3)
        for row in (self.cifs_server, self.cifs_guest, self.cifs_username, password_row, self.cifs_domain, self.cifs_version):
            group.add(row)
        discover = self._task_button("Discover shares", self._discover_cifs, icon="edit-find-symbolic", style="suggested-action")
        group.add(self._action_row(
            "Browse SMB shares",
            "Uses the credentials above to list browseable disk shares without exposing the password in process arguments.",
            discover,
            "folder-remote-symbolic",
        ))
        self.cifs_share_combo = Adw.ComboRow(title="Discovered share", subtitle="Run discovery or enter a name manually")
        self.cifs_share_combo.set_model(Gtk.StringList.new([]))
        self.cifs_share_combo.set_sensitive(False)
        self.cifs_share_combo.connect("notify::selected", self._cifs_share_selected)
        group.add(self.cifs_share_combo)
        self.cifs_share = self._entry("Share name", "documents")
        self.cifs_target = self._entry("Local mount folder", "/mnt/smb-documents")
        self.cifs_automount = self._switch("Automount after boot", "Use a systemd automount and mount on first access.", True)
        self.cifs_verify = self._switch("Verify before saving", "Test the credentials and share before changing /etc/fstab.", True)
        for row in (self.cifs_share, self.cifs_target, self.cifs_automount, self.cifs_verify):
            group.add(row)
        add = self._task_button("Add SMB share", self._add_cifs, icon="list-add-symbolic", style="suggested-action")
        group.add(self._action_row("Apply configuration", "Credentials are written to /etc/mounty/credentials with mode 0600.", add))
        page.add(group)
        return page


    def _reset_nfs_discovery(self) -> None:
        self._nfs_exports = []
        if hasattr(self, "nfs_export_combo"):
            self.nfs_export_combo.set_model(Gtk.StringList.new([]))
            self.nfs_export_combo.set_subtitle("Run discovery or enter a path manually")
            self.nfs_export_combo.set_sensitive(False)

    def _discover_nfs(self, *_: object) -> None:
        server = self.nfs_server.get_text()
        if self._required([("server", server)]):
            self._reset_nfs_discovery()
            self.run_job("nfs-discover", {"server": server})

    def _nfs_export_selected(self, *_: object) -> None:
        index = self.nfs_export_combo.get_selected()
        if 0 <= index < len(self._nfs_exports):
            self.nfs_export.set_text(str(self._nfs_exports[index].get("path", "")))

    def _reset_cifs_discovery(self) -> None:
        self._cifs_shares = []
        if hasattr(self, "cifs_share_combo"):
            self.cifs_share_combo.set_model(Gtk.StringList.new([]))
            self.cifs_share_combo.set_subtitle("Run discovery or enter a name manually")
            self.cifs_share_combo.set_sensitive(False)

    def _discover_cifs(self, *_: object) -> None:
        selected = self.cifs_version.get_selected()
        shown_version = self.cifs_versions[selected] if selected < len(self.cifs_versions) else "3.0"
        payload = {
            "server": self.cifs_server.get_text(),
            "guest": self.cifs_guest.get_active(),
            "username": self.cifs_username.get_text(),
            "password": self.cifs_password.get_text(),
            "domain": self.cifs_domain.get_text(),
            "version": "default" if shown_version == "Default negotiation" else shown_version,
        }
        required = [("server", payload["server"])]
        if not payload["guest"]:
            required.append(("username", payload["username"]))
        if self._required(required):
            self._reset_cifs_discovery()
            self.run_job("cifs-discover", payload)

    def _cifs_share_selected(self, *_: object) -> None:
        index = self.cifs_share_combo.get_selected()
        if 0 <= index < len(self._cifs_shares):
            self.cifs_share.set_text(str(self._cifs_shares[index].get("name", "")))

    def _sync_cifs_auth_fields(self) -> None:
        enabled = not self.cifs_guest.get_active()
        self.cifs_username.set_sensitive(enabled)
        self.cifs_password_row.set_sensitive(enabled)
        self.cifs_domain.set_sensitive(enabled)
        if not enabled:
            self.cifs_password.set_text("")

    def _build_iscsi_form(self) -> Adw.PreferencesPage:
        page = Adw.PreferencesPage()
        connection = Adw.PreferencesGroup(
            title="1. Discover the target",
            description="Enter the portal, then explicitly select a discovered target. Mounty never guesses when multiple targets exist.",
        )
        self.iscsi_portal = self._entry("Portal", "192.168.1.9:3260")
        self.iscsi_portal.connect("notify::text", lambda *_: self._reset_iscsi_choices())
        connection.add(self.iscsi_portal)
        discover = self._task_button("Discover targets", self._discover_iscsi, icon="edit-find-symbolic", style="suggested-action")
        connection.add(self._action_row("Target discovery", "Uses SendTargets discovery with a bounded timeout.", discover))
        page.add(connection)

        selection = Adw.PreferencesGroup(
            title="2. Select an existing filesystem",
            description="Log in to the chosen target and list only filesystems that already have a UUID.",
        )
        self.iscsi_target_combo = Adw.ComboRow(title="Target IQN", subtitle="Discover targets first")
        self.iscsi_target_combo.set_model(Gtk.StringList.new([]))
        self.iscsi_target_combo.set_sensitive(False)
        selection.add(self.iscsi_target_combo)
        self.iscsi_probe_button = self._task_button("Find filesystems", self._probe_iscsi, icon="drive-harddisk-symbolic")
        self.iscsi_probe_button.set_sensitive(False)
        selection.add(self._action_row("Filesystem scan", "Logs in and searches the selected LUN for existing filesystems.", self.iscsi_probe_button))
        self.iscsi_device_combo = Adw.ComboRow(title="Filesystem", subtitle="Find filesystems first")
        self.iscsi_device_combo.set_model(Gtk.StringList.new([]))
        self.iscsi_device_combo.set_sensitive(False)
        selection.add(self.iscsi_device_combo)
        page.add(selection)

        mount_group = Adw.PreferencesGroup(title="3. Configure the mount")
        self.iscsi_mount_target = self._entry("Local mount folder", "/mnt/iscsi-backup")
        self.iscsi_automount = self._switch("Connect and mount after boot", "Enable automatic target login and a systemd automount.", True)
        self.iscsi_verify = self._switch("Verify before finishing", "Mount the selected filesystem and confirm it is active.", True)
        for row in (self.iscsi_mount_target, self.iscsi_automount, self.iscsi_verify):
            mount_group.add(row)
        self.iscsi_add_button = self._task_button("Add iSCSI filesystem", self._add_iscsi, icon="list-add-symbolic", style="suggested-action")
        self.iscsi_add_button.set_sensitive(False)
        mount_group.add(self._action_row("Apply configuration", "Uses the filesystem UUID in /etc/fstab and preserves all existing data.", self.iscsi_add_button))
        page.add(mount_group)
        return page

    def _required(self, pairs: list[tuple[str, str]]) -> bool:
        missing = [name for name, value in pairs if not value.strip()]
        if missing:
            self._alert("Missing information", "Complete the following fields: " + ", ".join(missing) + ".")
            return False
        return True

    def _add_nfs(self, *_: object) -> None:
        selected_version = self.nfs_version.get_selected()
        nfs_version = self.nfs_versions[selected_version] if selected_version < len(self.nfs_versions) else "Automatic"
        payload = {
            "server": self.nfs_server.get_text(),
            "export": self.nfs_export.get_text(),
            "target": self.nfs_target.get_text(),
            "version": "auto" if nfs_version == "Automatic" else nfs_version,
            "automount": self.nfs_automount.get_active(),
            "verify": self.nfs_verify.get_active(),
        }
        if self._required([
            ("server", payload["server"]), ("export path", payload["export"]), ("local mount folder", payload["target"]),
        ]):
            self._refresh_after_job = True
            self.run_job("add-nfs", payload)

    def _add_cifs(self, *_: object) -> None:
        selected = self.cifs_version.get_selected()
        shown_version = self.cifs_versions[selected] if selected < len(self.cifs_versions) else "3.0"
        version = "default" if shown_version == "Default negotiation" else shown_version
        payload = {
            "server": self.cifs_server.get_text(),
            "share": self.cifs_share.get_text(),
            "target": self.cifs_target.get_text(),
            "guest": self.cifs_guest.get_active(),
            "username": self.cifs_username.get_text(),
            "password": self.cifs_password.get_text(),
            "domain": self.cifs_domain.get_text(),
            "version": version,
            "automount": self.cifs_automount.get_active(),
            "verify": self.cifs_verify.get_active(),
        }
        required = [
            ("server", payload["server"]), ("share name", payload["share"]),
            ("local mount folder", payload["target"]),
        ]
        if not payload["guest"]:
            required.append(("username", payload["username"]))
        if self._required(required):
            self._refresh_after_job = True
            self.run_job("add-cifs", payload)

    def _reset_iscsi_choices(self) -> None:
        self._iscsi_targets = []
        self._iscsi_devices = []
        self.iscsi_target_combo.set_model(Gtk.StringList.new([]))
        self.iscsi_target_combo.set_subtitle("Discover targets first")
        self.iscsi_target_combo.set_sensitive(False)
        self.iscsi_device_combo.set_model(Gtk.StringList.new([]))
        self.iscsi_device_combo.set_subtitle("Find filesystems first")
        self.iscsi_device_combo.set_sensitive(False)
        self.iscsi_probe_button.set_sensitive(False)
        self.iscsi_add_button.set_sensitive(False)

    def _discover_iscsi(self, *_: object) -> None:
        portal = self.iscsi_portal.get_text()
        if self._required([("portal", portal)]):
            self._reset_iscsi_choices()
            self.run_job("iscsi-discover", {"portal": portal})

    def _selected_iscsi_target(self) -> dict[str, str] | None:
        index = self.iscsi_target_combo.get_selected()
        if index >= len(self._iscsi_targets):
            return None
        return self._iscsi_targets[index]

    def _probe_iscsi(self, *_: object) -> None:
        target = self._selected_iscsi_target()
        if target is None:
            self._alert("Select a target", "Discover and select an iSCSI target first.")
            return
        self._iscsi_devices = []
        self.iscsi_device_combo.set_model(Gtk.StringList.new([]))
        self.iscsi_device_combo.set_subtitle("Scanning the selected target…")
        self.iscsi_device_combo.set_sensitive(False)
        self.iscsi_add_button.set_sensitive(False)
        self.run_job("iscsi-devices", target)

    def _add_iscsi(self, *_: object) -> None:
        target = self._selected_iscsi_target()
        device_index = self.iscsi_device_combo.get_selected()
        device = self._iscsi_devices[device_index] if device_index < len(self._iscsi_devices) else None
        mount_target = self.iscsi_mount_target.get_text()
        if target is None or device is None:
            self._alert("Select a filesystem", "Discover a target and select an existing filesystem first.")
            return
        if not self._required([("local mount folder", mount_target)]):
            return
        payload = {
            "portal": target["portal"],
            "iqn": target["iqn"],
            "device": device["path"],
            "uuid": device["uuid"],
            "target": mount_target,
            "automount": self.iscsi_automount.get_active(),
            "verify": self.iscsi_verify.get_active(),
        }
        self._refresh_after_job = True
        self.run_job("add-iscsi", payload)

    # ---------- Shares page ----------

    def _build_shares_page(self) -> Adw.PreferencesPage:
        page = Adw.PreferencesPage()
        controls = Adw.PreferencesGroup(
            title="Mounty-managed shares",
            description="Only shares created by Mounty are modified or removed from this page.",
        )
        refresh = self._task_button("Refresh", lambda *_: self.run_job("inventory", {}), icon="view-refresh-symbolic", style="suggested-action")
        controls.add(self._action_row("Refresh host state", "Read managed configuration, mount state and iSCSI sessions.", refresh))
        page.add(controls)

        self.shares_group = Adw.PreferencesGroup(title="Configured storage")
        # Keep one stable child in the preferences group. Replacing children
        # directly on Adw.PreferencesGroup can race with libadwaita's internal
        # row container and produce "tried to remove non-child" criticals.
        self.shares_content = Adw.Bin()
        self.shares_placeholder = Adw.StatusPage(
            icon_name="drive-harddisk-symbolic",
            title="No share inventory loaded",
            description="Select Refresh to read the host configuration.",
        )
        self.shares_content.set_child(self.shares_placeholder)
        self.shares_group.add(self.shares_content)
        page.add(self.shares_group)
        return page

    def _open_and_refresh_shares(self) -> None:
        self._show_page("shares")
        self.run_job("inventory", {})

    @staticmethod
    def _share_icon(share_type: str) -> str:
        return {
            "nfs": "network-server-symbolic",
            "cifs": "folder-remote-symbolic",
            "iscsi": "drive-harddisk-symbolic",
        }.get(share_type, "drive-harddisk-symbolic")

    def _render_inventory(self, data: dict[str, Any]) -> None:
        self._dynamic_task_buttons.clear()
        self._shares = list(data.get("shares") or [])
        self.shares_list = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE)
        self.shares_list.add_css_class("boxed-list")
        if not self._shares:
            self.shares_placeholder = Adw.StatusPage(
                icon_name="folder-remote-symbolic",
                title="No Mounty-managed shares",
                description="Add an NFS, SMB or iSCSI share to get started.",
            )
            self.shares_content.set_child(self.shares_placeholder)
            return

        for share in self._shares:
            mounted = bool(share.get("mounted"))
            share_type = str(share.get("type", "share")).upper()
            target = str(share.get("target", "Unknown target"))
            source = str(share.get("source", "Unknown source"))
            row = Adw.ActionRow(title=target, subtitle=f"{share_type}  •  {source}")
            row.add_prefix(Gtk.Image.new_from_icon_name(self._share_icon(str(share.get("type", "")))))

            state = Gtk.Label(label="Mounted" if mounted else "Offline")
            state.add_css_class("mounty-status-mounted" if mounted else "mounty-status-offline")
            state.set_valign(Gtk.Align.CENTER)
            row.add_suffix(state)

            action = self._task_button(
                "Unmount" if mounted else "Mount",
                lambda _button, item=share: self._toggle_share(item),
                icon="media-eject-symbolic" if mounted else "media-playback-start-symbolic",
                dynamic=True,
            )
            row.add_suffix(action)

            remove = self._task_button(
                "Remove",
                lambda _button, item=share: self._confirm_remove(item),
                icon="user-trash-symbolic",
                style="destructive-action",
                dynamic=True,
            )
            row.add_suffix(remove)
            self.shares_list.append(row)
        self.shares_content.set_child(self.shares_list)

    def _toggle_share(self, share: dict[str, Any]) -> None:
        action = "unmount" if share.get("mounted") else "mount"
        self._refresh_after_job = True
        self.run_job(action, {"id": share["id"]})

    def _confirm_remove(self, share: dict[str, Any]) -> None:
        target = str(share.get("target", "this share"))
        self._confirm(
            "Remove this share?",
            f"Mounty will unmount {target}, back up /etc/fstab, remove its managed block and delete any unused Mounty credential file. The local folder and remote data are kept.",
            "Remove",
            lambda: self._remove_share(share),
            destructive=True,
        )

    def _remove_share(self, share: dict[str, Any]) -> None:
        self._refresh_after_job = True
        self.run_job("remove", {"id": share["id"], "remove_folder": False})

    # ---------- Diagnostics ----------

    def _build_diagnostics_page(self) -> Adw.PreferencesPage:
        page = Adw.PreferencesPage()
        actions = Adw.PreferencesGroup(
            title="Diagnostics and repair",
            description="All checks have timeouts. A failed share is reported and the job continues with the remaining shares.",
        )
        diagnose = self._task_button("Diagnose", lambda *_: self._open_diagnostics(False), icon="system-run-symbolic")
        actions.add(self._action_row("Read-only diagnostics", "Checks configuration, folders, credentials, services, servers and mount state.", diagnose, "edit-find-symbolic"))
        repair = self._task_button(
            "Diagnose and repair",
            lambda *_: self._confirm(
                "Run automatic repair?",
                "Mounty may restore missing Mounty fstab blocks, recreate mount folders, correct credential permissions, restore iSCSI login and mount offline shares. It does not format disks or alter remote data.",
                "Repair",
                lambda: self._open_diagnostics(True),
            ),
            icon="emblem-system-symbolic",
            style="suggested-action",
        )
        actions.add(self._action_row("Automatic repair", "Attempts safe corrections, then reports anything still unresolved.", repair, "applications-engineering-symbolic"))
        page.add(actions)

        self.diagnostic_group = Adw.PreferencesGroup(title="Latest result")
        self.diagnostic_content = Adw.Bin()
        self.diagnostic_placeholder = Adw.StatusPage(
            icon_name="system-run-symbolic",
            title="No diagnostic result yet",
            description="Run a diagnostic to see per-share checks here.",
        )
        self.diagnostic_content.set_child(self.diagnostic_placeholder)
        self.diagnostic_group.add(self.diagnostic_content)
        page.add(self.diagnostic_group)
        return page

    def _open_diagnostics(self, repair: bool) -> None:
        self._show_page("diagnostics")
        self.run_job("diagnose", {"repair": repair})

    def _render_diagnostics(self, data: dict[str, Any]) -> None:
        reports = list(data.get("reports") or [])
        self.diagnostic_list = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE)
        self.diagnostic_list.add_css_class("boxed-list")
        if not reports:
            self.diagnostic_placeholder = Adw.StatusPage(
                icon_name="emblem-ok-symbolic",
                title="Nothing to check",
                description="No Mounty-managed shares are configured.",
            )
            self.diagnostic_content.set_child(self.diagnostic_placeholder)
            return
        for report in reports:
            checks = list(report.get("checks") or [])
            failed = [check for check in checks if not check.get("ok")]
            repaired = [check for check in checks if check.get("repaired")]
            if failed:
                subtitle = f"{len(failed)} issue(s) remain"
            elif repaired:
                subtitle = f"Healthy after {len(repaired)} repair(s)"
            else:
                subtitle = "Healthy"
            expander = Adw.ExpanderRow(title=str(report.get("target", "Share")), subtitle=subtitle)
            expander.add_prefix(Gtk.Image.new_from_icon_name("emblem-ok-symbolic" if not failed else "dialog-warning-symbolic"))
            for check in checks:
                detail = str(check.get("detail", ""))
                if check.get("repaired"):
                    detail += "  •  repaired"
                child = Adw.ActionRow(title=str(check.get("name", "Check")).title(), subtitle=detail)
                child.add_prefix(Gtk.Image.new_from_icon_name("emblem-ok-symbolic" if check.get("ok") else "dialog-error-symbolic"))
                expander.add_row(child)
            self.diagnostic_list.append(expander)
        self.diagnostic_content.set_child(self.diagnostic_list)

    # ---------- Activity ----------

    def _build_activity_page(self) -> Gtk.Box:
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        root.set_margin_top(18)
        root.set_margin_bottom(18)
        root.set_margin_start(18)
        root.set_margin_end(18)

        top = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.activity_status = Gtk.Label(label="Ready", xalign=0)
        self.activity_status.add_css_class("title-3")
        self.activity_status.set_hexpand(True)
        top.append(self.activity_status)
        copy_button = self._button("Copy", self._copy_log, icon="edit-copy-symbolic")
        clear_button = self._button("Clear", self._clear_log, icon="edit-clear-all-symbolic")
        self.cancel_button = self._button("Cancel", self._cancel_job, icon="process-stop-symbolic", style="destructive-action")
        self.cancel_button.set_sensitive(False)
        top.append(copy_button)
        top.append(clear_button)
        top.append(self.cancel_button)
        root.append(top)

        self.progress_bar = Gtk.ProgressBar(show_text=False)
        self.progress_bar.set_fraction(0.0)
        root.append(self.progress_bar)

        frame = Gtk.Frame()
        frame.add_css_class("mounty-log-frame")
        scroller = Gtk.ScrolledWindow()
        scroller.set_vexpand(True)
        self.log_view = Gtk.TextView(editable=False, cursor_visible=False, monospace=True, wrap_mode=Gtk.WrapMode.WORD_CHAR)
        self.log_view.set_left_margin(12)
        self.log_view.set_right_margin(12)
        self.log_view.set_top_margin(12)
        self.log_view.set_bottom_margin(12)
        self.log_buffer = self.log_view.get_buffer()
        self.log_buffer.create_tag("error", weight=700)
        self.log_buffer.create_tag("warning", weight=600)
        self.log_buffer.create_tag("command", style=Pango.Style.ITALIC)
        self.log_buffer.create_tag("success", weight=600)
        scroller.set_child(self.log_view)
        frame.set_child(scroller)
        root.append(frame)
        return root

    def _append_log(self, message: str, level: str = "info") -> None:
        now = dt.datetime.now().strftime("%H:%M:%S")
        prefixes = {
            "error": "ERROR",
            "warning": "WARN ",
            "success": " OK  ",
            "command": " CMD ",
            "output": "     ",
            "info": "INFO ",
        }
        line = f"{now}  {prefixes.get(level, 'INFO ')}  {message}\n"
        end = self.log_buffer.get_end_iter()
        tag_name = level if level in {"error", "warning", "command", "success"} else None
        if tag_name:
            self.log_buffer.insert_with_tags_by_name(end, line, tag_name)
        else:
            self.log_buffer.insert(end, line)
        mark = self.log_buffer.create_mark(None, self.log_buffer.get_end_iter(), False)
        self.log_view.scroll_mark_onscreen(mark)

    def _copy_log(self, *_: object) -> None:
        start, end = self.log_buffer.get_bounds()
        text = self.log_buffer.get_text(start, end, True)
        self.get_clipboard().set(text)
        self._toast("Activity copied to the clipboard")

    def _clear_log(self, *_: object) -> None:
        self.log_buffer.set_text("")

    def _cancel_job(self, *_: object) -> None:
        if self.runner.busy:
            self._append_log("Cancellation requested by the user.", "warning")
            self.activity_status.set_text("Cancelling…")
            self.runner.cancel()

    # ---------- Backend job lifecycle ----------

    def run_job(self, action: str, payload: dict[str, Any]) -> None:
        self._update_helper_state()
        if not self._helper_available:
            self._refresh_after_job = False
            self._show_helper_help()
            return
        if action != "status" and not self._helper_trusted:
            self._refresh_after_job = False
            self._alert("Unsafe or unverified system service", "Mounty will not run privileged operations until the root-owned service passes its ownership and permission check. Select Check on the Overview page.")
            return
        if self.runner.busy:
            self._refresh_after_job = False
            self._toast("Another Mounty operation is already running")
            return
        self._current_action = action
        self._last_summary = None
        self.activity_status.set_text(self._action_title(action))
        self.progress_bar.set_fraction(0.02)
        self.header_spinner.start()
        self.cancel_button.set_sensitive(True)
        for button in self._all_task_buttons():
            button.set_sensitive(False)
        self._append_log(f"── {self._action_title(action)} ──", "command")
        launched = self.runner.run(action, payload, self._handle_event, self._job_finished)
        if not launched:
            self._refresh_after_job = False
            self._job_finished(1)

    @staticmethod
    def _action_title(action: str) -> str:
        return {
            "status": "Checking host status",
            "install-dependencies": "Installing host dependencies",
            "nfs-discover": "Discovering NFS exports",
            "add-nfs": "Adding NFS share",
            "cifs-discover": "Discovering SMB shares",
            "add-cifs": "Adding SMB share",
            "iscsi-discover": "Discovering iSCSI targets",
            "iscsi-devices": "Scanning iSCSI filesystems",
            "add-iscsi": "Adding iSCSI filesystem",
            "inventory": "Refreshing managed shares",
            "mount": "Mounting share",
            "unmount": "Unmounting share",
            "remove": "Removing share",
            "diagnose": "Diagnosing managed shares",
        }.get(action, action.replace("-", " ").title())

    def _handle_event(self, event: dict[str, Any]) -> bool:
        event_type = event.get("type")
        if event_type == "log":
            self._append_log(str(event.get("message", "")), str(event.get("level", "info")))
        elif event_type == "progress":
            fraction = float(event.get("fraction", 0.0))
            self.progress_bar.set_fraction(max(0.0, min(1.0, fraction)))
            message = str(event.get("message", "Working…"))
            self.activity_status.set_text(message)
        elif event_type == "summary":
            self._last_summary = event
            level = "success" if event.get("success") else "warning"
            self._append_log(str(event.get("message", "Operation completed.")), level)
        elif event_type == "result":
            self._handle_result(str(event.get("kind", "")), event.get("data"))
        return False

    def _handle_result(self, kind: str, data: Any) -> None:
        if kind == "dependency_status" and isinstance(data, dict):
            self._render_dependency_status(data)
        elif kind == "inventory" and isinstance(data, dict):
            self._render_inventory(data)
        elif kind == "nfs_exports" and isinstance(data, list):
            self._nfs_exports = data
            labels = [f"{item.get('path', '?')}  •  {item.get('clients', 'Everyone')}" for item in data]
            self.nfs_export_combo.set_model(Gtk.StringList.new(labels))
            if data:
                self.nfs_export_combo.set_selected(0)
                self.nfs_export_combo.set_sensitive(True)
                self.nfs_export_combo.set_subtitle(f"{len(data)} export(s) discovered")
                self._nfs_export_selected()
            else:
                self.nfs_export_combo.set_subtitle("No advertised exports; enter the path manually")
        elif kind == "cifs_shares" and isinstance(data, list):
            self._cifs_shares = data
            labels = []
            for item in data:
                hidden = "  •  hidden" if item.get("hidden") else ""
                comment = f"  •  {item.get('comment')}" if item.get("comment") else ""
                labels.append(f"{item.get('name', '?')}{comment}{hidden}")
            self.cifs_share_combo.set_model(Gtk.StringList.new(labels))
            if data:
                self.cifs_share_combo.set_selected(0)
                self.cifs_share_combo.set_sensitive(True)
                self.cifs_share_combo.set_subtitle(f"{len(data)} disk share(s) discovered")
                self._cifs_share_selected()
            else:
                self.cifs_share_combo.set_subtitle("No browseable disk shares; enter the name manually")
        elif kind == "iscsi_targets" and isinstance(data, list):
            self._iscsi_targets = data
            labels = [item.get("iqn", "Unknown target") for item in data]
            self.iscsi_target_combo.set_model(Gtk.StringList.new(labels))
            self.iscsi_target_combo.set_selected(0)
            self.iscsi_target_combo.set_subtitle(f"{len(data)} target(s) discovered")
            self.iscsi_target_combo.set_sensitive(True)
            self.iscsi_probe_button.set_sensitive(not self.runner.busy)
            self._iscsi_devices = []
            self.iscsi_device_combo.set_model(Gtk.StringList.new([]))
            self.iscsi_device_combo.set_sensitive(False)
            self.iscsi_add_button.set_sensitive(False)
        elif kind == "iscsi_devices" and isinstance(data, list):
            self._iscsi_devices = data
            labels = []
            for item in data:
                label = item.get("label") or "Unlabelled"
                labels.append(f"{label}  •  {item.get('size', '?')}  •  {item.get('fstype', '?')}  •  {item.get('path', '?')}")
            self.iscsi_device_combo.set_model(Gtk.StringList.new(labels))
            self.iscsi_device_combo.set_selected(0)
            self.iscsi_device_combo.set_subtitle(f"{len(data)} existing filesystem(s) found")
            self.iscsi_device_combo.set_sensitive(True)
            self.iscsi_add_button.set_sensitive(not self.runner.busy)
        elif kind == "diagnostics" and isinstance(data, dict):
            self._render_diagnostics(data)
        elif kind in {"share_added", "share_updated", "share_removed"}:
            self._refresh_after_job = True

    def _render_dependency_status(self, data: dict[str, Any]) -> None:
        if data.get("ok"):
            subtitle = f"Ready on {data.get('distribution_name', 'this host')}"
            icon = "emblem-ok-symbolic"
        else:
            missing = ", ".join(data.get("missing") or [])
            subtitle = f"Missing: {missing}" if missing else "Dependencies need attention"
            icon = "dialog-warning-symbolic"
        self.dependency_status_row.set_subtitle(subtitle)
        self.dependency_status_icon.set_from_icon_name(icon)
        helper_version = data.get("helper_version")
        if helper_version:
            self._helper_trusted = bool(data.get("helper_secure"))
            if self._helper_trusted:
                self.helper_status_row.set_subtitle(f"Installed securely • service version {helper_version}")
                self.helper_status_icon.set_from_icon_name("emblem-ok-symbolic")
            else:
                self.helper_status_row.set_subtitle(f"Installed but permissions are unsafe • service version {helper_version}")
                self.helper_status_icon.set_from_icon_name("dialog-warning-symbolic")
            if hasattr(self, "sidebar_status"):
                self.sidebar_status.set_text("●  System service ready" if self._helper_trusted else "●  System service unsafe")
                if self._helper_trusted:
                    self.sidebar_status.add_css_class("success")
                else:
                    self.sidebar_status.remove_css_class("success")
            self._sync_task_sensitivity()

    def _job_finished(self, return_code: int) -> bool:
        action = self._current_action
        self.header_spinner.stop()
        self.cancel_button.set_sensitive(False)
        self.progress_bar.set_fraction(1.0 if return_code == 0 else 0.0)
        self._update_helper_state()
        self.cifs_password.set_text("")

        summary_event = self._last_summary or {}
        summary_success = bool(summary_event.get("success"))
        message = str(summary_event.get("message") or "Operation completed.")
        if return_code == 0 and summary_success:
            self.activity_status.set_text("Completed")
            self._toast(message)
        elif return_code == 0 and summary_event:
            # Diagnostics may complete correctly while still finding unresolved shares.
            self.activity_status.set_text("Completed with issues")
            self._toast(message, 6)
        else:
            self.activity_status.set_text("Failed")
            self._toast(message if summary_event else f"{self._action_title(action)} failed", 6)
            self._show_page("activity")
            self._append_log(f"Process exited with status {return_code}. Control returned to the GUI.", "error")

        should_refresh = self._refresh_after_job and action != "inventory" and return_code == 0
        self._refresh_after_job = False
        if should_refresh:
            GLib.timeout_add(250, self._refresh_inventory_after_job)
        return False

    def _refresh_inventory_after_job(self) -> bool:
        if not self.runner.busy:
            self.run_job("inventory", {})
        return False

    # ---------- Close behaviour ----------

    def request_quit(self) -> None:
        if self.runner.busy:
            self._confirm(
                "Stop the current operation and exit?",
                "Mounty will cancel the active storage job. The system service cancels the worker when the client disconnects, so the operation will not be orphaned.",
                "Stop and exit",
                self._force_quit,
                destructive=True,
            )
        else:
            self._force_quit()

    def _force_quit(self) -> None:
        self._force_closing = True
        self.runner.cancel()
        self.set_visible(False)
        self.get_application().quit()

    def _on_close_request(self, *_: object) -> bool:
        if self._force_closing:
            return False
        self.request_quit()
        return True
