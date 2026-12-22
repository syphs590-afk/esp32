"""Change these settings for your team's actual hardware and network."""

TEAM_NUMBER = "25"  # Assigned team number.
SSID = "CN-Team" + TEAM_NUMBER
WIFI_PASSWORD = "RoomDemo2026"  # Example only; replace before the demo.
AP_IP = "192.168.4.1"
MAX_WIFI_CLIENTS = 6

LED_PIN = 2
LED_ACTIVE_HIGH = True  # Change to False if the onboard LED is active-low.
TOUCH_PIN = 4
SAMPLE_MS = 100
TOUCH_PERCENT = 30
RELEASE_PERCENT = 15
RELEASE_SAMPLES = 2

PORT = 80
MAX_CONNECTIONS = 10
REQUEST_TIMEOUT_MS = 2500
MAX_HEADER_BYTES = 4096
MAX_BODY_BYTES = 512
ALLOWLIST_FILE = "allowlist.txt"
