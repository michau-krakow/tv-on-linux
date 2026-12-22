#!/usr/bin/env python3
"""kodi-cec-watcher: make Kodi follow the TV's power, like a TV tuner.

  TV on, showing the Pi's HDMI input   -> play the last live TV channel in Kodi
  TV off, or switched to another input -> stop playback (frees the tuner)

It never sends a power-on or input-switch command, so a Pi reboot after a
power cut leaves the TV off. Kodi keeps libcec for the remote keys; this
watcher only listens (cec-ctl --monitor, needs CAP_NET_ADMIN) and asks the TV
for its power state every few seconds.

Which input the TV shows is learned from CEC broadcasts: ACTIVE_SOURCE,
SET_STREAM_PATH, ROUTING_CHANGE, ROUTING_INFORMATION, INACTIVE_SOURCE.

Run: kodi-cec-watcher.py [--device /dev/cec0] [--default-channel TVN] [-v]
Talks to Kodi over JSON-RPC TCP on 127.0.0.1:9090.
"""
import argparse, json, logging, os, re, socket, struct, subprocess, threading, time

log = logging.getLogger("kodi-cec-watcher")
STATE = os.path.expanduser("~/.local/state/kodi-cec-watcher/last-channel.json")


# ---------------------------------------------------------------- Kodi ---
def rpc(method, params=None, timeout=5):
    """One JSON-RPC call over Kodi's TCP interface. Returns result or raises."""
    req = {"jsonrpc": "2.0", "id": 1, "method": method, "params": params or {}}
    with socket.create_connection(("127.0.0.1", 9090), timeout=timeout) as s:
        s.sendall(json.dumps(req).encode())
        buf, dec = "", json.JSONDecoder()
        while True:
            chunk = s.recv(65536)
            if not chunk:
                raise ConnectionError("Kodi closed the connection")
            buf += chunk.decode(errors="replace")
            while buf:  # the stream can carry notifications before our reply
                buf = buf.lstrip()
                try:
                    obj, end = dec.raw_decode(buf)
                except ValueError:
                    break
                buf = buf[end:]
                if obj.get("id") == 1:
                    if "error" in obj:
                        raise RuntimeError(obj["error"])
                    return obj["result"]


def kodi_builtin(cmd):
    """Run a Kodi built-in command (JSON-RPC has none) through the EventServer,
    UDP 9777: HELO, ACTION (exec built-in), BYE."""
    def pkt(ptype, payload, seq):
        return (b"XBMC" + struct.pack("!BBHIIHI", 2, 0, ptype, seq, 1, len(payload),
                                      0x4B434543) + b"\0" * 10 + payload)
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        dst = ("127.0.0.1", 9777)
        s.sendto(pkt(0x01, b"kodi-cec-watcher\0\0" + struct.pack("!HII", 0, 0, 0), 1), dst)
        time.sleep(0.2)
        s.sendto(pkt(0x0A, b"\x01" + cmd.encode() + b"\0", 2), dst)
        time.sleep(0.2)
        s.sendto(pkt(0x03, b"", 3), dst)


def activate_source():
    """Make Kodi's libcec the active source. Only called when the TV already
    switched to our input: the TV then asks REQUEST_ACTIVE_SOURCE, and if nobody
    answers it declares itself the source (ACTIVE_SOURCE 0.0.0.0)."""
    log.info("telling the TV we are the active source (CECActivateSource)")
    kodi_builtin("CECActivateSource")


def kodi_alive():
    try:
        return rpc("JSONRPC.Ping", timeout=2) == "pong"
    except Exception:
        return False


