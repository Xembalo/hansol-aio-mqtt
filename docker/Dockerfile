FROM python:3-alpine

ENV ESS_HOST=
ENV DATABASE_SYSTEM=
ENV DATABASE_HOST=
ENV DATABASE_PORT=
ENV DATABASE_USER=
ENV DATABASE_PASS=
ENV DATABASE_NAME=
ENV MQTT_ENABLED=
ENV MQTT_CLIENT_IDENTIFIER=
ENV MQTT_TOPIC=
ENV MQTT_HOST=
ENV MQTT_USER=
ENV MQTT_PASS=
ENV MQTT_PORT=
ENV MQTT_QOS=
ENV LOG_LEVEL=DEBUG

ENV TZ=Europe/Berlin

WORKDIR /usr/src/app
RUN mkdir -p /data /log
VOLUME ["/data", "/log"]

COPY docker/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY docker/argparser.sh .
COPY *.py .

CMD ["./argparser.sh"]