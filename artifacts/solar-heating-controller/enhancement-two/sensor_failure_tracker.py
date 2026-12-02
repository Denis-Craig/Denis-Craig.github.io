class SensorFailureTracker:
    def __init__(self, max_failures=3):
        self.max_failures = max_failures
        self.consecutive_failures = 0

    def record_failure(self):
        self.consecutive_failures += 1
        return self.consecutive_failures >= self.max_failures

    def reset(self):
        self.consecutive_failures = 0
        