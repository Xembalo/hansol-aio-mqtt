#!/bin/sh

set --

if [ -n "${ESS_HOST:-}" ]; then
  set -- "$@" "--ess_host=$ESS_HOST"
fi

if [ -n "${DATABASE_SYSTEM:-}" ]; then
  set -- "$@" "--database_system=$DATABASE_SYSTEM"
fi

if [ -n "${DATABASE_HOST:-}" ]; then
  set -- "$@" "--database_host=$DATABASE_HOST"
fi

if [ -n "${DATABASE_PORT:-}" ]; then
  set -- "$@" "--database_port=$DATABASE_PORT"
fi

if [ -n "${DATABASE_USER:-}" ]; then
  set -- "$@" "--database_user=$DATABASE_USER"
fi

if [ -n "${DATABASE_PASS:-}" ]; then
  set -- "$@" "--database_pass=$DATABASE_PASS"
fi

if [ -n "${DATABASE_NAME:-}" ]; then
  set -- "$@" "--database_name=$DATABASE_NAME"
fi

case "${MQTT_ENABLED:-}" in
  ""|0)
    ;;
  *)
    set -- "$@" --mqtt_enabled
    ;;
esac

if [ -n "${MQTT_CLIENT_IDENTIFIER:-}" ]; then
  set -- "$@" "--mqtt_client_identifier=$MQTT_CLIENT_IDENTIFIER"
fi

if [ -n "${MQTT_TOPIC:-}" ]; then
  set -- "$@" "--mqtt_topic=$MQTT_TOPIC"
fi

if [ -n "${MQTT_HOST:-}" ]; then
  set -- "$@" "--mqtt_host=$MQTT_HOST"
fi

if [ -n "${MQTT_USER:-}" ]; then
  set -- "$@" "--mqtt_user=$MQTT_USER"
fi

if [ -n "${MQTT_PASS:-}" ]; then
  set -- "$@" "--mqtt_pass=$MQTT_PASS"
fi

if [ -n "${MQTT_PORT:-}" ]; then
  set -- "$@" "--mqtt_port=$MQTT_PORT"
fi

if [ -n "${MQTT_QOS:-}" ]; then
  set -- "$@" "--mqtt_qos=$MQTT_QOS"
fi

if [ -n "${LOG_LEVEL:-}" ]; then
  set -- "$@" "--log_level=$LOG_LEVEL"
fi

exec python3 aio-mqtt.py "$@"
