"""User interface of the smartwatch app. Run with: python app.py"""
import asyncio
import queue
import threading
import tkinter as tk
from tkinter import ttk

from watch import INFO, Watch, scan


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Smartwatch Connection")
        self.geometry("520x560")

        # Only the main thread may touch Tkinter; the Bluetooth side writes to a queue
        self.queue = queue.Queue()
        # Bluetooth work runs in its own thread so the window never freezes
        self.loop = asyncio.new_event_loop()
        threading.Thread(target=self.loop.run_forever, daemon=True).start()
        self.watch = Watch(on_status=lambda m: self._post(self._set_status, m),
                           on_battery=lambda p: self._post(self._set_battery, p))

        bar = ttk.Frame(self, padding=10)
        bar.pack(fill="x")
        self.b_scan = ttk.Button(bar, text="Scan", command=self.scan)
        self.b_connect = ttk.Button(bar, text="Connect", command=self.connect)
        self.b_refresh = ttk.Button(bar, text="Refresh info", command=self.refresh)
        self.b_disconnect = ttk.Button(bar, text="Disconnect", command=self.disconnect)
        for b in (self.b_scan, self.b_connect, self.b_refresh, self.b_disconnect):
            b.pack(side="left", padx=3)

        self.devices = ttk.Treeview(self, columns=("name", "address", "signal"),
                                    show="headings", height=9)
        for key, title, width in (("name", "Device", 200), ("address", "Address", 170),
                                  ("signal", "Signal", 80)):
            self.devices.heading(key, text=title)
            self.devices.column(key, width=width)
        self.devices.pack(fill="both", expand=True, padx=10)

        box = ttk.LabelFrame(self, text="Watch information", padding=10)
        box.pack(fill="x", padx=10, pady=10)
        self.values = {}
        for i, name in enumerate([*INFO, "Battery"]):
            ttk.Label(box, text=name + ":").grid(row=i, column=0, sticky="w", padx=(0, 15))
            self.values[name] = tk.StringVar(value="-")
            ttk.Label(box, textvariable=self.values[name]).grid(row=i, column=1, sticky="w")

        self.status = tk.StringVar(value="Not connected")
        ttk.Label(self, textvariable=self.status, padding=10, wraplength=490).pack(fill="x")
        self.protocol("WM_DELETE_WINDOW", self.close)
        self._process_queue()

    def _post(self, function, *args):
        self.queue.put((function, args))

    def _process_queue(self):
        while not self.queue.empty():
            function, args = self.queue.get()
            function(*args)
        self.after(50, self._process_queue)

    def _run(self, job, on_done=None):
        """Run a Bluetooth job in the background and hand its result to the UI."""
        self.b_scan["state"] = self.b_connect["state"] = "disabled"

        async def wrapper():
            try:
                result = await job
                if on_done:
                    self._post(on_done, result)
            except Exception as e:
                self._post(self._set_status, f"Error: {e or type(e).__name__}")
            finally:
                self._post(self._enable_buttons)
        asyncio.run_coroutine_threadsafe(wrapper(), self.loop)

    def _enable_buttons(self):
        self.b_scan["state"] = self.b_connect["state"] = "normal"

    def _set_status(self, message):
        self.status.set(message)

    def _set_battery(self, percent):
        if percent:
            self.values["Battery"].set(f"{percent}%")

    def _show_info(self, info):
        for name, value in info.items():
            self.values[name].set(value)

    def _show_devices(self, devices):
        self.devices.delete(*self.devices.get_children())
        for name, address, signal in devices:
            self.devices.insert("", "end", iid=address, values=(name, address, f"{signal} dBm"))
        self._set_status(f"{len(devices)} device(s) found. Select your watch and press Connect.")

    def scan(self):
        self._set_status("Scanning...")
        self._run(scan(), self._show_devices)

    def connect(self):
        selected = self.devices.selection()
        if not selected:
            self._set_status("Select your watch from the list first.")
            return

        async def job():
            if self.watch.connected:
                await self.watch.disconnect()
            await self.watch.connect(selected[0])
            return await self.watch.read()
        self._run(job(), self._show_info)

    def refresh(self):
        self._run(self.watch.read(), self._show_info)

    def disconnect(self):
        self._run(self.watch.disconnect())

    def close(self):
        try:
            asyncio.run_coroutine_threadsafe(self.watch.disconnect(), self.loop).result(timeout=5)
        except Exception:
            pass
        self.destroy()


if __name__ == "__main__":
    App().mainloop()
