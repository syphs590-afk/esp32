"""Small HTTP/1.x parser and application routing, implemented without a framework."""
import json
from settings import MAX_HEADER_BYTES, MAX_BODY_BYTES

REASONS = {200: "OK", 400: "Bad Request", 403: "Forbidden",
           404: "Not Found"}


def response(code, body, content_type="application/json; charset=utf-8"):
    if not isinstance(body, bytes):
        body = body.encode("utf-8")
    headers = ("HTTP/1.1 %d %s\r\n"
               "Content-Type: %s\r\n"
               "Content-Length: %d\r\n"
               "Connection: close\r\n"
               "Cache-Control: no-store\r\n"
               "\r\n") % (code, REASONS[code], content_type, len(body))
    return headers.encode("utf-8") + body


def json_reply(code, data):
    return response(code, json.dumps(data))


def forbidden(mac):
    # Only the canonical MAC or a fixed label is inserted, not an arbitrary input.
    page = """<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>403 Forbidden</title><style>
body{font-family:system-ui;background:#eef2f6;margin:0;padding:24px;color:#17283d}
main{max-width:480px;margin:10vh auto;background:white;padding:28px;border-radius:16px}
code{display:block;font-size:1.2rem;padding:16px;background:#eef2f6;overflow-wrap:anywhere}
</style><main><h1>403 Forbidden</h1><p>This device is not registered.</p>
<p>Your MAC address:</p><code>%s</code>
<p>Show this address to an authorized team member. After registration, reload this page.</p>
</main></html>""" % (mac or "Unknown - MAC could not be resolved")
    return response(403, page, "text/html; charset=utf-8")


class BadRequest(Exception):
    pass


def parse_request(buffer):
    """Return (method, path, body) only after all Content-Length bytes arrive."""
    end = bytes(buffer).find(b"\r\n\r\n")
    if end == -1:
        if len(buffer) > MAX_HEADER_BYTES:
            raise BadRequest("Headers too large")
        return None
    if end > MAX_HEADER_BYTES:
        raise BadRequest("Headers too large")
    try:
        lines = bytes(buffer[:end]).decode("utf-8").split("\r\n")
        method, target, version = lines[0].split()
        if version not in ("HTTP/1.0", "HTTP/1.1") or not target.startswith("/"):
            raise ValueError()
        headers = {}
        for line in lines[1:]:
            key, value = line.split(":", 1)
            key = key.strip().lower()
            if key in headers and key == "content-length":
                raise ValueError()
            headers[key] = value.strip()
        if "transfer-encoding" in headers:
            raise ValueError()  # No chunked request bodies in this small server.
        length_text = headers.get("content-length", "0")
        if not length_text.isdigit():
            raise ValueError()
        length = int(length_text)
        if length > MAX_BODY_BYTES:
            raise ValueError()
    except (ValueError, UnicodeError):
        raise BadRequest("Malformed HTTP request")
    start = end + 4
    if len(buffer) < start + length:
        return None
    return method, target.split("?", 1)[0], bytes(buffer[start:start + length])


def path_hint(buffer):
    # Best-effort path for logging aborted/malformed requests.
    try:
        fields = bytes(buffer).split(b"\r\n", 1)[0].decode("utf-8").split()
        return fields[1][:120] if len(fields) >= 2 else "-"
    except (ValueError, UnicodeError):
        return "-"


def parse_json_object(body):
    try:
        obj = json.loads(body.decode("utf-8"))
        if isinstance(obj, dict):
            return obj
    except (ValueError, TypeError, UnicodeError):
        pass
    return None


def route(method, path, body, controller, access, rows, mac, allowed, dashboard):
    """Access checking takes precedence over routing, including unknown paths."""
    if not allowed:
        return 403, forbidden(mac)
    if method == "GET" and path == "/":
        return 200, response(200, dashboard, "text/html; charset=utf-8")
    if method == "GET" and path == "/api/status":
        return 200, json_reply(200, controller.status())
    if method == "GET" and path == "/api/clients":
        return 200, json_reply(200, rows)
    if method == "POST" and path == "/api/led":
        obj = parse_json_object(body)
        if obj is None or obj.get("state") not in ("on", "off"):
            return 400, json_reply(400, {"error": "state must be on or off"})
        controller.set_led(obj["state"])
        return 200, json_reply(200, {"led": obj["state"]})
    if method == "POST" and path == "/api/register":
        # Optional endpoint: only an already-authorized device can approve a MAC.
        obj = parse_json_object(body)
        try:
            if obj is None:
                raise ValueError()
            registered = access.register(obj.get("mac"))
            return 200, json_reply(200, {"mac": registered, "allowed": True})
        except (ValueError, OSError):
            return 400, json_reply(400, {"error": "Invalid MAC or unable to save"})
    return 404, json_reply(404, {"error": "Not found"})
