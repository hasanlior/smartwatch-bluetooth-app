# Smartwatch Bluetooth App

A Python desktop app for Windows that connects to a smartwatch over Bluetooth LE and shows information read from the watch.

## Group members

This university project was made as a group by:

- Mahmuthan Can
- Hasan Demirci
- Mehmet Okçu
- Eren Yılmaz

## Plan: how the connection is established and supported

1. **Scan:** Search for nearby BLE devices and list the named ones by signal strength.
2. **Connect:** The user selects their watch and the app connects to its address.
3. **Read:** Read the standard "Device Information" and "Battery" services. Fields the watch leaves empty are shown as `-`.
4. **Keep the connection:** If the connection drops, retry up to 5 times, 3 seconds apart. Do not retry if the user disconnected on purpose.

| File | Purpose |
|---|---|
| `watch.py` | Bluetooth: scan, connect, read, reconnect |
| `app.py` | User interface (Tkinter) |
| `test_watch.py` | Automated tests with a fake watch |

Bluetooth work runs in a separate thread so the window does not freeze. Results are passed to the interface through a queue.

## How to run

```
pip install -r requirements.txt
python app.py
```

Press **Scan**, select your watch, then press **Connect**. If the watch is not listed, turn off Bluetooth on your phone, because the watch may be connected to it.

## Testing

```
python -m unittest -v
```

- **Automated tests:** 8 of 8 passed. They cover decoding, connecting, a missing watch, and reconnecting after a drop, all with a fake watch.
- **Test with a real watch ("Ultra2"):** Scanning, connecting, reading, disconnecting and connecting again all worked.

| Information | Value read from the watch |
|---|---|
| Manufacturer | LS767(4th) |
| Model | empty |
| Serial number | LJ |
| Firmware | V26644 |
| Hardware | LJ737_MB_V2.3 |
| Battery | 0 (invalid) |

## Known limitations

- This watch has a battery service but always sent 0 in our tests. The app shows "Not reported by watch" instead of a wrong percentage.
- Steps and heart rate are not read. The watch does not offer them through standard Bluetooth services; it probably uses the manufacturer's undocumented protocol.
- Automatic reconnection was tested with the fake watch, not with the real one.

This project was made with the help of AI (Claude).
