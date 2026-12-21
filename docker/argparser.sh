#!/bin/sh

MY_ARGS=""

if [ -n "$ESS_HOST" ]; then
  MY_ARGS="$MY_ARGS --ess_host $ESS_HOST"
fi

if [ -n "$DATABASE_SYSTEM" ]; then
  MY_ARGS="$MY_ARGS --database_system $DATABASE_SYSTEM"
fi

if [ -n "$DATABASE_HOST" ]; then
  MY_ARGS="$MY_ARGS --database_host $DATABASE_HOST"
fi

if [ -n "$DATABASE_PORT" ]; then
  MY_ARGS="$MY_ARGS --database_port $DATABASE_PORT"
fi

if [ -n "$DATABASE_USER" ]; then
  MY_ARGS="$MY_ARGS --database_user $DATABASE_USER"
fi

if [ -n "$DATABASE_PASS" ]; then
  MY_ARGS="$MY_ARGS --database_pass $DATABASE_PASS"
fi

if [ -n "$DATABASE_NAME" ]; then
  MY_ARGS="$MY_ARGS --database_name $DATABASE_NAME"
fi

if [ -n "$MQTT_ENABLED" ]; then
  MY_ARGS="$MY_ARGS --mqtt_enabled"
fi

if [ -n "$MQTT_CLIENT_IDENTIFIER" ]; then
  MY_ARGS="$MY_ARGS --mqtt_client_identifier $MQTT_CLIENT_IDENTIFIER"
fi

if [ -n "$MQTT_TOPIC" ]; then
  MY_ARGS="$MY_ARGS --mqtt_topic $MQTT_TOPIC"
fi

if [ -n "$MQTT_HOST" ]; then
  MY_ARGS="$MY_ARGS --mqtt_host $MQTT_HOST"
fi

if [ -n "$MQTT_PORT" ]; then
  MY_ARGS="$MY_ARGS --mqtt_port $MQTT_PORT"
fi

if [ -n "$MQTT_QOS" ]; then
  MY_ARGS="$MY_ARGS --mqtt_qos $MQTT_QOS"
fi

if [ -n "$LOG_LEVEL" ]; then
  MY_ARGS="$MY_ARGS --log_level $LOG_LEVEL"
fi

exec python3 aio-mqtt.py $MY_ARGS
