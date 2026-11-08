import json
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

import pytest

from kobra3 import bridge
from kobra3.gui import strings as S


@pytest.mark.parametrize("g,j", [((2026, 3, 21), (1405, 1, 1)), ((2026, 11, 8), (1405, 8, 17)),
                                 ((2025, 3, 20), (1403, 12, 30)), ((2024, 3, 20), (1403, 1, 1))])
def test_jalali(g, j):
    assert S.jalali(*g) == j


def test_duration_and_size():
    assert S.duration(45) == "45 دقیقه"
    assert S.duration(125) == "2 ساعت و 5 دقیقه"
    assert S.size(42) == "42 بایت"


def test_error_text_translates_known_errors():
    assert "LAN" in S.error_text("printer is not in LAN mode (ctrlType=cloud)")
    assert S.error_text("weird").startswith("مشکلی پیش آمد")


@pytest.fixture
def server(monkeypatch):
    calls = []
    monkeypatch.setattr(bridge, "send_and_print", lambda name, data: calls.append((name, data)) or
                        [{"paint_index": 0, "ams_index": 2}])
    srv = ThreadingHTTPServer(("127.0.0.1", 0), bridge.Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_address[1]}", calls
    srv.shutdown()


def _post(url, print_flag):
    boundary = "XyZ"
    parts = [f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="a.gcode"\r\n\r\nG1 X1\r\n']
    if print_flag is not None:
        parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="print"\r\n\r\n{print_flag}\r\n')
    body = ("".join(parts) + f"--{boundary}--\r\n").encode()
    req = urllib.request.Request(url + "/api/files/local", data=body, method="POST",
                                 headers={"Content-Type": f"multipart/form-data; boundary={boundary}"})
    return urllib.request.urlopen(req, timeout=5)


def test_upload_only_is_refused(server):
    url, calls = server
    with pytest.raises(urllib.error.HTTPError) as e:
        _post(url, "false")
    assert e.value.code == 409 and not calls


def test_upload_and_print_starts_job(server):
    url, calls = server
    r = _post(url, "true")
    assert r.status == 201
    assert calls == [("a.gcode", b"G1 X1")]
    recent = json.load(urllib.request.urlopen(url + "/api/kobra3/status", timeout=5))["recent"]
    assert recent[-1]["ok"] and "اسلات 3" in recent[-1]["detail"]
