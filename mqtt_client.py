import json
import logging

import paho.mqtt.client as mqtt
from calculations import kwh_per_minute_to_watts
from mqtt_homeassistant_utils import (
    HAAvailability,
    HABinarySensor,
    HADevice,
    HADeviceClassBinarySensor,
    HASensor,
    HASensorBattery,
    HASensorPower,
    HASensorTemperature,
)

class MqttPublisher:
    def __init__(
        self,
        broker_address,
        port,
        client_identifier,
        topic,
        qos,
        user,
        password,
        ess_host,
        device_info=None,
        enabled=True,
    ):
        self.enabled = enabled
        self.topic = topic
        self.qos = qos
        self._loop_started = False

        if not self.enabled:
            return

        if device_info is None:
            raise ValueError("device_info is required when MQTT is enabled")

        self._device = None
        if device_info is not None:
            self._device = HADevice(
                manufacturer="Samsung",
                model=device_info.model,
                name="ESS 5.5 AiO",
                sw_version=device_info.version,
                identifiers=[device_info.serial_number],
                configuration_url=f"http://{ess_host}:21710"
            )
        self._client = mqtt.Client(
            mqtt.CallbackAPIVersion.VERSION2,
            client_identifier
        )
        self._client.connected_flag = False
        self._client.sent_configuration_flag = False
        self._client.on_connect = self._on_connect
        self._client.on_connect_fail = self._on_connect_fail
        self._client.on_disconnect = self._on_disconnect

        if user != "":
            self._client.username_pw_set(username=user, password=password)

        self._client.will_set(
            self.topic + "/state",
            "offline",
            self.qos,
            retain=True
        )
        self._broker_address = broker_address
        self._port = port

    @property
    def connected(self):
        return self.enabled and self._client.connected_flag

    def start(self):
        if not self.enabled:
            return

        self._client.reconnect_delay_set(min_delay=1, max_delay=60)
        self._client.connect_async(self._broker_address, self._port)
        logging.info("Starting MQTT background loop; connecting to broker")
        self._loop_started = True
        self._client.loop_start()

    def stop(self):
        if not self.enabled or not self._loop_started:
            return

        try:
            if self._client.is_connected():
                offline_message = self._client.publish(
                    self.topic + "/state",
                    "offline",
                    qos=self.qos,
                    retain=True,
                )
                if offline_message.rc == mqtt.MQTT_ERR_SUCCESS:
                    offline_message.wait_for_publish(timeout=5)
                else:
                    logging.warning(
                        "Could not publish MQTT offline status: %s",
                        offline_message.rc,
                    )
        finally:
            try:
                self._client.disconnect()
            finally:
                self._client.loop_stop()

    def publish_stats(
        self,
        logdate,
        battery,
        pv1,
        pv2,
        demandgrid,
        feedingrid,
        consumption,
        temp,
        feedinbattery,
        demandbattery,
        errors,
    ):
        data = {
            "date": logdate,
            "battery": battery,
            "pv": round(kwh_per_minute_to_watts(pv1 + pv2), 2),
            "pv1": round(kwh_per_minute_to_watts(pv1), 2),
            "pv2": round(kwh_per_minute_to_watts(pv2), 2),
            "demandgrid": round(kwh_per_minute_to_watts(demandgrid), 2),
            "feedingrid": round(kwh_per_minute_to_watts(feedingrid), 2),
            "consumption": round(kwh_per_minute_to_watts(consumption), 2),
            "feedinbattery": round(kwh_per_minute_to_watts(feedinbattery), 2),
            "demandbattery": round(kwh_per_minute_to_watts(demandbattery), 2),
            "temperature": round(temp, 1),
        }

        self._client.publish(
            self.topic + "/values",
            json.dumps(data),
            qos=self.qos,
        )
        self._client.publish(
            self.topic + "/errors",
            json.dumps(errors),
            qos=self.qos,
        )

    def _on_connect(self, client, userdata, flags, reason_code, properties):
        if reason_code == 0:
            logging.info("MQTT connected")
            client.connected_flag = True
            self._publish_config()
        else:
            logging.warning("MQTT connection rejected: %s", reason_code)

    @staticmethod
    def _on_connect_fail(client, userdata):
        logging.warning("MQTT connection attempt failed; will retry")

    @staticmethod
    def _on_disconnect(client, userdata, flags, reason_code, properties):
        logging.info("MQTT disconnected")
        client.connected_flag = False

    def _publish_config(self):
        logging.info("pushing online message and auto discovery info for home assistant")
        if not self._client.connected_flag or self._client.sent_configuration_flag:
            return

        self._client.publish(
            self.topic + "/state",
            "online",
            qos=self.qos,
            retain=True,
        )
        availability = HAAvailability(topic=self.topic + "/state")
        state_topic = self.topic + "/values"
        device = self._device
        node_id = self.topic

        sensors = [
            HASensorBattery(
                node_id=node_id,
                unique_id=node_id + "_battery",
                name="Batterie",
                state_topic=state_topic,
                device=device,
                availability=availability,
                value_template="{{ value_json.battery }}",
            ),
            HASensorPower(
                node_id=node_id,
                unique_id=node_id + "_pv1_power",
                name="Photovoltaik 1 Leistung",
                state_topic=state_topic,
                device=device,
                availability=availability,
                icon="mdi:solar-power",
                value_template="{{ value_json.pv1 }}",
            ),
            HASensorPower(
                node_id=node_id,
                unique_id=node_id + "_pv2_power",
                name="Photovoltaik 2 Leistung",
                state_topic=state_topic,
                device=device,
                availability=availability,
                icon="mdi:solar-power",
                value_template="{{ value_json.pv2 }}",
            ),
            HASensorPower(
                node_id=node_id,
                unique_id=node_id + "_demand_grid_power",
                name="Entnahme vom Netz Leistung",
                state_topic=state_topic,
                device=device,
                availability=availability,
                value_template="{{ value_json.demandgrid }}",
            ),
            HASensorPower(
                node_id=node_id,
                unique_id=node_id + "_feedin_grid_power",
                name="Einspeisung ins Netz Leistung",
                state_topic=state_topic,
                device=device,
                availability=availability,
                value_template="{{ value_json.feedingrid }}",
            ),
            HASensorPower(
                node_id=node_id,
                unique_id=node_id + "_consumption_power",
                name="Hausverbrauch Leistung",
                state_topic=state_topic,
                device=device,
                availability=availability,
                value_template="{{ value_json.consumption }}",
            ),
            HASensorPower(
                node_id=node_id,
                unique_id=node_id + "_demand_battery_power",
                name="Entnahme aus Batterie Leistung",
                state_topic=state_topic,
                device=device,
                availability=availability,
                value_template="{{ value_json.demandbattery }}",
            ),
            HASensorPower(
                node_id=node_id,
                unique_id=node_id + "_feedin_battery_power",
                name="Einspeisung in Batterie Leistung",
                state_topic=state_topic,
                device=device,
                availability=availability,
                value_template="{{ value_json.feedinbattery }}",
            ),
            HASensorTemperature(
                node_id=node_id,
                unique_id=node_id + "_temperature",
                name="Temperatur",
                state_topic=state_topic,
                device=device,
                availability=availability,
                value_template="{{ value_json.temperature }}",
            ),
            HABinarySensor(
                node_id=node_id,
                unique_id=node_id + "_error",
                name="Fehler",
                state_topic=self.topic + "/errors",
                device=device,
                availability=availability,
                device_class=HADeviceClassBinarySensor.PROBLEM,
                value_template="{{ value_json.state }}",
            ),
            HASensor(
                node_id=node_id,
                unique_id=node_id + "_errorcode",
                name="Fehlercode",
                state_topic=self.topic + "/errors",
                device=device,
                availability=availability,
                value_template="{{ value_json.code }}",
            ),
            HASensor(
                node_id=node_id,
                unique_id=node_id + "_errorcategory",
                name="Fehlerkategorie",
                state_topic=self.topic + "/errors",
                device=device,
                availability=availability,
                value_template="{{ value_json.category }}",
            ),
            HASensor(
                node_id=node_id,
                unique_id=node_id + "_errortitle",
                name="Fehlertitel",
                state_topic=self.topic + "/errors",
                device=device,
                availability=availability,
                value_template="{{ value_json.title }}",
            ),
            HASensor(
                node_id=node_id,
                unique_id=node_id + "_erroraction",
                name="Fehleraktion",
                state_topic=self.topic + "/errors",
                device=device,
                availability=availability,
                value_template="{{ value_json.action }}",
            ),
        ]

        for sensor in sensors:
            sensor.publish(self._client)
