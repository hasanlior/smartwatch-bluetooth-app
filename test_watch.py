"""Tests that run without a watch, using a fake one. Run with: python -m unittest -v"""
import asyncio
import unittest

from watch import BATTERY, INFO, Watch, WatchError, decode_battery, decode_text


class FakeClient:
    data = {INFO["Manufacturer"]: b"LS767(4th)", INFO["Model"]: b"", BATTERY: b"\x00"}

    def __init__(self, device, disconnected_callback, timeout):
        self.on_lost, self.is_connected = disconnected_callback, False

    async def connect(self):
        self.is_connected = True

    async def disconnect(self):
        self.is_connected = False
        self.on_lost(self)

    async def start_notify(self, uuid, callback):
        self.callback = callback

    async def read_gatt_char(self, uuid):
        return self.data[uuid]  # a missing field raises KeyError


async def found(address, timeout):
    return "device"


async def not_found(address, timeout):
    return None


class DecodingTests(unittest.TestCase):
    def test_text(self):
        self.assertEqual(decode_text(b"V26644\x00"), "V26644")
        self.assertEqual(decode_text(b""), "-")

    def test_battery(self):
        self.assertEqual(decode_battery(b"\x57"), 87)
        for invalid in (b"", b"\x00", b"\xff"):
            self.assertIsNone(decode_battery(invalid))


class ConnectionTests(unittest.IsolatedAsyncioTestCase):
    def make_watch(self, find=found):
        self.statuses, self.batteries = [], []
        return Watch(self.statuses.append, self.batteries.append,
                     client_class=FakeClient, find=find, attempts=2, delay=0)

    async def test_connect_and_read(self):
        w = self.make_watch()
        await w.connect("x")
        info = await w.read()
        self.assertEqual(info["Manufacturer"], "LS767(4th)")
        self.assertEqual(info["Model"], "-")
        self.assertEqual(info["Hardware"], "-")
        self.assertEqual(info["Battery"], "Not reported by watch")

    async def test_battery_notification(self):
        w = self.make_watch()
        await w.connect("x")
        w.client.callback(None, bytearray([55]))
        self.assertEqual(self.batteries, [55])

    async def test_error_if_watch_missing(self):
        w = self.make_watch(find=not_found)
        with self.assertRaises(WatchError):
            await w.connect("x")
        self.assertEqual(self.statuses[-1], "Not connected")

    async def test_reconnects_after_drop(self):
        w = self.make_watch()
        await w.connect("x")
        old = w.client
        await old.disconnect()  # as if the watch went out of range
        await asyncio.wait_for(w._task, 1)
        self.assertIsNot(w.client, old)
        self.assertTrue(w.connected)

    async def test_gives_up_after_all_attempts(self):
        w = self.make_watch()
        await w.connect("x")
        w._find = not_found
        await w.client.disconnect()
        await asyncio.wait_for(w._task, 1)
        self.assertEqual(self.statuses[-1], "Not connected")

    async def test_no_reconnect_after_user_disconnects(self):
        w = self.make_watch()
        await w.connect("x")
        await w.disconnect()
        self.assertIsNone(w._task)
        self.assertFalse(w.connected)


if __name__ == "__main__":
    unittest.main()
