import pymysql

from database_errors import DatabaseBackendError


class MariaDBLogger:
    def __init__(self, host, port, user, password, database):
        self.host = host
        self.port = port
        self.user = user
        self.password = password
        self.database = database

    @staticmethod
    def _generate_insert(values):
        return f"INSERT INTO logs (date, demand, feedin, consumption, battery_percent, pv, pv1, pv2, temperature) VALUES (str_to_date('{values[0]}', '%Y-%m-%d %H:%i:%s'), {values[1]}, {values[2]}, {values[3]}, {values[4]}, {values[5]}, {values[6]}, {values[7]}, {values[8]})"

    def insert(self, logdate, battery, pv1, pv2, demand, feedin, consumption, temp):
        pv = pv1 + pv2
        csv_values = (logdate, demand, feedin, consumption, battery, pv, pv1, pv2, temp)
        query = self._generate_insert(csv_values)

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

            cur.execute(query)
            conn.commit()
        except pymysql.Error as error:
            raise DatabaseBackendError("MariaDB insert failed") from error
        finally:
            if conn is not None:
                try:
                    conn.close()
                except pymysql.Error:
                    pass
