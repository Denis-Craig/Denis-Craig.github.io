from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo
from astral import LocationInfo
from astral.sun import sun


class SolarSchedule:
    def __init__(self):
        self.location = LocationInfo(
            "New Castle",
            "USA",
            "America/New_York",
            41.0,
            -80.35
        )

    def get_operating_hours(self, day=None):
        if day is None:
            day = date.today()

        solar_times = sun(
            self.location.observer,
            date=day,
            tzinfo=self.location.timezone
        )

        # Limit solar heating to one hour after sunrise through one hour before sunset.
        start_time = solar_times["sunrise"] + timedelta(hours=1)
        end_time = solar_times["sunset"] - timedelta(hours=1)

        return start_time, end_time

    def is_operating_time(self, current_time=None):
        if current_time is None:
            current_time = datetime.now(
                ZoneInfo(self.location.timezone)
            )

        start_time, end_time = self.get_operating_hours(
            current_time.date()
        )

        return start_time <= current_time < end_time
    