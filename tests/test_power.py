"""BatteryWatch reads UPower's OnBattery on a private bus where a stand-in plays UPower."""
import shutil
import unittest

import gi

gi.require_version('Gio', '2.0')
from gi.repository import Gio, GLib

from tests import _path  # noqa: F401
from llm_assist.power import BatteryWatch

XML = ('<node><interface name="org.freedesktop.UPower"><property name="OnBattery" type="b" access="read"/>'
       '</interface></node>')

import os  # noqa: E402
import tempfile  # noqa: E402


def _private_environ():
    """A private HOME and XDG_* for the in-process bus: a dconf service started on it must never reach the real
    database of the user running the tests."""
    root = tempfile.mkdtemp(prefix='ibus-llm-assist-test-')
    saved = {k: os.environ.get(k) for k in ('HOME', 'XDG_CONFIG_HOME', 'XDG_DATA_HOME', 'XDG_CACHE_HOME')}
    os.environ.update(HOME=root, XDG_CONFIG_HOME=root + '/config', XDG_DATA_HOME=root + '/data',
                      XDG_CACHE_HOME=root + '/cache')
    return root, saved


def _restore_environ(state):
    root, saved = state
    for key, value in saved.items():
        if value is None:
            os.environ.pop(key, None)
        else:
            os.environ[key] = value
    shutil.rmtree(root, ignore_errors=True)


def pump(until, seconds=5):
    loop = GLib.MainContext.default()
    end = GLib.get_monotonic_time() + seconds * 1_000_000
    while not until() and GLib.get_monotonic_time() < end:
        loop.iteration(False)
    return until()


class BatteryWatchTest(unittest.TestCase):
    def setUp(self):
        self._private_environ = _private_environ()
        self.bus = Gio.TestDBus.new(Gio.TestDBusFlags.NONE)
        self.bus.up()
        self.address = self.bus.get_bus_address()
        self.watch = None

    def tearDown(self):
        if self.watch:
            self.watch.close()
        if getattr(self, 'upower', None):
            self.upower.close_sync()
        # The process-wide session bus connection points at the private bus: close it before the bus goes down.
        Gio.bus_get_sync(Gio.BusType.SESSION, None).close_sync()
        self.bus.down()
        _restore_environ(self._private_environ)

    def connection(self):
        return Gio.DBusConnection.new_for_address_sync(
            self.address, Gio.DBusConnectionFlags.AUTHENTICATION_CLIENT | Gio.DBusConnectionFlags.MESSAGE_BUS_CONNECTION)

    def start_upower(self, on_battery):
        self.state = on_battery
        self.upower = self.connection()
        node = Gio.DBusNodeInfo.new_for_xml(XML)
        self.upower.register_object(
            '/org/freedesktop/UPower', node.interfaces[0], None,
            lambda *a: GLib.Variant('b', self.state), None)
        Gio.bus_own_name_on_connection(self.upower, 'org.freedesktop.UPower', Gio.BusNameOwnerFlags.NONE, None, None)

    def set_state(self, value):
        self.state = value
        self.upower.emit_signal(None, '/org/freedesktop/UPower', 'org.freedesktop.DBus.Properties',
                                'PropertiesChanged',
                                GLib.Variant('(sa{sv}as)', ('org.freedesktop.UPower', {'OnBattery': GLib.Variant('b', value)}, [])))

    def open_watch(self):
        # BatteryWatch asks for a bus type; the private bus is the session one for this process.
        GLib.setenv('DBUS_SESSION_BUS_ADDRESS', self.address, True)
        self.watch = BatteryWatch(Gio.BusType.SESSION)
        self.seen = []
        self.watch.subscribe(self.seen.append)

    def test_no_upower_counts_as_mains(self):
        self.open_watch()
        pump(lambda: False, 0.3)
        self.assertFalse(self.watch.on_battery)

    def test_follows_on_battery(self):
        self.start_upower(False)
        self.open_watch()
        pump(lambda: False, 0.3)
        self.assertFalse(self.watch.on_battery)
        self.set_state(True)
        self.assertTrue(pump(lambda: self.watch.on_battery))
        self.set_state(False)
        self.assertTrue(pump(lambda: not self.watch.on_battery))
        self.assertEqual(self.seen, [True, False])

    def test_starts_on_battery(self):
        self.start_upower(True)
        self.open_watch()
        self.assertTrue(pump(lambda: self.watch.on_battery))


if __name__ == '__main__':
    unittest.main()
