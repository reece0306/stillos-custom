from __future__ import annotations

import json
from typing import Any, Callable

import gi

gi.require_version("Gio", "2.0")
from gi.repository import Gio, GLib

BUS_NAME = "io.pmhs.Mounty.Service"
OBJECT_PATH = "/io/pmhs/Mounty/Service"
INTERFACE = "io.pmhs.Mounty.Service1"

EventCallback = Callable[[dict[str, Any]], bool | None]
DoneCallback = Callable[[int], bool | None]


class BackendRunner:
    """Asynchronous client for Mounty's privileged system D-Bus service."""

    def __init__(self) -> None:
        self._proxy: Gio.DBusProxy | None = None
        self._job_id: str | None = None
        self._starting = False
        self._on_event: EventCallback | None = None
        self._on_done: DoneCallback | None = None
        self._pending_events: dict[str, list[dict[str, Any]]] = {}
        self._pending_finish: dict[str, int] = {}
        self._connect_error = ""
        self._connect()

    @property
    def busy(self) -> bool:
        return self._starting or self._job_id is not None

    @property
    def service_error(self) -> str:
        return self._connect_error

    def _connect(self) -> bool:
        try:
            self._proxy = Gio.DBusProxy.new_for_bus_sync(
                Gio.BusType.SYSTEM,
                Gio.DBusProxyFlags.DO_NOT_AUTO_START_AT_CONSTRUCTION,
                None,
                BUS_NAME,
                OBJECT_PATH,
                INTERFACE,
                None,
            )
            self._proxy.connect("g-signal", self._on_signal)
            self._connect_error = ""
            return True
        except GLib.Error as exc:
            self._proxy = None
            self._connect_error = str(exc)
            return False

    def helper_installed(self) -> bool:
        if self._proxy is None and not self._connect():
            return False
        assert self._proxy is not None
        try:
            reply = self._proxy.call_sync(
                "GetVersion",
                None,
                Gio.DBusCallFlags.NONE,
                2500,
                None,
            )
            return bool(reply and reply.unpack()[0])
        except GLib.Error as exc:
            self._connect_error = str(exc)
            return False

    def run(
        self,
        action: str,
        payload: dict[str, Any],
        on_event: EventCallback,
        on_done: DoneCallback,
    ) -> bool:
        if self.busy:
            return False
        if self._proxy is None and not self._connect():
            GLib.idle_add(on_event, {
                "type": "log",
                "level": "error",
                "message": f"Mounty system service is unavailable: {self._connect_error}",
            })
            GLib.idle_add(on_done, 1)
            return True

        assert self._proxy is not None
        self._starting = True
        self._on_event = on_event
        self._on_done = on_done
        request = GLib.Variant("(ss)", (action, json.dumps(payload, ensure_ascii=False)))
        self._proxy.call(
            "StartJob",
            request,
            Gio.DBusCallFlags.NONE,
            -1,
            None,
            self._start_finished,
        )
        return True

    def _start_finished(self, proxy: Gio.DBusProxy, result: Gio.AsyncResult) -> None:
        self._starting = False
        try:
            reply = proxy.call_finish(result)
            job_id = str(reply.unpack()[0])
            self._job_id = job_id
            for event in self._pending_events.pop(job_id, []):
                if self._on_event:
                    self._on_event(event)
            if job_id in self._pending_finish:
                exit_code = self._pending_finish.pop(job_id)
                self._complete(exit_code)
        except GLib.Error as exc:
            message = str(exc)
            if self._on_event:
                self._on_event({"type": "log", "level": "error", "message": message})
                self._on_event({"type": "summary", "success": False, "message": message})
            self._complete(1)

    def _on_signal(
        self,
        _proxy: Gio.DBusProxy,
        _sender_name: str | None,
        signal_name: str,
        parameters: GLib.Variant,
    ) -> None:
        if signal_name == "JobEvent":
            job_id, event_json = parameters.unpack()
            try:
                event = json.loads(event_json)
                if not isinstance(event, dict):
                    raise ValueError
            except (json.JSONDecodeError, ValueError):
                event = {"type": "log", "level": "output", "message": event_json}
            if self._job_id == job_id and self._on_event:
                self._on_event(event)
            else:
                self._pending_events.setdefault(job_id, []).append(event)
        elif signal_name == "JobFinished":
            job_id, exit_code = parameters.unpack()
            if self._job_id == job_id:
                self._complete(int(exit_code))
            else:
                self._pending_finish[job_id] = int(exit_code)

    def _complete(self, exit_code: int) -> None:
        callback = self._on_done
        job_id = self._job_id
        self._job_id = None
        self._starting = False
        self._on_event = None
        self._on_done = None
        if job_id:
            self._pending_events.pop(job_id, None)
            self._pending_finish.pop(job_id, None)
        if callback:
            callback(exit_code)

    def cancel(self) -> None:
        if self._proxy is None or self._job_id is None:
            return
        self._proxy.call(
            "CancelJob",
            GLib.Variant("(s)", (self._job_id,)),
            Gio.DBusCallFlags.NONE,
            5000,
            None,
            None,
        )
