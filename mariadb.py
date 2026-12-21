from datetime import datetime

import pymysql

from database_errors import DatabaseBackendError


class MariaDBLogger:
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

        conn = None
        try:
            conn = pymysql.connect(
                host=self.host,
                user=self.user,
                password=self.password,
                database=self.database,
                port=self.port
            )
            cur = conn.cursor()

            cur.execute(query, values)
            conn.commit()
        except pymysql.Error as error:
            raise DatabaseBackendError("MariaDB insert failed") from error
        finally:
            if conn is not None:
                try:
                    conn.close()
                except pymysql.Error:
                    pass
