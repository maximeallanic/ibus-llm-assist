"""Whether the machine runs on its battery, from UPower, for the completion policy.

UPower's OnBattery (not State, which flips with charging). No UPower, or no OnBattery, counts as mains: the policy
only ever takes a feature away when the battery is known to be in use. UPower is never D-Bus-activated from here.
"""
from collections.abc import Callable

import gi

gi.require_version('Gio', '2.0')
from gi.repository import Gio, GLib  # noqa: E402

_NAME, _PATH, _INTERFACE = 'org.freedesktop.UPower', '/org/freedesktop/UPower', 'org.freedesktop.UPower'


class BatteryWatch:
    """One per process: every engine reads it and subscribes to its changes."""

    def __init__(self, bus: Gio.BusType = Gio.BusType.SYSTEM) -> None:
        self.on_battery = False
        self._listeners: list[Callable[[bool], None]] = []
        self._proxy: Gio.DBusProxy | None = None
        self._bus = bus
        self._watch = Gio.bus_watch_name(bus, _NAME, Gio.BusNameWatcherFlags.NONE, self._appeared, self._vanished)

    def subscribe(self, listener: Callable[[bool], None]) -> None:
        self._listeners.append(listener)

    def unsubscribe(self, listener: Callable[[bool], None]) -> None:
        if listener in self._listeners:
            self._listeners.remove(listener)

    def close(self) -> None:
        Gio.bus_unwatch_name(self._watch)
        self._proxy = None
        self._listeners.clear()

    def _appeared(self, _connection, name: str, _owner: str) -> None:
        # Asynchronous: the main loop of the engine never waits for UPower.
        Gio.DBusProxy.new_for_bus(self._bus, Gio.DBusProxyFlags.DO_NOT_AUTO_START, None, name, _PATH, _INTERFACE, None,
                                  self._proxy_ready)

    def _proxy_ready(self, _source, result: Gio.AsyncResult) -> None:
        try:
            proxy = Gio.DBusProxy.new_for_bus_finish(result)
        except GLib.Error:
            return   # UPower went away again: _vanished has already said mains
        self._proxy = proxy
        proxy.connect('g-properties-changed', lambda p, *_: self._read(p))
        self._read(proxy)

    def _vanished(self, _connection, _name: str) -> None:
        self._proxy = None
        self._set(False)

    def _read(self, proxy: Gio.DBusProxy) -> None:
        value = proxy.get_cached_property('OnBattery')
        self._set(value is not None and value.get_boolean())

    def _set(self, on_battery: bool) -> None:
        if on_battery != self.on_battery:
            self.on_battery = on_battery
            for listener in list(self._listeners):
                listener(on_battery)
