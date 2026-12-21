import psycopg

from database_errors import DatabaseBackendError


class PostgresLogger:
    def __init__(self, host, port, user, password, database):
        self.host = host
        self.port = port
        self.user = user
        self.password = password
        self.database = database

    @staticmethod
    def _generate_insert(values):
        return f"INSERT INTO logs (date, demand, feedin, consumption, battery_percent, pv, pv1, pv2, temperature) VALUES (TO_TIMESTAMP('{values[0]}', 'YYYY-MM-DD HH24:MI:SS')::timestamp, {values[1]}, {values[2]}, {values[3]}, {values[4]}, {values[5]}, {values[6]}, {values[7]}, {values[8]})"

    def insert(self, logdate, battery, pv1, pv2, demand, feedin, consumption, temp):
        pv = pv1 + pv2
        csv_values = (logdate, demand, feedin, consumption, battery, pv, pv1, pv2, temp)
        query = self._generate_insert(csv_values)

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
