from datetime import datetime

import psycopg

from database_errors import DatabaseBackendError


class PostgresLogger:
    def __init__(self, host, port, user, password, database):
        self.host = host
        self.port = port
        self.user = user
        self.password = password
        self.database = database

    def insert(self, logdate, battery, pv1, pv2, demand, feedin, consumption, temp):
        pv = pv1 + pv2
        values = (
            datetime.strptime(logdate, "%Y-%m-%d %H:%M"),
            demand,
            feedin,
            consumption,
            battery,
            pv,
            pv1,
            pv2,
            temp,
        )
        query = """
            INSERT INTO logs (
                date, demand, feedin, consumption, battery_percent,
                pv, pv1, pv2, temperature
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
        """

        try:
            with psycopg.connect(
                host=self.host,
                port=self.port,
                user=self.user,
                password=self.password,
                dbname=self.database
            ) as conn:
                with conn.cursor() as cur:
                    cur.execute(query, values)
        except psycopg.Error as error:
            raise DatabaseBackendError("PostgreSQL insert failed") from error
