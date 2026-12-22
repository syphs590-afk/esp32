"""A cooperative, nonblocking TCP server using MicroPython sockets directly."""
import socket
import errno
import time
from protocol import parse_request, BadRequest, path_hint, route, json_reply, forbidden
from settings import PORT, MAX_CONNECTIONS, REQUEST_TIMEOUT_MS, SAMPLE_MS

# CPython fallback exists only so the same server can be exercised on a laptop.
if hasattr(time, "ticks_ms"):
    ticks_ms = time.ticks_ms
    ticks_diff = time.ticks_diff
    sleep_ms = time.sleep_ms
else:
    def ticks_ms():
        return int(time.monotonic() * 1000)
    def ticks_diff(a, b):
        return a - b
    def sleep_ms(ms):
        time.sleep(ms / 1000)


def would_block(error):
    return bool(error.args) and error.args[0] in (
        errno.EAGAIN, getattr(errno, "EWOULDBLOCK", errno.EAGAIN))


class Client:
    def __init__(self, sock, ip):
        self.sock = sock
        self.ip = ip
        self.buffer = bytearray()
        self.output = None
        self.sent = 0
        self.started = ticks_ms()
        self.logged = False


class TCPServer:
    def __init__(self, controller, access, dashboard, host="0.0.0.0", port=PORT):
        self.controller = controller
        self.access = access
        self.dashboard = dashboard
        self.clients = []
        self.listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.listener.bind((host, port))
        self.listener.listen(MAX_CONNECTIONS)
        self.listener.setblocking(False)
        self.last_sample = ticks_ms()

    def log(self, client, mac, allowed, path, code):
        if not client.logged:
            print("%s IP=%s MAC=%s PATH=%s STATUS=%s" %
                  ("ALLOW" if allowed else "DENY", client.ip, mac or "unknown",
                   path, code))
            client.logged = True

    def identify(self, client):
        rows = self.access.clients()
        mac, allowed = self.access.identify(client.ip, rows)
        return rows, mac, allowed

    def reject_bad(self, client):
        _, mac, allowed = self.identify(client)
        if allowed:
            code = 400
            client.output = json_reply(400, {"error": "Bad request"})
        else:
            code = 403
            client.output = forbidden(mac)
        self.log(client, mac, allowed, path_hint(client.buffer), code)
        client.started = ticks_ms()

    def close_client(self, client):
        try:
            client.sock.close()
        except OSError:
            pass
        self.clients.remove(client)

    def accept_one(self):
        if len(self.clients) >= MAX_CONNECTIONS:
            return
        try:
            conn, peer = self.listener.accept()
        except OSError as e:
            if not would_block(e):
                print("Accept error:", e)
            return
        conn.setblocking(False)
        self.clients.append(Client(conn, peer[0]))

    def service(self, client):
        # Bound total read or write time, so partial requests cannot hog the server.
        if ticks_diff(ticks_ms(), client.started) >= REQUEST_TIMEOUT_MS:
            if client.output is None:
                self.reject_bad(client)
            else:
                self.close_client(client)
                return
        try:
            if client.output is None:
                data = client.sock.recv(1024)
                if data == b"":
                    _, mac, allowed = self.identify(client)
                    # No HTTP reply is possible after the peer closes mid-request.
                    self.log(client, mac, allowed, path_hint(client.buffer), "aborted")
                    self.close_client(client)
                    return
                if data is None:
                    return
                client.buffer.extend(data)
                try:
                    request = parse_request(client.buffer)
                except BadRequest:
                    self.reject_bad(client)
                    return
                if request is None:
                    return
                method, path, body = request
                rows, mac, allowed = self.identify(client)
                code, client.output = route(method, path, body, self.controller,
                                             self.access, rows, mac, allowed,
                                             self.dashboard)
                self.log(client, mac, allowed, path, code)
                client.started = ticks_ms()
                client.buffer = bytearray()  # Request is complete.
            # Nonblocking send may write only a portion of the response.
            sent = client.sock.send(client.output[client.sent:client.sent + 1460])
            if sent is not None:
                if sent == 0:
                    self.close_client(client)
                    return
                client.sent += sent
            if client.sent >= len(client.output):
                self.close_client(client)
        except OSError as e:
            if not would_block(e):
                if not client.logged:
                    _, mac, allowed = self.identify(client)
                    self.log(client, mac, allowed, path_hint(client.buffer), "aborted")
                self.close_client(client)

    def step(self):
        # Sample hardware independently of requests, about ten times per second.
        now = ticks_ms()
        if ticks_diff(now, self.last_sample) >= SAMPLE_MS:
            self.last_sample = now
            self.controller.sample()
        self.accept_one()
        for client in self.clients[:]:
            self.service(client)

    def run(self):
        try:
            while True:
                self.step()
                sleep_ms(10)
        finally:
            self.close()

    def close(self):
        for client in self.clients[:]:
            self.close_client(client)
        self.listener.close()
