"""OctoPrint-compatible HTTP API on 127.0.0.1 so OrcaSlicer can send jobs to the printer.

OrcaSlicer printer preset -> Connection: host type "OctoPrint", hostname "127.0.0.1:7126".

* ``GET  /api/version``        -> fake OctoPrint version (Orca's "Test" button)
* ``POST /api/files/local``    -> multipart ``file`` (+ ``print=true``): upload and start with ACE mapping.
                                  Upload-only is refused: stock firmware would hang on "downloading files".
* ``GET  /api/kobra3/status``  -> JSON with recent jobs (used by the GUI)
* ``GET  /``                   -> small HTML status page (shown in Orca's Device tab)
"""
from __future__ import annotations

import email.parser
import email.policy
import html
import json
import os
import sys
import time
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import config
from .discovery import find_printer
from .lan import LanError
from .printing import send_and_print

RECENT: deque = deque(maxlen=20)  # dicts: time, file, ok, detail

PAGE = """<!doctype html><html lang="fa" dir="rtl"><head><meta charset="utf-8">
<meta http-equiv="refresh" content="10"><title>Kobra 3</title><style>
@font-face{{font-family:Vazirmatn;src:local("Vazirmatn FD"),local("Vazirmatn")}}
body{{background:#1e1e1e;color:#ddd;font:14px Vazirmatn,sans-serif;margin:24px}}
h1{{font-size:18px;margin:0 0 16px}} .dot{{display:inline-block;width:10px;height:10px;border-radius:50%;
background:{color};margin-left:8px}} table{{border-collapse:collapse;margin:8px 0 20px}}
td{{padding:4px 0 4px 16px}} td:first-child{{color:#999}} .muted{{color:#999}}
</style></head><body>
<h1><span class="dot"></span>{name} — {state}</h1>
<table>{info}</table>
<div class="muted">برای کنترل کامل پرینتر، برنامهٔ «کبرا ۳ کوفتی من» را باز کنید.
از OrcaSlicer همیشه با «Upload and Print» بفرستید.</div>
<h1 style="margin-top:24px">ارسال‌های اخیر</h1><table>{recent}</table>
</body></html>"""


def status_page() -> str:
    cfg = config.load()
    p = find_printer(cfg.get("printer_ip"), cfg.get("printer_serial"))
    if p:
        name, state, color = p.name, "آنلاین", "#2e7d32"
        rows = [("آی‌پی", p.ip), ("مدل", p.model), ("حالت اتصال", p.mode), ("شماره سریال", p.serial)]
    else:
        name, state, color = cfg.get("printer_name") or "Kobra 3", "پیدا نشد", "#c62828"
        rows = [("آخرین آی‌پی", cfg.get("printer_ip") or "—")]
    info = "".join(f"<tr><td>{html.escape(k)}</td><td>{html.escape(str(v))}</td></tr>" for k, v in rows)
    recent = "".join(
        f"<tr><td>{time.strftime('%H:%M', time.localtime(r['time']))}</td><td>{html.escape(r['file'])}</td>"
        f"<td>{'✓ ' + html.escape(r['detail']) if r['ok'] else '✗ ' + html.escape(r['detail'])}</td></tr>"
        for r in reversed(RECENT)) or '<tr><td class="muted">هنوز چیزی ارسال نشده</td></tr>'
    return PAGE.format(color=color, name=html.escape(name), state=state, info=info, recent=recent)


class Handler(BaseHTTPRequestHandler):
    server_version = "kobra3-bridge"

    def _send(self, code: int, body: bytes, ctype: str):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _json(self, code: int, obj):
        self._send(code, json.dumps(obj, ensure_ascii=False).encode(), "application/json; charset=utf-8")

    def do_GET(self):
        if self.path.startswith("/api/version"):
            cfg = config.load()
            if not find_printer(cfg.get("printer_ip"), cfg.get("printer_serial")):
                return self._json(503, {"error": "Kobra printer not found on the network"})
            return self._json(200, {"api": "0.1", "server": "1.9.0", "text": "OctoPrint 1.9.0"})
        if self.path.startswith("/api/kobra3/status"):
            return self._json(200, {"recent": list(RECENT)})
        if self.path.startswith("/api/"):
            return self._json(404, {"error": "not found"})
        self._send(200, status_page().encode(), "text/html; charset=utf-8")

    def do_POST(self):
        if not self.path.startswith("/api/files/local"):
            return self._json(404, {"error": "not found"})
        length = int(self.headers.get("Content-Length", 0))
        raw = f"Content-Type: {self.headers['Content-Type']}\r\n\r\n".encode() + self.rfile.read(length)
        msg = email.parser.BytesParser(policy=email.policy.HTTP).parsebytes(raw)
        parts = {p.get_param("name", header="content-disposition"): p for p in msg.iter_parts()}
        part = parts.get("file")
        if part is None:
            return self._json(400, {"error": "no file field"})
        name = os.path.basename(part.get_filename() or "orca.gcode")
        want_print = "print" in parts and parts["print"].get_payload(decode=True).strip().lower() == b"true"
        if not want_print:
            RECENT.append({"time": time.time(), "file": name, "ok": False, "detail": "فقط آپلود؛ رد شد"})
            return self._json(409, {"error": "Kobra 3 LAN: use 'Upload and Print' "
                                             "(upload-only leaves the printer stuck on 'downloading files')"})
        try:
            mapping = send_and_print(name, part.get_payload(decode=True))
        except (LanError, OSError, ValueError) as e:
            RECENT.append({"time": time.time(), "file": name, "ok": False, "detail": str(e)})
            return self._json(502, {"error": str(e)})
        slots = "، ".join(f"رنگ {m['paint_index'] + 1} ← اسلات {m['ams_index'] + 1}" for m in mapping)
        RECENT.append({"time": time.time(), "file": name, "ok": True, "detail": slots})
        print(f"started {name}: {mapping}", flush=True)
        self._json(201, {"done": True, "files": {"local": {"name": name, "origin": "local"}}})

    def log_message(self, fmt, *args):
        sys.stderr.write("%s\n" % (fmt % args))


def serve(port: int | None = None) -> None:
    port = port or int(os.environ.get("BRIDGE_PORT") or config.load()["bridge_port"])
    ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()
