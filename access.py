"""Resolve a TCP peer IP through the AP station table, never client-supplied headers."""

def normalize_mac(value):
    # MicroPython's station list normally uses six raw MAC bytes.
    if isinstance(value, (bytes, bytearray)):
        if len(value) == 6:
            return ":".join("%02x" % n for n in value)
        try:
            value = bytes(value).decode()
        except (ValueError, UnicodeError):
            return None
    if not isinstance(value, str):
        return None
    s = value.strip().lower().replace("-", "").replace(":", "")
    if len(s) != 12 or any(c not in "0123456789abcdef" for c in s):
        return None
    return ":".join(s[i:i + 2] for i in range(0, 12, 2))


def normalize_ip(value):
    # Accept textual IPv4, or a four-byte network-order address.
    if isinstance(value, (bytes, bytearray)):
        if len(value) == 4:
            value = ".".join(str(n) for n in value)
        else:
            try:
                value = bytes(value).decode()
            except (ValueError, UnicodeError):
                return None
    if not isinstance(value, str):
        return None
    parts = value.split(".")
    if len(parts) != 4 or any(not p.isdigit() or len(p) > 3 for p in parts):
        return None
    nums = [int(p) for p in parts]
    if any(n > 255 for n in nums) or nums == [0, 0, 0, 0]:
        return None
    return ".".join(str(n) for n in nums)


def station_fields(entry):
    # New ESP32 firmware includes the client's IP in its station entry.
    # Scan additional fields by type so optional RSSI fields are harmless.
    if isinstance(entry, dict):
        mac = normalize_mac(entry.get("mac", entry.get("bssid")))
        ip = normalize_ip(entry.get("ip", entry.get("ip_address")))
        return mac, ip
    if isinstance(entry, (tuple, list)):
        if not entry:
            return None, None
        mac = normalize_mac(entry[0])
        ip = None
        for field in entry[1:]:
            ip = normalize_ip(field)
            if ip:
                break
        return mac, ip
    return normalize_mac(entry), None


class AccessControl:
    def __init__(self, ap, filename):
        self.ap = ap
        self.filename = filename
        self.allowed = set()
        try:
            with open(filename, "r") as f:
                for line in f:
                    mac = normalize_mac(line.split("#", 1)[0].strip())
                    if mac:
                        self.allowed.add(mac)
        except OSError:
            # Missing allow-list is safe: nobody is authorized.
            pass

    def clients(self):
        try:
            stations = self.ap.status("stations")
        except (OSError, ValueError):
            return []
        rows = []
        for entry in stations or []:
            mac, ip = station_fields(entry)
            if mac:
                rows.append({"mac": mac, "ip": ip,
                             "allowed": mac in self.allowed and ip is not None})
        return rows

    def identify(self, peer_ip, rows):
        # If no unique mapping exists, refuse. Never guess based on connection order.
        matches = [r for r in rows if r["ip"] == peer_ip]
        if len(matches) != 1:
            return None, False
        return matches[0]["mac"], matches[0]["allowed"]

    def register(self, value):
        mac = normalize_mac(value)
        if not mac:
            raise ValueError("Invalid MAC address")
        if mac not in self.allowed:
            # Save before authorizing; append keeps existing registrations intact.
            with open(self.filename, "a") as f:
                f.write(mac + "\n")
            self.allowed.add(mac)
        return mac
