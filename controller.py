"""LED and capacitive-touch state. TouchDetector can be tested without a board."""

class TouchDetector:
    def __init__(self, baseline, trigger_percent=30, release_percent=15,
                 release_samples=2):
        if baseline <= 0:
            raise ValueError("Touch baseline must be positive")
        self.baseline = baseline
        self.trigger_percent = trigger_percent
        self.release_percent = release_percent
        self.release_samples = release_samples
        self.touches = 0
        self.pressed = False
        self.release_count = 0

    def update(self, reading):
        # Detect a large deviation in either direction, without floating point.
        delta = abs(reading - self.baseline) * 100
        if not self.pressed:
            if delta >= self.baseline * self.trigger_percent:
                self.pressed = True
                self.release_count = 0
                self.touches += 1
                return True
        elif delta <= self.baseline * self.release_percent:
            # Hysteresis + consecutive release readings prevent repeated counts.
            self.release_count += 1
            if self.release_count >= self.release_samples:
                self.pressed = False
                self.release_count = 0
        else:
            self.release_count = 0
        return False


class RoomController:
    def __init__(self, led, touch, detector, active_high=True):
        self.led = led
        self.touch = touch
        self.detector = detector
        self.active_high = active_high
        self.set_led("off")

    def set_led(self, state):
        if state not in ("on", "off"):
            raise ValueError("Unknown LED state")
        self.led.value(int((state == "on") == self.active_high))
        self.led_state = state

    def sample(self):
        if self.detector.update(self.touch.read()):
            print("TOUCH", self.detector.touches)

    def status(self):
        return {"led": self.led_state, "touches": self.detector.touches}
