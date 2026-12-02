from sensor_failure_tracker import SensorFailureTracker


tracker = SensorFailureTracker()

assert tracker.record_failure() is False
assert tracker.record_failure() is False
assert tracker.record_failure() is True

assert tracker.consecutive_failures == 3

tracker.reset()
assert tracker.consecutive_failures == 0

assert tracker.record_failure() is False
assert tracker.consecutive_failures == 1

print("Sensor failure tracker tests passed.")
