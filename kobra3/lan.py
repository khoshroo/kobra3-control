"""Anycubic Kobra 3 LAN-mode client (stock firmware, "LAN mode" enabled on the printer).

How the stock firmware talks on the LAN:

* HTTP on port 18910
  - ``GET /info``       -> device info + a master ``token`` (no auth needed)
  - ``POST /ctrl?...``  -> signed handshake; returns AES-encrypted MQTT credentials
  - ``POST /gcode_upload?s=<key>`` -> multipart upload, file field name ``gcode``
* MQTT over TLS on port 9883 (self-signed, not verified) with the credentials above.
  Commands go to ``anycubic/anycubicCloud/v1/{web|slicer}/printer/<modelId>/<deviceId>/<type>``,
  reports come back on ``anycubic/anycubicCloud/v1/printer/public/<modelId>/<deviceId>/<type>/report``.

Protocol knowledge comes from rvanderp3/kobra-connect (Apache-2.0) and
ianloic/anycubic-orca-plugin, verified against a Kobra 3 Combo on firmware 2.4.6.7.
See docs/protocol.md for message shapes and which commands are verified.
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
import random
import ssl
import string
import tempfile
import threading
import time
import urllib.request
import uuid

import paho.mqtt.client as mqtt
from cryptography.hazmat.primitives import padding
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

PREFIX = "anycubic/anycubicCloud/v1"
HTTP_PORT = 18910
MQTT_PORT = 9883


class LanError(RuntimeError):
    """Raised for any printer-side or network failure, with a message safe to show users."""


def _md5(s: str) -> str:
    return hashlib.md5(s.encode()).hexdigest()


def http_json(url: str, method: str = "GET", timeout: float = 10, retries: int = 2) -> dict:
    """GET/POST returning JSON. Wi-Fi latency to the printer is spiky, so retry once."""
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, method=method, data=b"" if method == "POST" else None,
                                         headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.load(r)
        except OSError:
            if attempt == retries - 1:
                raise
            time.sleep(1)
    raise AssertionError("unreachable")


def get_info(host: str, timeout: float = 10, retries: int = 2) -> dict:
    """The printer's public /info document (model, serial ``cn``, ``ctrlType``, upload URL...)."""
    return http_json(f"http://{host}:{HTTP_PORT}/info", timeout=timeout, retries=retries)


def upload_file(host: str, filename: str, data: bytes, timeout: float = 600) -> str:
    """Upload a G-code file to the printer's internal storage. Returns the stored filename.

    NOTE: on stock firmware an upload puts the printer on a "downloading files" screen until a
    print-start command follows (see :meth:`KobraLan.start_print`). Never upload without starting.
    """
    url = get_info(host)["fileUploadurl"]
    boundary = "----kobra3" + os.urandom(8).hex()
    safe = filename.replace('"', "_")
    body = (  # only the "gcode" field: this exact shape is verified on firmware 2.4.6.7
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="gcode"; filename="{safe}"\r\n'
        "Content-Type: application/octet-stream\r\n\r\n"
    ).encode() + data + f"\r\n--{boundary}--\r\n".encode()
    req = urllib.request.Request(url, data=body, method="POST", headers={
        "Content-Type": f"multipart/form-data; boundary={boundary}",
        "X-File-Length": str(len(data)),
    })
    with urllib.request.urlopen(req, timeout=timeout) as r:
        res = json.load(r)
    if res.get("code") != 200:
        raise LanError(f"upload rejected: {res.get('message', res)}")
    return (res.get("data") or {}).get("gcode", filename)


