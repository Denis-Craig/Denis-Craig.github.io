from datetime import timedelta, timezone
from math import isfinite


class TemperatureAggregator:
    def __init__(self):
        self.indoor_readings = []
        self.chamber_readings = []
        self.outdoor_readings = []
        self.period_start = None

    def add_readings(self, indoor_temp, chamber_temp, outdoor_temp):
        if indoor_temp is not None and isfinite(indoor_temp):
            self.indoor_readings.append(indoor_temp)

        if chamber_temp is not None and isfinite(chamber_temp):
            self.chamber_readings.append(chamber_temp)

        if outdoor_temp is not None and isfinite(outdoor_temp):
            self.outdoor_readings.append(outdoor_temp)

    def calculate_statistics(self, readings):
        if not readings:
            return None, None, None, 0

        return (
            min(readings),
            max(readings),
            sum(readings) / len(readings),
            len(readings)
        )

    def reset(self):
        self.indoor_readings.clear()
        self.chamber_readings.clear()
        self.outdoor_readings.clear()

    def get_hour_start(self, timestamp):
        return timestamp.astimezone(timezone.utc).replace(
            minute=0, second=0, microsecond=0
        )

    def create_record(self):
        period_end = self.period_start + timedelta(hours=1)

        return (
            self.period_start.isoformat(),
            period_end.isoformat(),
            *self.calculate_statistics(self.indoor_readings),
            *self.calculate_statistics(self.chamber_readings),
            *self.calculate_statistics(self.outdoor_readings)
        )

    def process_readings(self, timestamp, indoor_temp,
                         chamber_temp, outdoor_temp):
        current_hour = self.get_hour_start(timestamp)
        record = None

        if self.period_start is None:
            self.period_start = current_hour

        elif current_hour > self.period_start:
            record = self.create_record()
            self.reset()
            self.period_start = current_hour

        self.add_readings(indoor_temp, chamber_temp, outdoor_temp)

        return record

    def finalize_period(self):
        if self.period_start is None:
            return None

        record = self.create_record()
        self.reset()
        self.period_start = None

        return record
    