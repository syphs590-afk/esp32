"""Entry point executed by MicroPython at boot. Requires classic ESP32, v1.29+."""
import os
import sys
import time
import network
from machine import Pin, TouchPad
import settings as cfg
from access import AccessControl
from controller import RoomController, TouchDetector
from server import TCPServer


def start_ap():
    if not 8 <= len(cfg.WIFI_PASSWORD) <= 63:
        raise ValueError("WPA2 passphrase must be 8-63 characters")
    network.WLAN(network.WLAN.IF_STA).active(False)
    ap = network.WLAN(network.WLAN.IF_AP)
    ap.active(True)
    ap.config(ssid=cfg.SSID, key=cfg.WIFI_PASSWORD,
              security=network.WLAN.SEC_WPA2, max_clients=cfg.MAX_WIFI_CLIENTS)
    # ESP32 AP defaults already use 192.168.4.1/24 and run a DHCP server.
    if ap.ifconfig()[0] != cfg.AP_IP:
        ap.ifconfig((cfg.AP_IP, "255.255.255.0", cfg.AP_IP, "0.0.0.0"))
    print("Wi-Fi:", cfg.SSID, "| WPA2 | IP:", ap.ifconfig()[0])
    return ap


def init_controller():
    led = Pin(cfg.LED_PIN, Pin.OUT)
    led.value(0 if cfg.LED_ACTIVE_HIGH else 1)
    touch = TouchPad(Pin(cfg.TOUCH_PIN))
    print("Calibrating GPIO", cfg.TOUCH_PIN, "- do not touch the wire!")
    samples = []
    for _ in range(20):
        samples.append(touch.read())
        time.sleep_ms(50)
    # Median is less affected by an isolated noisy sample.
    samples.sort()
    baseline = (samples[9] + samples[10]) // 2
    print("Touch baseline:", baseline)
    detector = TouchDetector(baseline, cfg.TOUCH_PERCENT, cfg.RELEASE_PERCENT,
                             cfg.RELEASE_SAMPLES)
    return RoomController(led, touch, detector, cfg.LED_ACTIVE_HIGH)


def main():
    print(os.uname())
    if sys.implementation.version[:2] < (1, 29):
        raise RuntimeError("Install MicroPython 1.29.0 or newer for station IP lookup")
    controller = init_controller()
    ap = start_ap()
    access = AccessControl(ap, cfg.ALLOWLIST_FILE)
    print("Registered MAC addresses:", sorted(access.allowed))
    with open("dashboard.html", "rb") as f:
        dashboard = f.read()
    server = TCPServer(controller, access, dashboard)
    print("Open http://%s/" % cfg.AP_IP)
    server.run()


if __name__ == "__main__":
    main()
