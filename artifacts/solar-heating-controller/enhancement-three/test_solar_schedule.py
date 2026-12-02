from datetime import date, timedelta
from solar_schedule import SolarSchedule
from solar_control import SolarController


schedule = SolarSchedule()

test_date = date(2026, 12, 21)
start_time, end_time = schedule.get_operating_hours(test_date)

assert start_time < end_time
assert start_time.date() == test_date
assert end_time.date() == test_date

print(f"Operating window: {start_time:%I:%M %p} to {end_time:%I:%M %p}")
print("Solar schedule test passed.")

test_date = date(2026, 6, 21)
start_time, end_time = schedule.get_operating_hours(test_date)

assert not schedule.is_operating_time(
    start_time - timedelta(minutes=1)
)

assert schedule.is_operating_time(start_time)

assert schedule.is_operating_time(
    start_time + timedelta(hours=2)
)

assert not schedule.is_operating_time(end_time)

print("Solar operating-time tests passed.")

controller = SolarController()

def scheduled_position(current_time):
    if not schedule.is_operating_time(current_time):
        return controller.update(False, None, None, 72)

    return controller.update(True, 65, 95, 72)


assert scheduled_position(start_time) == 75
assert scheduled_position(end_time) == 0

print("Scheduled baffle control tests passed.")
