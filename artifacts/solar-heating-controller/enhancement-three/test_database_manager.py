import sqlite3
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

from database_manager import DatabaseManager


with TemporaryDirectory() as temp_directory:
    database_path = Path(temp_directory) / "test_solar.db"

    database = DatabaseManager(database_path)

    assert database_path.exists()
    print("Database creation test passed.")

    with closing(sqlite3.connect(database_path)) as connection:
        tables = connection.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table'"
        ).fetchall()

        table_names = {table[0] for table in tables}

        assert "temperature_history" in table_names
        assert "event_log" in table_names

    print("Database table creation tests passed.")

    record = (
            "2026-11-27T10:00:00",
            "2026-11-27T11:00:00",
            65.0, 68.0, 66.5, 60,
            80.0, 110.0, 95.0, 60,
            50.0, 55.0, 52.5, 60
        )

    database.insert_temperature_record(record)

    with closing(sqlite3.connect(database_path)) as connection:
        stored_record = connection.execute("""
            SELECT
                period_start,
                period_end,
                indoor_min,
                indoor_max,
                indoor_avg,
                indoor_sample_count,
                chamber_min,
                chamber_max,
                chamber_avg,
                chamber_sample_count,
                outdoor_min,
                outdoor_max,
                outdoor_avg,
                outdoor_sample_count
            FROM temperature_history
        """).fetchone()

        assert stored_record == record

    print("Temperature record storage test passed.")

    event = (
        "2026-11-27T11:00:00",
        "STATE_CHANGE",
        "Solar heating enabled"
    )

    database.insert_event(*event)

    with closing(sqlite3.connect(database_path)) as connection:
        stored_event = connection.execute("""
            SELECT timestamp, event_type, description
            FROM event_log
        """).fetchone()

        assert stored_event == event

    print("Event storage test passed.")

    partial_record = (
        "2026-11-27T10:00:00",
        "2026-11-27T11:00:00",
        64.0, 70.0, 68.0, 20,
        75.0, 120.0, 105.0, 20,
        None, None, None, 0
    )

    database.insert_temperature_record(partial_record)

    with closing(sqlite3.connect(database_path)) as connection:
        records = connection.execute("""
            SELECT * FROM temperature_history
        """).fetchall()

        assert len(records) == 1

        expected_record = (
            "2026-11-27T10:00:00",
            "2026-11-27T11:00:00",
            64.0, 70.0, 66.875, 80,
            75.0, 120.0, 97.5, 80,
            50.0, 55.0, 52.5, 60
        )

        assert records[0][1:] == expected_record

    print("Hourly record merging test passed.")

    empty_record = (
        "2026-11-27T11:00:00",
        "2026-11-27T12:00:00",
        None, None, None, 0,
        None, None, None, 0,
        None, None, None, 0
    )

    database.insert_temperature_record(empty_record)
    database.insert_temperature_record(empty_record)

    with closing(sqlite3.connect(database_path)) as connection:
        stored_record = connection.execute("""
            SELECT * FROM temperature_history
            WHERE period_start = ?
        """, (empty_record[0],)).fetchone()

        assert stored_record[1:] == empty_record

    print("Empty record merging test passed.")

    recovery_record = (
        "2026-11-27T11:00:00",
        "2026-11-27T12:00:00",
        65.0, 68.0, 66.5, 10,
        80.0, 90.0, 85.0, 10,
        40.0, 44.0, 42.0, 10
    )

    database.insert_temperature_record(recovery_record)

    with closing(sqlite3.connect(database_path)) as connection:
        stored_record = connection.execute("""
            SELECT * FROM temperature_history
            WHERE period_start = ?
        """, (recovery_record[0],)).fetchone()

        assert stored_record[1:] == recovery_record

    print("Missing readings recovery test passed.")
