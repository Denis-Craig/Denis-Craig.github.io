from datetime import datetime, timezone
from temperature_aggregator import TemperatureAggregator
from zoneinfo import ZoneInfo


aggregator = TemperatureAggregator()

aggregator.add_readings(65.0, 80.0, 40.0)
aggregator.add_readings(67.0, 100.0, 44.0)
aggregator.add_readings(69.0, 120.0, 48.0)

assert aggregator.calculate_statistics(
    aggregator.indoor_readings
) == (65.0, 69.0, 67.0, 3)

assert aggregator.calculate_statistics(
    aggregator.chamber_readings
) == (80.0, 120.0, 100.0, 3)

assert aggregator.calculate_statistics(
    aggregator.outdoor_readings
) == (40.0, 48.0, 44.0, 3)

print("Temperature aggregation tests passed.")

aggregator.reset()

aggregator.add_readings(65.0, None, 40.0)
aggregator.add_readings(None, 100.0, 44.0)
aggregator.add_readings(69.0, 120.0, None)
aggregator.add_readings(float("nan"), float("inf"), None)

assert aggregator.calculate_statistics(
    aggregator.indoor_readings
) == (65.0, 69.0, 67.0, 2)

assert aggregator.calculate_statistics(
    aggregator.chamber_readings
) == (100.0, 120.0, 110.0, 2)

assert aggregator.calculate_statistics(
    aggregator.outdoor_readings
) == (40.0, 44.0, 42.0, 2)

print("Invalid and missing readings tests passed.")

aggregator.reset()

for readings in (
    aggregator.indoor_readings,
    aggregator.chamber_readings,
    aggregator.outdoor_readings
):
    assert aggregator.calculate_statistics(readings) == (
        None, None, None, 0
    )

print("Aggregator reset and empty readings tests passed.")

aggregator = TemperatureAggregator()

assert aggregator.process_readings(
    datetime(2026, 11, 27, 10, 37, tzinfo=timezone.utc),
    65.0, 80.0, 40.0
) is None

assert aggregator.process_readings(
    datetime(2026, 11, 27, 10, 59, tzinfo=timezone.utc),
    69.0, 120.0, 48.0
) is None

record = aggregator.process_readings(
    datetime(2026, 11, 27, 11, 0, tzinfo=timezone.utc),
    70.0, 125.0, 50.0
)

expected_record = (
    "2026-11-27T10:00:00+00:00",
    "2026-11-27T11:00:00+00:00",
    65.0, 69.0, 67.0, 2,
    80.0, 120.0, 100.0, 2,
    40.0, 48.0, 44.0, 2
)

assert record == expected_record

assert aggregator.indoor_readings == [70.0]
assert aggregator.chamber_readings == [125.0]
assert aggregator.outdoor_readings == [50.0]

assert aggregator.period_start == datetime(
    2026, 11, 27, 11, 0, tzinfo=timezone.utc
)

print("Clock-hour reporting tests passed.")

aggregator = TemperatureAggregator()
local_timezone = ZoneInfo("America/New_York")

first_hour = datetime(
    2026, 11, 1, 1, 30,
    tzinfo=local_timezone, fold=0
)

second_hour = datetime(
    2026, 11, 1, 1, 30,
    tzinfo=local_timezone, fold=1
)

assert aggregator.process_readings(
    first_hour, 65.0, 80.0, 40.0
) is None

record = aggregator.process_readings(
    second_hour, 67.0, 85.0, 42.0
)

assert record[0] == "2026-11-01T05:00:00+00:00"
assert record[1] == "2026-11-01T06:00:00+00:00"

assert aggregator.indoor_readings == [67.0]

assert aggregator.period_start == datetime(
    2026, 11, 1, 6, 0, tzinfo=timezone.utc
)

print("Daylight saving time transition test passed.")

aggregator = TemperatureAggregator()

assert aggregator.finalize_period() is None

aggregator.process_readings(
    datetime(2026, 11, 27, 14, 15, tzinfo=timezone.utc),
    65.0, 80.0, 40.0
)

aggregator.process_readings(
    datetime(2026, 11, 27, 14, 30, tzinfo=timezone.utc),
    67.0, 100.0, 44.0
)

record = aggregator.finalize_period()

expected_record = (
    "2026-11-27T14:00:00+00:00",
    "2026-11-27T15:00:00+00:00",
    65.0, 67.0, 66.0, 2,
    80.0, 100.0, 90.0, 2,
    40.0, 44.0, 42.0, 2
)

assert record == expected_record
assert aggregator.period_start is None
assert not aggregator.indoor_readings
assert not aggregator.chamber_readings
assert not aggregator.outdoor_readings
assert aggregator.finalize_period() is None

print("Partial-period finalization tests passed.")
