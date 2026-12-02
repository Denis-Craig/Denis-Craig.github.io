import sqlite3
from contextlib import closing
from pathlib import Path


class DatabaseManager:
    def __init__(self, database_path=None):
        if database_path is None:
            database_path = (
                Path(__file__).resolve().parent / "data" / "solar_history.db"
            )

        self.database_path = Path(database_path)
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self.initialize_database()

    def initialize_database(self):
        with closing(sqlite3.connect(self.database_path)) as connection:
            with connection:
                connection.execute("""
                    CREATE TABLE IF NOT EXISTS temperature_history (
                        id INTEGER PRIMARY KEY,
                        period_start TEXT NOT NULL UNIQUE,
                        period_end TEXT NOT NULL,
                        indoor_min REAL,
                        indoor_max REAL,
                        indoor_avg REAL,
                        indoor_sample_count INTEGER NOT NULL,
                        chamber_min REAL,
                        chamber_max REAL,
                        chamber_avg REAL,
                        chamber_sample_count INTEGER NOT NULL,
                        outdoor_min REAL,
                        outdoor_max REAL,
                        outdoor_avg REAL,
                        outdoor_sample_count INTEGER NOT NULL
                    )
                """)

                connection.execute("""
                    CREATE TABLE IF NOT EXISTS event_log (
                        id INTEGER PRIMARY KEY,
                        timestamp TEXT NOT NULL,
                        event_type TEXT NOT NULL,
                        description TEXT NOT NULL
                    )
                """)
    def insert_temperature_record(self, record):
        with closing(sqlite3.connect(self.database_path)) as connection:
            with connection:
                connection.execute(f"""
                    INSERT INTO temperature_history (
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
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(period_start) DO UPDATE SET
                        {self.build_merge_clause()}
                """, record)

    def insert_event(self, timestamp, event_type, description):
        with closing(sqlite3.connect(self.database_path)) as connection:
            with connection:
                connection.execute("""
                    INSERT INTO event_log (
                        timestamp,
                        event_type,
                        description
                    ) VALUES (?, ?, ?)
                """, (timestamp, event_type, description))

    def build_merge_clause(self):
        assignments = []

        for sensor in ("indoor", "chamber", "outdoor"):
            minimum = f"{sensor}_min"
            maximum = f"{sensor}_max"
            average = f"{sensor}_avg"
            count = f"{sensor}_sample_count"

            assignments.extend([
                f"""
                {minimum} = COALESCE(
                    MIN({minimum}, excluded.{minimum}),
                    {minimum}, excluded.{minimum}
                )
                """,
                f"""
                {maximum} = COALESCE(
                    MAX({maximum}, excluded.{maximum}),
                    {maximum}, excluded.{maximum}
                )
                """,
                f"""
                {average} = (
                    COALESCE({average} * {count}, 0) +
                    COALESCE(excluded.{average} * excluded.{count}, 0)
                ) / NULLIF({count} + excluded.{count}, 0)
                """,
                f"""
                {count} = {count} + excluded.{count}
                """
            ])

        return ", ".join(assignments)