class KobraLan:
    """One MQTT session with the printer. Thread-safe for publish/query; call close() when done."""

    def __init__(self, host: str):
        self.host = host
        self.info: dict | None = None
        self.creds: dict | None = None
        self.client: mqtt.Client | None = None
        self.reports: dict[str, dict] = {}  # report type -> last payload
        self.on_report = None  # optional callback(type, payload), called from the MQTT thread
        self._cond = threading.Condition()
        self._tmpfiles: list[str] = []

    # ------------------------------------------------------------------ connection
    def handshake(self) -> dict:
        self.info = info = get_info(self.host)
        if info.get("ctrlType") != "lan":
            raise LanError(f"printer is not in LAN mode (ctrlType={info.get('ctrlType')})")
        token = info["token"]
        ts = int(time.time() * 1000)
        nonce = "".join(random.choices(string.ascii_letters + string.digits, k=6))
        sign = _md5(_md5(token[:16]) + str(ts) + nonce)
        did = uuid.uuid4().hex.upper()
        ctrl = info.get("ctrlInfoUrl") or f"http://{self.host}:{HTTP_PORT}/ctrl"
        res = http_json(f"{ctrl}?ts={ts}&nonce={nonce}&sign={sign}&did={did}", method="POST")
        if res.get("code") != 200:
            raise LanError(f"handshake failed: {res}")
        iv = res["data"]["token"].encode()[:16].ljust(16, b"\0")
        dec = Cipher(algorithms.AES(token[16:32].encode()), modes.CBC(iv)).decryptor()
        raw = dec.update(base64.b64decode(res["data"]["info"])) + dec.finalize()
        unpad = padding.PKCS7(128).unpadder()
        self.creds = json.loads(unpad.update(raw) + unpad.finalize())
        return self.creds

    @property
    def model_id(self) -> str:
        return self.info["modelId"]

    @property
    def device_id(self) -> str:
        return self.creds["deviceId"]

    def connect(self, timeout: float = 15) -> None:
        if not self.creds:
            self.handshake()
        c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=f"kobra3ctl_{uuid.uuid4().hex[:8]}")
        c.username_pw_set(self.creds["username"], self.creds["password"])
        ctx = ssl.create_default_context()
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE  # printer uses a self-signed certificate
        if self.creds.get("devicecrt") and self.creds.get("devicepk"):
            paths = []
            for pem in (self.creds["devicecrt"], self.creds["devicepk"]):
                fd, path = tempfile.mkstemp(suffix=".pem")
                with os.fdopen(fd, "w") as f:
                    f.write(pem)
                paths.append(path)
            self._tmpfiles += paths
            ctx.load_cert_chain(*paths)
        c.tls_set_context(ctx)
        connected = threading.Event()

        def on_connect(cl, _u, _f, rc, _p):
            if rc == 0:
                cl.subscribe(f"{PREFIX}/printer/+/{self.model_id}/{self.device_id}/#")
                connected.set()

        def on_message(_cl, _u, msg):
            try:
                payload = json.loads(msg.payload)
            except ValueError:
                return
            kind = payload.get("type") or msg.topic.split("/")[-2]
            with self._cond:
                self.reports[kind] = payload
                self._cond.notify_all()
            if self.on_report:
                self.on_report(kind, payload)

        c.on_connect = on_connect
        c.on_message = on_message
        try:
            c.connect(self.host, MQTT_PORT, keepalive=60)
        except OSError as e:
            raise LanError(f"MQTT connect failed: {e}") from e
        c.loop_start()
        if not connected.wait(timeout):
            c.loop_stop()
            raise LanError("MQTT connect timed out")
        self.client = c

    def close(self) -> None:
        if self.client:
            self.client.loop_stop()
            self.client.disconnect()
            self.client = None
        for p in self._tmpfiles:
            try:
                os.unlink(p)
            except OSError:
                pass
        self._tmpfiles.clear()

    def __enter__(self):
        self.connect()
        return self

    def __exit__(self, *exc):
        self.close()

    # ------------------------------------------------------------------ messaging
    def publish(self, msg_type: str, action: str, data=None, web: bool = True) -> dict:
        """Send a command. ``web`` picks the web/ namespace (queries, controls) vs slicer/ (print start)."""
        if not self.client:
            raise LanError("not connected")
        ns = "web" if web else "slicer"
        payload = {"type": msg_type, "action": action, "timestamp": int(time.time() * 1000),
                   "msgid": str(uuid.uuid4()), "data": data}
        topic = f"{PREFIX}/{ns}/printer/{self.model_id}/{self.device_id}/{msg_type}"
        self.client.publish(topic, json.dumps(payload), qos=1).wait_for_publish(10)
        return payload

    def request(self, msg_type: str, action: str, data=None, web: bool = True, timeout: float = 8) -> dict:
        """Publish and wait for the next report of the same type. Raises LanError on timeout/error code."""
        with self._cond:
            self.reports.pop(msg_type, None)
        self.publish(msg_type, action, data, web)
        end = time.time() + timeout
        with self._cond:
            while msg_type not in self.reports and time.time() < end:
                self._cond.wait(end - time.time())
            rep = self.reports.get(msg_type)
        if rep is None:
            raise LanError(f"no reply to {msg_type}/{action}")
        if rep.get("code") not in (200, None):
            raise LanError(f"{msg_type}/{action} failed: {rep.get('code')} {rep.get('msg')}")
        return rep

    # ------------------------------------------------------------------ verified queries
    def status(self) -> str:
        """'free', 'busy', ... (verified)."""
        return self.request("status", "query").get("state")

    def printer_info(self) -> dict:
        """Full report: state, temp{curr_/target_ nozzle/hotbed}, project{progress, layers...} (verified)."""
        return self.request("info", "query").get("data") or {}

    def ace(self) -> dict:
        """First ACE unit: slots[index,type,color,status(5=loaded)], drying_status, temp, humidity (verified)."""
        data = self.request("multiColorBox", "getInfo").get("data") or {}
        boxes = data.get("multi_color_box") or [{}]
        return boxes[0]

    def list_files(self, usb: bool = False) -> list[dict]:
        """Records: filename, size, timestamp(ms), is_dir, plate_number (verified)."""
        rep = self.request("file", "listUdisk" if usb else "listLocal", {"path": "/"})
        return (rep.get("data") or {}).get("records") or []

    def start_camera(self) -> dict:
        """Ask the printer to start its camera stream (FLV at http://<ip>:18088/flv).
        Verified to reply code 11401 'camera not connected' when no camera module is fitted."""
        return self.request("video", "startCapture")

    # ------------------------------------------------------------------ commands
    def start_print(self, filename: str, filesize: int, md5: str, mapping: list[dict],
                    auto_leveling: bool = True) -> dict:
        """Start printing a file already on the printer (verified).

        mapping: [{paint_index, ams_index, paint_color[r,g,b,a], ams_color[r,g,b], material_type}]
        paint_index = filament/tool number in the G-code (T0..), ams_index = ACE slot (0-based).
        """
        data = {
            "taskid": "-1", "url": "", "filename": filename, "md5": md5, "filepath": None,
            "filetype": 1, "project_type": 1, "filesize": filesize,
            "ams_settings": {"use_ams": bool(mapping), "ams_box_mapping": mapping},
            "task_settings": {
                "auto_leveling": int(auto_leveling), "vibration_compensation": 0, "flow_calibration": 0,
                "dry_mode": 0, "timelapse": {"status": 0, "count": 0, "type": 0},
                "ai_settings": {"status": 0, "count": 0, "type": 0},
                "drying_settings": {"status": 0, "target_temp": 0, "duration": 0, "remain_time": 0},
                "model_objects_skip_parts": [],
            },
        }
        return self.publish("print", "start", data, web=False)

    def pause(self) -> dict:
        """Documented by kobra-connect; not yet verified on this printer."""
        return self.publish("print", "pause", {"taskid": "-1"}, web=False)

    def resume(self) -> dict:
        """Documented by kobra-connect; not yet verified on this printer."""
        return self.publish("print", "resume", {"taskid": "-1"}, web=False)

    def stop(self) -> dict:
        """Cancel the current print. Documented by kobra-connect; not yet verified on this printer."""
        return self.publish("print", "stop", {"taskid": "-1"}, web=False)

    def set_light(self, on: bool) -> dict:
        """Chamber light. Documented by kobra-connect; not yet verified on this printer."""
        return self.publish("light", "control", {"type": 3, "status": int(on), "brightness": 100 if on else 0})

    def delete_files(self, filenames: list[str], usb: bool = False) -> dict:
        """Delete files from printer storage. Payload shape is a best guess (see docs/protocol.md)."""
        return self.request("file", "deleteUdisk" if usb else "deleteLocal",
                            {"path": "/", "filenames": filenames})
