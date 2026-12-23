"""Bluetooth LE connection to a smartwatch: scan, connect, read, reconnect."""
import asyncio

from bleak import BleakClient, BleakScanner

BATTERY = "00002a19-0000-1000-8000-00805f9b34fb"

# Fields of the standard Bluetooth "Device Information" service
INFO = {
    "Manufacturer": "00002a29-0000-1000-8000-00805f9b34fb",
    "Model": "00002a24-0000-1000-8000-00805f9b34fb",
    "Serial number": "00002a25-0000-1000-8000-00805f9b34fb",
    "Firmware": "00002a26-0000-1000-8000-00805f9b34fb",
    "Hardware": "00002a27-0000-1000-8000-00805f9b34fb",
}


class WatchError(Exception):
    pass


def decode_text(data):
    """Turn bytes from the watch into text; returns '-' if empty."""
    return bytes(data).decode("utf-8", "replace").strip("\x00 ") or "-"


def decode_battery(data):
    """Return the battery percentage, or None if it is empty, 0 or above 100.

    A running watch cannot be at 0%; some cheap watches never fill this field.
    """
    if not data or not 1 <= data[0] <= 100:
        return None
    return data[0]


async def scan(seconds=8):
    """Return nearby named devices as (name, address, signal), strongest first."""
    found = await BleakScanner.discover(timeout=seconds, return_adv=True)
    devices = [(a.local_name or d.name, d.address, a.rssi) for d, a in found.values()]
    return sorted((x for x in devices if x[0]), key=lambda x: -x[2])


class Watch:
    """Manages the connection to one watch and reconnects if it drops."""

    def __init__(self, on_status, on_battery, client_class=BleakClient,
                 find=BleakScanner.find_device_by_address, attempts=5, delay=3):
        self.on_status, self.on_battery = on_status, on_battery  # notify the UI
        self._client_class, self._find = client_class, find
        self._attempts, self._delay = attempts, delay
        self.address = None
        self.client = None
        self._wanted = False  # does the user want to stay connected?
        self._task = None

    @property
    def connected(self):
        return bool(self.client and self.client.is_connected)

    async def connect(self, address):
        self.address, self._wanted = address, True
        self.on_status("Connecting...")
        try:
            await self._open()
        except Exception:
            self._wanted = False
            self.on_status("Not connected")
            raise

    async def _open(self):
        device = await self._find(self.address, timeout=15)
        if device is None:
            raise WatchError("Watch not found. Make sure it is on and nearby.")
        client = self._client_class(device, disconnected_callback=self._lost, timeout=20)
        await client.connect()
        self.client = client
        try:
            await client.start_notify(BATTERY, lambda _, data: self.on_battery(decode_battery(data)))
        except Exception:
            pass  # the connection is still useful without battery notifications
        self.on_status("Connected")

    def _lost(self, client):
        if client is self.client and self._wanted:
            self._task = asyncio.get_running_loop().create_task(self._reconnect())

    async def _reconnect(self):
        for n in range(1, self._attempts + 1):
            self.on_status(f"Connection lost, retrying ({n}/{self._attempts})")
            await asyncio.sleep(self._delay)
            try:
                await self._open()
                return
            except Exception:
                continue
        self._wanted = False
        self.on_status("Not connected")

    async def read(self):
        """Read device information and battery. Missing fields become '-'."""
        if not self.connected:
            raise WatchError("Connect to the watch first.")
        result = {}
        for name, uuid in INFO.items():
            try:
                result[name] = decode_text(await self.client.read_gatt_char(uuid))
            except Exception:
                result[name] = "-"
        try:
            battery = decode_battery(await self.client.read_gatt_char(BATTERY))
        except Exception:
            battery = None
        result["Battery"] = f"{battery}%" if battery else "Not reported by watch"
        return result

    async def disconnect(self):
        self._wanted = False
        if self._task:
            self._task.cancel()
        if self.client:
            await self.client.disconnect()
        self.on_status("Not connected")
