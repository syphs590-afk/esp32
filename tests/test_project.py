"""Desktop tests: no ESP32 required. Run python -m unittest discover -s tests -v."""
import http.client
import json
from pathlib import Path
import socket
import sys
import tempfile
import threading
import time
import unittest
from concurrent.futures import ThreadPoolExecutor

FIRMWARE = Path(__file__).resolve().parents[1] / "firmware"
sys.path.insert(0, str(FIRMWARE))

from access import AccessControl, normalize_mac, station_fields
from controller import RoomController, TouchDetector
from protocol import parse_request, BadRequest
from server import TCPServer


class FakeAP:
    def __init__(self):
        # Representative v1.29 station entries, including an optional RSSI field.
        self.stations = [
            (bytes.fromhex("001122334455"), "127.0.0.1"),
            (bytes.fromhex("001122334466"), -49, "127.0.0.2"),
            (bytes.fromhex("001122334477"), "127.0.0.3"),
            (bytes.fromhex("001122334488"), "127.0.0.4"),
            (bytes.fromhex("001122334499"), -55),
        ]
    def status(self, name):
        assert name == "stations"
        return self.stations


class FakePin:
    def __init__(self):
        self.level = 0
    def value(self, new):
        self.level = new


class FakeTouch:
    def __init__(self):
        self.reading = 100
    def read(self):
        return self.reading


class UnitTests(unittest.TestCase):
    def test_mac_and_station_forms(self):
        self.assertEqual(normalize_mac(bytes.fromhex("aabbccddeeff")), "aa:bb:cc:dd:ee:ff")
        self.assertEqual(normalize_mac("AA-BB-CC-DD-EE-FF"), "aa:bb:cc:dd:ee:ff")
        self.assertIsNone(normalize_mac("unknown"))
        self.assertEqual(station_fields((b"\x01\x02\x03\x04\x05\x06", -50, b"\xc0\xa8\x04\x02")),
                         ("01:02:03:04:05:06", "192.168.4.2"))
        self.assertEqual(station_fields((b"\x01\x02\x03\x04\x05\x06", -50)),
                         ("01:02:03:04:05:06", None))

    def test_parser_split_body_and_headers(self):
        raw = b'POST /api/led HTTP/1.1\r\nContent-Length: 14\r\n\r\n{"state":"on"}'
        for i in range(len(raw)):
            self.assertIsNone(parse_request(bytearray(raw[:i])))
        self.assertEqual(parse_request(raw), ("POST", "/api/led", b'{"state":"on"}'))

    def test_bad_parser(self):
        for raw in [b"oops\r\n\r\n",
                    b"POST / HTTP/1.1\r\nContent-Length: -1\r\n\r\n",
                    b"POST / HTTP/1.1\r\nContent-Length: 10000\r\n\r\n",
                    b"POST / HTTP/1.1\r\nTransfer-Encoding: chunked\r\n\r\n"]:
            with self.assertRaises(BadRequest):
                parse_request(raw)

    def test_touch_edge_and_hysteresis(self):
        t = TouchDetector(100)
        self.assertTrue(t.update(65))
        for value in (45, 50, 80, 90, 60, 68):
            self.assertFalse(t.update(value))
        self.assertEqual(t.touches, 1)
        self.assertFalse(t.update(100))
        self.assertFalse(t.update(98))
        self.assertTrue(t.update(135))
        self.assertEqual(t.touches, 2)

    def test_access_fails_closed(self):
        with tempfile.TemporaryDirectory() as folder:
            filename = str(Path(folder) / "allowlist.txt")
            access = AccessControl(FakeAP(), filename)
            self.assertEqual(access.identify("127.0.0.1", access.clients()),
                             ("00:11:22:33:44:55", False))
            self.assertEqual(access.identify("127.0.0.99", access.clients()),
                             (None, False))
            access.register("00:11:22:33:44:55")
            self.assertEqual(access.identify("127.0.0.1", access.clients()),
                             ("00:11:22:33:44:55", True))
            self.assertIn("00:11:22:33:44:55", AccessControl(FakeAP(), filename).allowed)
            rows = access.clients() + [{"mac":"00:00:00:00:00:ff", "ip":"127.0.0.1", "allowed":True}]
            self.assertEqual(access.identify("127.0.0.1", rows), (None, False))


class IntegrationTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.access = AccessControl(FakeAP(), str(Path(self.folder.name) / "allowlist.txt"))
        for mac in ("00:11:22:33:44:55", "00:11:22:33:44:66", "00:11:22:33:44:77"):
            self.access.register(mac)
        self.pin, self.touch = FakePin(), FakeTouch()
        self.ctl = RoomController(self.pin, self.touch, TouchDetector(100))
        self.server = TCPServer(self.ctl, self.access, (FIRMWARE / "dashboard.html").read_bytes(),
                                host="127.0.0.1", port=0)
        self.port = self.server.listener.getsockname()[1]
        self.stop = threading.Event()
        self.thread = threading.Thread(target=self.loop, daemon=True)
        self.thread.start()

    def loop(self):
        while not self.stop.is_set():
            self.server.step()
            time.sleep(.005)

    def tearDown(self):
        self.stop.set()
        self.thread.join(3)
        self.server.close()
        self.folder.cleanup()

    def request(self, method, path, body=None, ip="127.0.0.1"):
        conn = http.client.HTTPConnection("127.0.0.1", self.port,
                                          timeout=4, source_address=(ip, 0))
        try:
            conn.request(method, path, body, {"Content-Type":"application/json"})
            res = conn.getresponse()
            return res.status, res.read(), res.getheader("Content-Type")
        finally:
            conn.close()

    def test_dashboard_and_required_api(self):
        code, page, mime = self.request("GET", "/")
        self.assertEqual(code, 200)
        self.assertIn(b"Power ON", page)
        self.assertIn("text/html", mime)
        code, body, _ = self.request("GET", "/api/status")
        self.assertEqual((code, json.loads(body)), (200, {"led":"off","touches":0}))
        code, body, _ = self.request("POST", "/api/led", '{"state":"on"}')
        self.assertEqual((code, json.loads(body)), (200, {"led":"on"}))
        self.assertEqual(self.pin.level, 1)
        self.assertEqual(json.loads(self.request("GET", "/api/status", ip="127.0.0.2")[1])["led"], "on")
        self.assertEqual(self.request("POST", "/api/led", '{"state":"off"}')[0], 200)
        self.assertEqual(self.pin.level, 0)
        rows = json.loads(self.request("GET", "/api/clients")[1])
        self.assertEqual(len(rows), 5)
        self.assertTrue(rows[0]["allowed"])
        self.assertFalse(rows[3]["allowed"])

    def test_400_404_403_and_live_approval(self):
        self.assertEqual(self.request("POST", "/api/led", "hello")[0], 400)
        self.assertEqual(self.request("POST", "/api/led", '{"state":"maybe"}')[0], 400)
        self.assertEqual(self.request("POST", "/api/led", "[]")[0], 400)
        self.assertEqual(self.request("GET", "/nothing-here")[0], 404)
        self.assertEqual(self.request("GET", "/api/led")[0], 404)
        self.assertEqual(self.request("GET", "/api/status", ip="127.0.0.4")[0], 403)
        code, body, _ = self.request("GET", "/", ip="127.0.0.4")
        self.assertEqual(code, 403)
        self.assertIn(b"00:11:22:33:44:88", body)
        self.assertEqual(self.request("POST", "/api/register", '{"mac":"00:11:22:33:44:88"}', ip="127.0.0.4")[0],403)
        code, body, _ = self.request("GET", "/", ip="127.0.0.5")
        self.assertEqual(code, 403)
        self.assertIn(b"Unknown", body)
        self.assertEqual(self.request("POST", "/api/register", '{"mac":"00:11:22:33:44:88"}')[0], 200)
        self.assertEqual(self.request("GET", "/api/status", ip="127.0.0.4")[0], 200)

    def test_partial_disconnect_and_three_concurrent_clients(self):
        stuck = socket.create_connection(("127.0.0.1", self.port), timeout=2)
        stuck.sendall(b"GET /")
        try:
            with ThreadPoolExecutor(max_workers=3) as pool:
                results = list(pool.map(lambda ip: self.request("GET", "/api/status", ip=ip)[0],
                                        ("127.0.0.1","127.0.0.2","127.0.0.3")))
            self.assertEqual(results, [200, 200, 200])
        finally:
            stuck.close()
        time.sleep(.05)
        self.assertEqual(self.request("GET", "/api/status")[0], 200)

    def test_touch_updates_while_socket_is_partial(self):
        slow = socket.create_connection(("127.0.0.1", self.port), timeout=2)
        try:
            slow.sendall(b"GET /")
            self.touch.reading = 50
            time.sleep(.25)
            self.assertEqual(json.loads(self.request("GET", "/api/status")[1])["touches"], 1)
            time.sleep(.25)
            self.assertEqual(json.loads(self.request("GET", "/api/status")[1])["touches"], 1)
            self.touch.reading = 100
            time.sleep(.30)
            self.touch.reading = 50
            time.sleep(.20)
            self.assertEqual(json.loads(self.request("GET", "/api/status")[1])["touches"], 2)
        finally:
            slow.close()


if __name__ == "__main__":
    unittest.main()