def start_kodi():
    """Start Kodi in the user's Wayland session if it is not running."""
    env = dict(os.environ)
    env.setdefault("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}")
    env.setdefault("WAYLAND_DISPLAY", "wayland-0")
    log.info("Kodi not running: starting it")
    # systemd-run --user puts Kodi in the user session, not in this service
    subprocess.run(["systemd-run", "--user", "--collect", "--unit=kodi-tv",
                    "kodi", "--audio-backend=pulseaudio"], env=env,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(60):
        if kodi_alive():
            time.sleep(3)  # let the PVR add-on load its channels
            return True
        time.sleep(1)
    log.warning("Kodi did not answer JSON-RPC after 60 s")
    return False


def current_channel():
    """(channelid, label) of the live TV channel Kodi plays, else None."""
    try:
        players = rpc("Player.GetActivePlayers")
        for p in players:
            if p["type"] == "video":
                item = rpc("Player.GetItem", {"playerid": p["playerid"]})["item"]
                if item.get("type") == "channel":
                    return item["id"], item.get("label", "")
    except Exception:
        pass
    return None


def save_channel(ch):
    os.makedirs(os.path.dirname(STATE), exist_ok=True)
    with open(STATE, "w") as f:
        json.dump({"channelid": ch[0], "label": ch[1]}, f)


def load_channel(default_name):
    try:
        with open(STATE) as f:
            d = json.load(f)
            return d["channelid"], d.get("label", "")
    except Exception:
        pass
    try:
        chans = rpc("PVR.GetChannels", {"channelgroupid": "alltv"})["channels"]
        for c in chans:
            if c["label"].lower() == default_name.lower():
                return c["channelid"], c["label"]
        if chans:
            return chans[0]["channelid"], chans[0]["label"]
    except Exception as e:
        log.warning("cannot list channels: %s", e)
    return None


def play(default_name):
    if not kodi_alive() and not start_kodi():
        return
    activate_source()
    ch = load_channel(default_name)
    if not ch:
        log.warning("no channel to play")
        return
    log.info("playing %s (channel %s)", ch[1], ch[0])
    try:
        rpc("Player.Open", {"item": {"channelid": ch[0]}}, timeout=15)
    except Exception as e:
        log.warning("Player.Open failed: %s", e)


def stop():
    try:
        for p in rpc("Player.GetActivePlayers"):
            log.info("stopping playback")
            rpc("Player.Stop", {"playerid": p["playerid"]})
    except Exception:
        pass  # Kodi not running: nothing to stop


# ----------------------------------------------------------------- CEC ---
class Cec:
    def __init__(self, device):
        self.device = device
        self.lock = threading.Lock()
        self.changed = threading.Event()
        self.power = None        # "on" / "standby" / None (unknown)
        self.active_pa = None    # physical address the TV shows, None = unknown
        self.my_pa = self.read_my_pa()
        self.grace_until = 0     # while starting playback, see handle()
        self.reassert = False

    def read_my_pa(self):
        out = subprocess.run(["cec-ctl", "-d", self.device], capture_output=True,
                             text=True).stdout
        m = re.search(r"Physical Address\s*:\s*([0-9a-f.]+)", out)
        return m.group(1) if m else None  # None: unknown, never matches

    def set(self, **kw):
        with self.lock:
            for k, v in kw.items():
                if getattr(self, k) != v:
                    log.info("%s: %s -> %s", k, getattr(self, k), v)
                    setattr(self, k, v)
                    self.changed.set()

    def poll_power(self):
        """Ask the TV (logical address 0) for its power state."""
        r = subprocess.run(["cec-ctl", "-d", self.device, "--to", "0",
                            "--give-device-power-status"],
                           capture_output=True, text=True, timeout=10)
        if "unconfigured" in r.stdout + r.stderr:
            self.claim()
            return
        m = re.search(r"pwr-state:\s*([a-z-]+)", r.stdout)
        if not m:
            return  # no answer: keep the last known state
        st = m.group(1)
        self.set(power="on" if st in ("on", "to-on") else "standby")

    def claim(self):
        """Give the adapter a logical address while Kodi does not hold one.

        Without one (Kodi not running, or just exited) the kernel refuses to
        send anything, so the TV could not be polled. Kodi's libcec replaces
        this configuration when it starts. Claiming an address sends only
        REPORT_PHYSICAL_ADDR and DEVICE_VENDOR_ID; it does not wake the TV.
        """
        log.info("adapter has no logical address (Kodi not running): claiming one")
        subprocess.run(["cec-ctl", "-d", self.device, "--record",
                        "--osd-name", "Kodi"], capture_output=True, timeout=15)
        self.my_pa = self.read_my_pa() or self.my_pa

    def poll_loop(self, interval):
        while True:
            try:
                self.poll_power()
            except Exception as e:
                log.debug("power poll failed: %s", e)
            time.sleep(interval)

    def handle(self, msg, src, params):
        pa = params.get("phys-addr") or params.get("new-phys-addr")
        if (msg == "ACTIVE_SOURCE" and src == 0 and pa and pa != self.my_pa
                and self.active_pa == self.my_pa and time.time() < self.grace_until):
            # The TV switched to us, asked who the source is before Kodi was
            # ready, and then claimed the source itself. Answer, don't stop.
            log.info("TV claimed the source while we were starting: answering")
            with self.lock:
                self.reassert = True
            self.changed.set()
        elif msg in ("ACTIVE_SOURCE", "SET_STREAM_PATH", "ROUTING_CHANGE",
                     "ROUTING_INFORMATION") and pa:
            self.set(active_pa=pa)
        elif msg == "INACTIVE_SOURCE" and pa == self.my_pa:
            self.set(active_pa=None)
        elif msg == "STANDBY" and src == 0:
            self.set(power="standby", active_pa=None)
        elif msg == "REPORT_POWER_STATUS" and src == 0 and "pwr-state" in params:
            st = params["pwr-state"]
            self.set(power="on" if st in ("on", "to-on") else "standby")

    def monitor_loop(self):
        hdr = re.compile(r"^(Transmitted by|Received from) .*\((\d+) to (\d+)\): "
                         r"([A-Z_]+) \(0x[0-9a-f]+\)")
        while True:
            p = subprocess.Popen(["stdbuf", "-oL", "cec-ctl", "-d", self.device,
                                  "--monitor"], stdout=subprocess.PIPE,
                                 stderr=subprocess.STDOUT, text=True)
            # A message is a header line plus indented "key: value" lines. It is
            # handled again after each line (handle() is idempotent), so the
            # last message does not wait for the next one to arrive.
            msg, src, params = None, None, {}
            for line in p.stdout:
                m = hdr.match(line)
                if m:
                    msg, src, params = m.group(4), int(m.group(2)), {}
                elif not line.startswith((" ", "\t")):
                    # "Event: State Change: PA: 2.0.0.0, LA mask: ..." after a
                    # replug or when the TV hands out a new address
                    ev = re.search(r"State Change: PA: ([0-9a-f.]+)", line)
                    if ev:
                        pa = ev.group(1)
                        self.set(my_pa=None if pa == "f.f.f.f" else pa)
                    if "monitor mode failed" in line:
                        log.error("cec-ctl --monitor needs CAP_NET_ADMIN or root")
                    msg = None
                    continue
                elif msg:
                    kv = line.strip().split(":", 1)
                    if len(kv) != 2:
                        continue
                    params[kv[0].strip()] = kv[1].strip().split(" ")[0]
                else:
                    continue
                log.debug("CEC %s from %s %s", msg, src, params)
                self.handle(msg, src, params)
            p.wait()
            log.warning("cec-ctl --monitor exited (%s), restarting in 5 s", p.returncode)
            time.sleep(5)


# ---------------------------------------------------------------- main ---
def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--device", default="/dev/cec0", help="CEC adapter (HDMI-0 = /dev/cec0)")
    ap.add_argument("--default-channel", default="TVN", help="first channel, before one is remembered")
    ap.add_argument("--interval", type=float, default=4, help="power poll interval, seconds")
    ap.add_argument("-v", "--verbose", action="store_true")
    a = ap.parse_args()
    logging.basicConfig(level=logging.DEBUG if a.verbose else logging.INFO,
                        format="%(levelname)s %(message)s")

    cec = Cec(a.device)
    log.info("watching %s, our physical address %s", a.device, cec.my_pa)
    threading.Thread(target=cec.monitor_loop, daemon=True).start()
    threading.Thread(target=cec.poll_loop, args=(a.interval,), daemon=True).start()

    watching = False   # TV on and showing the Pi
    while True:
        cec.changed.wait(timeout=a.interval)
        cec.changed.clear()
        with cec.lock:
            now = (cec.power == "on" and cec.my_pa is not None
                   and cec.active_pa == cec.my_pa)
        if cec.reassert:
            cec.reassert = False
            if now:
                activate_source()
        if now and not watching:
            log.info("TV is on and shows the Pi")
            cec.grace_until = time.time() + 45   # covers a Kodi cold start
            play(a.default_channel)
            cec.grace_until = max(cec.grace_until, time.time() + 15)
        elif watching and not now:
            log.info("TV is off or shows another input")
            stop()
        watching = now
        if watching:
            ch = current_channel()
            if ch:
                save_channel(ch)


if __name__ == "__main__":
    main()
