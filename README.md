# ESP Room Controller — Team 25

CSEN B403 · Introduction to Communication Networks · Winter 2026

A local room controller built with MicroPython 1.29+ on a classic ESP32.
The board creates its own password-protected Wi-Fi network. Authorized phones
and a laptop can control the built-in LED, watch the capacitive touch count
in near real time and inspect the connected-device list. No internet, cloud
service or phone application is required.

## Hardware

- BerryBase NMCU-ESP32 NodeMCU development board (ESP-WROOM-32).
- USB data cable.
- One jumper wire attached to **GPIO 4** with the other end free; optionally
  attach a small foil touch surface to the free end. Never connect this
  touch wire to a supply or ground.
- Onboard LED on **GPIO 2** as specified in the assignment. If the LED is
  active-low, change `LED_ACTIVE_HIGH` to `False` in settings.py.
- Two smartphones and one laptop.

No breadboard, external LED or additional sensor is needed for the default
configuration. If the board lacks a working GPIO 2 LED, use an external LED
with an appropriate series resistor (e.g. 330 ohms) from GPIO 2 to GND;
connect it with the board powered off.

## Repository layout

```text
firmware/
  main.py                Hardware initialization and access point
  settings.py            Team, network, pins and timing configuration
  access.py              Station MAC/IP lookup and persistent allow-list
  controller.py          Shared LED state and debounced touch count
  protocol.py            HTTP parsing, response construction and API routing
  server.py              Nonblocking TCP sockets and per-client servicing
  dashboard.html         Responsive HTML/CSS/JavaScript served by the board
  allowlist.example.txt  Blank registration template (no private addresses)
tests/
  test_project.py        Desktop unit and local TCP integration tests
docs/
  performance.md         Measurement method, table and grading/demo checklist
  github.md              Authentic team contribution and upload workflow
README.md
.gitignore
```

## Setup and execution

