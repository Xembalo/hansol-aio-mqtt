import csv
import logging
import os

from database_errors import DatabaseBackendError
from mariadb import MariaDBLogger
from postgres import PostgresLogger

MISSING_INSERTS_FILE = "/data/missing_inserts.txt"


class Database:
    def __init__(self, database_system="", database_config=None):
        self._backend = None
        database_system = database_system.strip().lower()

        if not database_system:
            return

        if database_config is None:
            raise ValueError("Database configuration is required when database logging is enabled")

        backend_config = dict(database_config)
        if database_system in ("mariadb", "mysql"):
            self._backend = MariaDBLogger(**backend_config)
        elif database_system == "postgres":
            self._backend = PostgresLogger(**backend_config)
        else:
            raise ValueError(f"Unsupported database system: {database_system}")

        os.makedirs(os.path.dirname(MISSING_INSERTS_FILE), exist_ok=True)

    @property
    def enabled(self):
        return self._backend is not None

    @staticmethod
    def _decode_queued_insert(row):
        if len(row) == 9:
            logdate, demand, feedin, consumption, battery, _pv, pv1, pv2, temp = row
            row = (logdate, battery, pv1, pv2, demand, feedin, consumption, temp)
        elif len(row) != 8:
            raise ValueError(f"Unexpected queued database record with {len(row)} fields")

        logdate, battery, pv1, pv2, demand, feedin, consumption, temp = row
        return (
            logdate,
            float(battery),
            float(pv1),
            float(pv2),
            float(demand),
            float(feedin),
            float(consumption),
            float(temp),
        )

    def _queue_insert(self, values):
        with open(MISSING_INSERTS_FILE, "a", newline="", encoding="utf-8") as file:
            csv.writer(file, lineterminator="\n").writerow(values)

    def _rewrite_queue(self, rows):
        if not rows:
            os.remove(MISSING_INSERTS_FILE)
            return

        temporary_file = MISSING_INSERTS_FILE + ".tmp"
        with open(temporary_file, "w", newline="", encoding="utf-8") as file:
            csv.writer(file, lineterminator="\n").writerows(rows)
        os.replace(temporary_file, MISSING_INSERTS_FILE)

    def _retry_queued_inserts(self):
        if not os.path.exists(MISSING_INSERTS_FILE):
            return

        with open(MISSING_INSERTS_FILE, newline="", encoding="utf-8") as file:
            queued_rows = list(csv.reader(file))

        failed_rows = []
        for row in queued_rows:
            try:
                self._backend.insert(*self._decode_queued_insert(row))
            except (DatabaseBackendError, ValueError) as error:
                logging.warning("Could not replay queued database insert: %s", error)
                failed_rows.append(row)

        self._rewrite_queue(failed_rows)

    def insert(self, logdate, battery, pv1, pv2, demand, feedin, consumption, temp):
        if self._backend is None:
            return

        values = (logdate, battery, pv1, pv2, demand, feedin, consumption, temp)
        try:
            logging.debug("Inserting into database: %s", values)
            self._backend.insert(*values)
        except DatabaseBackendError as error:
            self._queue_insert(values)
            logging.warning("Database insert failed; queued for retry: %s", error)
            return

        self._retry_queued_inserts()