1. Download/install [Thonny](https://thonny.org/). Download the official
   [ESP32_GENERIC v1.29.0 firmware](https://micropython.org/download/ESP32_GENERIC/)
   for the classic ESP32-WROOM-32, not an S2, S3, C3 or H2 board.
2. Connect the ESP32 to the laptop by USB. In Thonny,
   **Run > Select interpreter** (or **Tools > Options > Interpreter**),
   choose MicroPython (ESP32), select the board's COM port and use **Install
   or update MicroPython**. Select the ESP32/WROOM generic board and v1.29.0
   or newer, or select the downloaded standard `.bin` for the board.
   Back up anything previously stored before erasing flash.
3. If the installer cannot enter bootloader mode, hold BOOT, briefly
   press EN/RESET, release EN and start the flash; release BOOT once the
   connection/flash starts. If no COM port appears, try a data-capable USB cable
   and check whether the CP210x USB-to-UART driver is needed.
4. In the Thonny Shell check:

   ```python
   import os
   print(os.uname())
   ```

   The release must be at least 1.29.0. Plug the jumper wire into GPIO 4 with
   the board unpowered, then reconnect USB.
5. On the computer, inspect `firmware/settings.py`. The network is already
   CN-Team25; choose a WPA2 passphrase at least eight characters long.
   The provided example password is `RoomDemo2026`. Use a private local
   password for the demo and do not commit your actual password.
6. Make a local copy of `allowlist.example.txt` named `allowlist.txt`.
   Insert the real MAC addresses of both phones and the laptop, one per line.
   Keep the real file off GitHub. If a separate private configuration was
   supplied, simply use its `allowlist.txt`.
7. In Thonny choose **View > Files**. Under **This computer**, navigate to
   the extracted project's firmware folder. Select the six Python files
   (`main.py`, `settings.py`, `access.py`, `controller.py`, `protocol.py`,
   `server.py`) and `dashboard.html`, right-click and choose
   **Upload to /**. Also upload the private `allowlist.txt` from its local
   folder. All eight files must be at the ESP32 filesystem root, not in
   a subdirectory. Upload `main.py` last if the board auto-starts.
   Do not copy the whole repository or the tests onto the board.
8. Close the running program with Ctrl+C if needed, then press EN/RESET.
   Leave the GPIO 4 wire untouched for the first second while the boot
   calibration is measured. The Shell should show firmware info,
   touch baseline, network name, registered devices and the dashboard URL.
9. On both iPhones open Settings > Wi-Fi, connect to CN-Team25, tap the
   information button and set **Private Wi-Fi Address** to Off or Fixed.
   If Fixed, use the fixed private MAC reported for this network rather
   than the device's general hardware address. On the laptop, disable
   random hardware addresses for this Wi-Fi network or register its actual
   address. Stay connected even if the device warns that there is no internet.
10. Open **http://192.168.4.1/** in each browser (explicitly use http, not https).
    Press Power ON/OFF and touch/release the wire. All approved dashboards
    should show the same state and count. The laptop must join this Wi-Fi
    to test the API.

### Registering the TA without restarting

Connect the TA's phone to the Wi-Fi and open the dashboard. Its 403 page
shows the actual MAC associated with its DHCP/IP address. On an already
registered phone, expand **Register another device**, enter that MAC and
press Register. The TA can reload the page immediately. The new MAC is
saved to the private allow-list on flash. If nobody is approved, edit the
local allowlist.txt, re-upload it and reset. The counter resets on reboot.

### Troubleshooting

- **Unknown MAC on 403 page:** check that MicroPython is v1.29+; older versions
  report MACs without their DHCP IPv4 mapping. Wait briefly for DHCP.
  If necessary interrupt the board program with Ctrl+C and run:
  `import network; ap=network.WLAN(network.WLAN.IF_AP); print(ap.status("stations"))`.
  Verify the station entries actually contain both MAC and IPv4. Restart
  after debugging. The server intentionally refuses any unresolved peer.
- **Known but denied MAC:** update the private list using the address on
  that device's 403 page, not a random or old MAC.
- **Touch not counting:** restart with the wire untouched. In a separate
  REPL session, compare untouch/touch readings with
  `from machine import Pin, TouchPad; t=TouchPad(Pin(4)); print(t.read())`.
  Tune `TOUCH_PERCENT` and `RELEASE_PERCENT` if necessary; keep release
  threshold lower than the trigger threshold. Confirm one count per distinct touch.
- **LED inverted:** adjust `LED_ACTIVE_HIGH` and re-upload settings.py.
- **Connection lost:** check Wi-Fi association, whether mobile data/VPN or
  Wi-Fi auto-switching is interfering, and if the board is still on.

## Network design and design decisions

| Layer | Implementation and reasoning |
|---|---|
| Link / Wi-Fi | ESP32 operates exclusively in access point mode. WPA2-PSK protects association with the team passphrase. Up to six stations can connect, including unregistered stations that receive HTTP 403 responses. |
| Network / IP | The board uses IPv4 192.168.4.1 and /24 subnet. The ESP32 firmware's AP DHCP server automatically assigns IPv4 addresses to associated stations; there is no external router. |
| Transport / TCP | A raw TCP listener binds to port 80. Nonblocking accept, receive and send operations service each open connection cooperatively. Incoming data is buffered until complete, outgoing data can be sent in pieces, and a 2.5 s deadline closes incomplete/slow sockets. One disconnect does not terminate the listener. |
| Application / HTTP | A small parser reads the request line, headers and Content-Length body; it routes method + path, generates HTTP status lines and correct Content-Length/type headers, and closes each connection. JSON transports LED status, touches and client list. |
| Client synchronization | All browser clients read one shared controller state. JavaScript requests status about every 500 ms after each request cycle; the connected-device table updates approximately every 1.5 s. |
| Hardware / touch | Calibrate the baseline from the median of 20 readings at boot. Sample approximately every 100 ms independently of HTTP traffic. A 30% deviation starts a touch, and two consecutive readings within 15% re-arm detection. A long touch produces one count. |

The nonblocking approach avoids blocking the main loop while a client sends
a request slowly. It also avoids threaded mutation of the LED/touch state.
The service supports multiple active connections, not merely multiple devices
taking turns connecting.

## HTTP API

All endpoints are protected by the same MAC allow-list, including the dashboard.

| Method and path | Request body | Successful response |
|---|---|---|
| GET / | — | HTML dashboard |
| GET /api/status | — | 200 `{"led":"off","touches":0}` |
| POST /api/led | `{"state":"on"}` or `{"state":"off"}` | 200 `{"led":"on"}` or `{"led":"off"}` |
| GET /api/clients | — | 200 JSON array of `{"mac": "...", "ip": "...", "allowed": true}` objects |
| POST /api/register | `{"mac":"aa:bb:cc:dd:ee:ff"}` | 200 registered MAC and allowed=true; authorized clients only |

- **200 OK:** valid request completed.
- **400 Bad Request:** malformed HTTP, malformed JSON, unknown LED state,
  invalid registration input, or registration storage failure.
- **403 Forbidden:** device is not allowed, even if it requests an API or
  nonexistent path. The HTML error page displays the resolved device MAC
  or reports that it could not be resolved.
- **404 Not Found:** unknown path or unsupported method from an authorized client.

The minimal HTTP implementation deliberately does not support persistent
connections or chunked requests. It bounds header/body size to preserve RAM.
Incomplete connections that close before a request can be answered are
logged as aborted rather than given an invented HTTP response.

## MAC-based access control

The server takes the peer IP directly from the accepted TCP socket and reads
the ESP32 access point's station list to match that IP to its MAC. The
canonical MAC is compared with the list loaded from private flash storage.
Unregistered, missing and ambiguous matches are denied. A client cannot
authorize itself by including a fake MAC or IP in an HTTP header. Serial
logs show ALLOW/DENY, IP, MAC, path and status per handled request.

**Limitations:**

1. A knowledgeable attacker may spoof a permitted MAC address; a MAC address
   is not a cryptographic identity.
2. Phones and laptops can use randomized/private MAC addresses. If the address
   changes, the same physical device is denied until the new address is approved.
3. Resolution depends on the AP station/IP mapping and DHCP having completed;
   missing or stale information can cause denials. Use firmware 1.29+.
4. The allow-list controls application access, not Wi-Fi association. A device
   knowing the WPA2 passphrase can associate, see its own 403 page and consume
   connection slots even when it cannot control the LED.
5. HTTP is not TLS and the lab design does not provide per-user accounts.
   Every already-authorized device may use the optional live registration
   endpoint. The implementation is intended for a controlled isolated lab
   network, not production security.

## Performance evaluation

Sampling interval: 100 ms. Dashboard polling interval: 500 ms (plus request
time). In ideal conditions, the detection and polling wait can add about
0–600 ms before network/rendering overhead; this is a design estimate,
**not** a measured result.

The dashboard includes a 10-request latency measurement tool. Follow
[docs/performance.md](docs/performance.md) to record actual numbers from
the board. The report must use real measurements and compare near/far
latency, and the touch delay versus the polling interval.

| Metric | Mean, 10 or more measured trials | Comparison |
|---|---:|---|
| GET /api/status RTT at 1 m | Pending live measurement | Compare near and far |
| GET /api/status RTT at far end of room | Pending live measurement | Far minus near |
| Touch-to-display delay | Pending live measurement | Compare with 500 ms polling |

## Verification and demo

Desktop tests use fake GPIO and AP objects and real loopback TCP connections.
Run with standard Python 3 (no dependencies):

```sh
python -m unittest discover -s tests -v
```

These tests verify request parsing, LED control, touch edge detection,
access denial, registration persistence, correct response codes, concurrent
clients and recovery after partial requests. They do not prove physical
Wi-Fi, DHCP, actual station tuple format, LED polarity, touch threshold or
hardware latency. Perform the live demo checklist in
[docs/performance.md](docs/performance.md) before submission.

On the laptop, once registered and joined to the AP, test in Windows
PowerShell (`curl.exe` avoids the PowerShell alias). To avoid Windows
JSON quoting problems, the examples below create the bodies using files
in the current directory:

```powershell
curl.exe -i http://192.168.4.1/api/status
Set-Content -NoNewline led-on.json '{"state":"on"}'
Set-Content -NoNewline led-off.json '{"state":"off"}'
curl.exe -i -X POST -H "Content-Type: application/json" --data-binary "@led-on.json" http://192.168.4.1/api/led
curl.exe -i -X POST -H "Content-Type: application/json" --data-binary "@led-off.json" http://192.168.4.1/api/led
curl.exe -i -X POST -H "Content-Type: application/json" -d hello http://192.168.4.1/api/led
curl.exe -i http://192.168.4.1/api/clients
curl.exe -i http://192.168.4.1/nothing-here
```

Expected statuses: 200, 200, 200, 400, 200, 404 respectively. To demonstrate
a partial request disconnect, use `nc 192.168.4.1 80` on a system where
netcat is installed, type `GET /` without finishing the HTTP request,
then press Ctrl+C. Immediately repeat the valid status request.

## Team contribution and references

Each student should review and own an actual technical contribution,
run their own tests, document any changes and commit using their own
GitHub account. Do not fabricate commits, performance results or authorship.
The provided source was prepared with LLM assistance; validate and understand
it as required by the course brief.

- [MicroPython v1.29 ESP32 reference](https://docs.micropython.org/en/v1.29.0/esp32/quickref.html)
- [MicroPython WLAN API](https://docs.micropython.org/en/v1.29.0/library/network.WLAN.html)
- [MicroPython socket API](https://docs.micropython.org/en/v1.29.0/library/socket.html)
- [BerryBase NodeMCU ESP32 board](https://www.berrybase.de/en/esp32-nodemcu-development-board/)
- CSEN B403 Course Project: ESP Controller, 26 November 2026.
