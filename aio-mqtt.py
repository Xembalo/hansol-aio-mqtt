#!/usr/bin/env python3

import requests
from bs4 import BeautifulSoup
import time
import paho.mqtt.client as mqtt
import json
import sys
import argparse
import signal
import logging
import os
 
from mqtt_homeassistant_utils import HADevice, HAAvailability, HASensor, HABinarySensor, HASensorPower, HASensorBattery, HASensorTemperature, HADeviceClassBinarySensor
from errorcodes import errorcodes
from database import Database

#global Variables
loopEnabled = True
ESS_HOST = ""
ESS_REQUEST_TIMEOUT = (3.05, 10)
DATABASE_SYSTEM = ""
DATABASE_HOST = ""
DATABASE_PORT = None
DATABASE_USER = ""
DATABASE_PASS = ""
DATABASE_NAME = ""
MQTT_ENABLED = False
MQTT_CLIENT_IDENTIFIER = ""
MQTT_TOPIC = ""
MQTT_BROKER_ADDRESS = ""
MQTT_PORT = 0
MQTT_QOS = 0
MQTT_USER = ""
MQTT_PASS = ""
HADEVICE = None

# calcStats returns energy per minute; MQTT power sensors need watts.
KWH_PER_MINUTE_TO_WATTS = 60_000


#Name of log file storage
LOG_DIR = "/log"
LOG_FILE_NAME = os.path.join(LOG_DIR, "qhome_endless.log")
LOG_LEVEL = "DEBUG"

#Read Table Cell next to a given cell by its content
def findValue(soup, caption):
    return soup.find(string=caption).parent.next_sibling.contents[0].strip()

def findErrors(soup):
    error_string = soup.find(string=" Error Code String ").parent.parent.next_sibling.next_sibling.contents[0].contents[0].strip().strip("|$")
    return list(dict.fromkeys(code.strip() for code in error_string.split("$") if code.strip()))

def summarizeErrorField(values, separator="; "):
    summary = separator.join(values)
    if len(summary) > 255:
        return summary[:252] + "..."
    return summary

#Read general information
def readDeviceInfo(session):
    global HADEVICE

    for attempt in range(10):
        try:
            logging.info("Fetching device info attempt %s", str(attempt))
            response = session.get(
                "http://" + ESS_HOST + ":21710/f0",
                timeout=ESS_REQUEST_TIMEOUT,
            )
            response.raise_for_status()
        except requests.RequestException as error:
            logging.warning("Could not fetch device info: %s", error)
            time.sleep(10)
        else:
            break
    else:
        raise ValueError('myess not reachable')

    soup = BeautifulSoup(response.text, features="html.parser")

    model = findValue(soup, "EMS-Model Name")
    version = findValue(soup, "EMS Version")

    response = session.get(
        "http://" + ESS_HOST + ":21710/f8",
        timeout=ESS_REQUEST_TIMEOUT,
    )
    response.raise_for_status()
    soup = BeautifulSoup(response.text, features="html.parser")

    sn = findValue(soup, "S-Number")

    HADEVICE = HADevice(
        manufacturer="Samsung", 
        model=model,
        name="ESS 5.5 AiO",
        sw_version=version,
        identifiers=[sn],
        configuration_url="http://" + ESS_HOST + ":21710"
    )


#Read contents from qhome-stats-page
def readStats(session, with_errors):
    for attempt in range(10):
        try:
            logging.info("Fetching statts attempt %s", str(attempt))
            response = session.get(
                "http://" + ESS_HOST + ":21710/f8",
                timeout=ESS_REQUEST_TIMEOUT,
            )
            response.raise_for_status()
        except requests.RequestException as error:
            logging.warning("Could not fetch stats: %s", error)
            time.sleep(10)
        else:
            break
    else:
        raise ValueError('myess not reachable')
    
    soup = BeautifulSoup(response.text, features="html.parser")

    battery = float(findValue(soup, "BT_SOC"))
    pv1 = float(findValue(soup, "PV_1_P(30s)"))
    pv2 = float(findValue(soup, "PV_2_P(30s)"))
    grid = float(findValue(soup, "GRID_P(30s)"))
    temp = float(findValue(soup, "Temp"))
    load = float(findValue(soup, "LOAD_P(30s)"))

    if grid >= 0:
        demand = grid
        feedin = 0
    else:
        demand = 0
        feedin = grid * -1

    #Evaluate Errors only once
    if with_errors:
        errcodes = findErrors(soup)
        errors = []
        for errcode in errcodes:
            error = errorcodes.get(errcode, {
                "category": "WARNUNG",
                "title": "UNBEKANNTER FEHLER",
                "action": "Unbekannter Fehler",
            })
            errors.append({**error, "code": errcode})

        if errors:
            err = {
                "category": summarizeErrorField(
                    dict.fromkeys(error["category"] for error in errors), ", "
                ),
                "title": summarizeErrorField(error["title"] for error in errors),
                "action": summarizeErrorField(error["action"] for error in errors),
                "code": summarizeErrorField((error["code"] for error in errors), ", "),
                "state": "ON",
                "errors": errors,
            }
        else:
            err = {"category":"","title":"","action":"","code":"","state":"OFF","errors":[]}
        
        return battery, pv1, pv2, demand, feedin, load, temp, err
    else:
        return battery, pv1, pv2, demand, feedin, load, temp  

def calcStats(session):
    #Read values from stat page
    battery1, pv11, pv21, demand1, feedin1, consumption1, temp1, err = readStats(session, True)

    #wait 30 seconds, qhome avg over 30 seconds
    time.sleep(30)

    #Read next stats
    battery2, pv12, pv22, demand2, feedin2, consumption2, temp2 = readStats(session, False)

    #calc avg values
    batteryavg = (battery1 + battery2)/2
    tempavg = (temp1 + temp2)/2
    pv1avg = ((pv11 + pv12)/2000)/60 #divide by 60, 'cause we fetch every minute,
    pv2avg = ((pv21 + pv22)/2000)/60 
    demandgridavg = ((demand1 + demand2)/2000)/60
    feedingridavg = ((feedin1 + feedin2)/2000)/60
    consumptionavg = ((consumption1 + consumption2)/2000)/60
    
    #calc battery feedin or demand
    if pv1avg + pv2avg + demandgridavg > feedingridavg + consumptionavg:
        demandbatteryavg = 0
        feedinbatteryavg = pv1avg + pv2avg + demandgridavg - feedingridavg - consumptionavg
    else:
        feedinbatteryavg = 0
        demandbatteryavg = consumptionavg + feedingridavg - pv1avg - pv2avg - demandgridavg
    
    return batteryavg, pv1avg, pv2avg, demandgridavg, feedingridavg, consumptionavg, tempavg, feedinbatteryavg, demandbatteryavg, err

#push auto discovery info for home assistant
def pushMqttConfig(mqttclient: mqtt.Client, device: HADevice):
    logging.info("pushing online message and auto discovery info for home assistant")
    if mqttclient.connected_flag and not mqttclient.sent_configuration_flag:
        
        #Status/Alive Message
        mqttclient.publish(MQTT_TOPIC + "/state", "online", qos=MQTT_QOS, retain=True)

        haAvailability = HAAvailability(topic=MQTT_TOPIC + "/state")

        sensors = [
            HASensorBattery(
                node_id=MQTT_TOPIC,
                unique_id=MQTT_TOPIC + "_battery",
                name="Batterie",
                state_topic=MQTT_TOPIC + "/values",
                device=device,
                availability=haAvailability,
                value_template="{{ value_json.battery }}"
            ),
            HASensorPower(
                node_id=MQTT_TOPIC,
                unique_id=MQTT_TOPIC + "_pv1_power",
                name="Photovoltaik 1 Leistung",
                state_topic=MQTT_TOPIC + "/values",
                device=device,
                availability=haAvailability,
                icon="mdi:solar-power",
                value_template="{{ value_json.pv1 }}"
            ),
            HASensorPower(
                node_id=MQTT_TOPIC,
                unique_id=MQTT_TOPIC + "_pv2_power",
                name="Photovoltaik 2 Leistung",
                state_topic=MQTT_TOPIC + "/values",
                device=device,
                availability=haAvailability,
                icon="mdi:solar-power",
                value_template="{{ value_json.pv2 }}"
            ),
            HASensorPower(
                node_id=MQTT_TOPIC,
                unique_id=MQTT_TOPIC + "_demand_grid_power",
                name="Entnahme vom Netz Leistung",
                state_topic=MQTT_TOPIC + "/values",
                device=device,
                availability=haAvailability,
                value_template="{{ value_json.demandgrid }}"
            ),
            HASensorPower(
                node_id=MQTT_TOPIC,
                unique_id=MQTT_TOPIC + "_feedin_grid_power",
                name="Einspeisung ins Netz Leistung",
                state_topic=MQTT_TOPIC + "/values",
                device=device,
                availability=haAvailability,
                value_template="{{ value_json.feedingrid }}"
            ),
            HASensorPower(
                node_id=MQTT_TOPIC,
                unique_id=MQTT_TOPIC + "_consumption_power",
                name="Hausverbrauch Leistung",
                state_topic=MQTT_TOPIC + "/values",
                device=device,
                availability=haAvailability,
                value_template="{{ value_json.consumption }}"
            ),
            HASensorPower(
                node_id=MQTT_TOPIC,
                unique_id=MQTT_TOPIC + "_demand_battery_power",
                name="Entnahme aus Batterie Leistung",
                state_topic=MQTT_TOPIC + "/values",
                device=device,
                availability=haAvailability,
                value_template="{{ value_json.demandbattery }}"
            ),
            HASensorPower(
                node_id=MQTT_TOPIC,
                unique_id=MQTT_TOPIC + "_feedin_battery_power",
                name="Einspeisung in Batterie Leistung",
                state_topic=MQTT_TOPIC + "/values",
                device=device,
                availability=haAvailability,
                value_template="{{ value_json.feedinbattery }}"
            ),
            HASensorTemperature(
                node_id=MQTT_TOPIC,
                unique_id=MQTT_TOPIC + "_temperature",
                name="Temperatur",
                state_topic=MQTT_TOPIC + "/values",
                device=device,
                availability=haAvailability,
                value_template="{{ value_json.temperature }}"
            ),
            HABinarySensor(
                node_id=MQTT_TOPIC,
                unique_id=MQTT_TOPIC + "_error",
                name="Fehler",
                state_topic=MQTT_TOPIC + "/errors",
                device=device,
                availability=haAvailability,
                device_class=HADeviceClassBinarySensor.PROBLEM,
                value_template="{{ value_json.state }}"
            ),
            HASensor(
                node_id=MQTT_TOPIC,
                unique_id=MQTT_TOPIC + "_errorcode",
                name="Fehlercode",
                state_topic=MQTT_TOPIC + "/errors",
                device=device,
                availability=haAvailability,
                value_template="{{ value_json.code }}"
            ),
            HASensor(
                node_id=MQTT_TOPIC,
                unique_id=MQTT_TOPIC + "_errorcategory",
                name="Fehlerkategorie",
                state_topic=MQTT_TOPIC + "/errors",
                device=device,
                availability=haAvailability,
                value_template="{{ value_json.category }}"
            ),
            HASensor(
                node_id=MQTT_TOPIC,
                unique_id=MQTT_TOPIC + "_errortitle",
                name="Fehlertitel",
                state_topic=MQTT_TOPIC + "/errors",
                device=device,
                availability=haAvailability,
                value_template="{{ value_json.title }}"
            ),
            HASensor(
                node_id=MQTT_TOPIC,
                unique_id=MQTT_TOPIC + "_erroraction",
                name="Fehleraktion",
                state_topic=MQTT_TOPIC + "/errors",
                device=device,
                availability=haAvailability,
                value_template="{{ value_json.action }}"
            )
        ]

        for sensor in sensors:
            sensor.publish(mqttclient)

def pushMqttStats(mqttclient, logdate, battery, pv1, pv2, demandgrid, feedingrid, consumption, temp, feedinbattery, demandbattery, err):  
    data = {}
    data["date"] = logdate
    data["battery"] = battery

    data["pv"] = round((pv1 + pv2) * KWH_PER_MINUTE_TO_WATTS, 2)
    data["pv1"] = round(pv1 * KWH_PER_MINUTE_TO_WATTS, 2)
    data["pv2"] = round(pv2 * KWH_PER_MINUTE_TO_WATTS, 2)
    data["demandgrid"] = round(demandgrid * KWH_PER_MINUTE_TO_WATTS, 2)
    data["feedingrid"] = round(feedingrid * KWH_PER_MINUTE_TO_WATTS, 2)
    data["consumption"] = round(consumption * KWH_PER_MINUTE_TO_WATTS, 2)
    data["feedinbattery"] = round(feedinbattery * KWH_PER_MINUTE_TO_WATTS, 2)
    data["demandbattery"] = round(demandbattery * KWH_PER_MINUTE_TO_WATTS, 2)

    data["temperature"] = round(temp, 1)
    
    mqttclient.publish(MQTT_TOPIC + "/values", json.dumps(data), qos=MQTT_QOS)
    mqttclient.publish(MQTT_TOPIC + "/errors", json.dumps(err), qos=MQTT_QOS)

def mqttOnConnect(client, userdata, flags, reason_code, properties):
    if reason_code == 0:
        logging.info('MQTT connected')
        client.connected_flag = True
        pushMqttConfig(client, HADEVICE)
    else:
        logging.warning("MQTT connection rejected: %s", reason_code)

def mqttOnConnectFail(client, userdata):
    logging.warning("MQTT connection attempt failed; will retry")
    
def mqttOnDisconnect(client, userdata, flags, reason_code, properties):
    logging.info("MQTT disconnected")
    client.connected_flag = False

def signalHandler(signal_number, frame):
    global loopEnabled
    loopEnabled = False
    raise SystemExit(0)

def parseArguments():
    global LOG_LEVEL
    global ESS_HOST
    global DATABASE_SYSTEM
    global DATABASE_HOST
    global DATABASE_PORT
    global DATABASE_USER
    global DATABASE_PASS
    global DATABASE_NAME
    global MQTT_ENABLED
    global MQTT_CLIENT_IDENTIFIER
    global MQTT_TOPIC
    global MQTT_BROKER_ADDRESS
    global MQTT_PORT
    global MQTT_QOS
    global MQTT_USER
    global MQTT_PASS

    parser = argparse.ArgumentParser(
            description="Reads stats from Samsung/Hansol AIO ESS 5.5 web inteface and push to Database and/or MQTT", 
            epilog="Report bugs, comments or improvements to https://github.com/Xembalo/hansol-aio-dashboard",
            usage="%(prog)s [options]")
    group = parser.add_argument_group('Reqired')         
    group.add_argument("--ess_host", help="Host or IP of your Samsung/Hansol AIO ESS (e.g. \"192.168.1.25\")", required=True)

    group = parser.add_argument_group('Database')
    group.add_argument("--database_system", default="", help="Database backend (mariadb/mysql or postgres; empty disables database logging)")
    group.add_argument("--database_host",     help="Host or IP of your database", metavar='host/ip')
    group.add_argument("--database_port",     type=int, help="Database port (default: 3306 for MariaDB, 5432 for PostgreSQL)", metavar='port')
    group.add_argument("--database_user",     help="Database username", metavar='username')
    group.add_argument("--database_pass",     help="Database password", metavar='password')
    group.add_argument("--database_name",     help="Database name", metavar='database')

    group = parser.add_argument_group('MQTT')  
    group.add_argument("--mqtt_enabled",           default=False, help="Enable publish stats to MQTT", action="store_true")
    group.add_argument("--mqtt_client_identifier", help="MQTT client identifier", metavar='identifier')
    group.add_argument("--mqtt_topic",             help="Topic for stats, like demand, feed-in or battery level", metavar='topic')
    group.add_argument("--mqtt_host",              help="Host or IP of your mqtt broker (e.g. localhost)", metavar='host/ip')
    group.add_argument("--mqtt_port",              type=int, default=1883, help="port of your mqtt broker (default: %(default)s)", metavar='port')
    group.add_argument("--mqtt_user",              help="Username for your mqtt broker", metavar='username')
    group.add_argument("--mqtt_pass",              help="Password for your mqtt broker", metavar='password')
    group.add_argument("--mqtt_qos",               type=int, choices=[0, 1], default=0, help="QoS of your messages [0/1]", metavar='qos-level')

    parser.add_argument("--log_level", choices=["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"], default=LOG_LEVEL,
                        help="Logging level (default: %(default)s)")
   
    args = parser.parse_args()

    LOG_LEVEL                   = args.log_level
    ESS_HOST                    = args.ess_host
    DATABASE_SYSTEM             = args.database_system.strip().lower()
    DATABASE_HOST               = args.database_host
    DATABASE_PORT               = args.database_port
    DATABASE_USER               = args.database_user
    DATABASE_PASS               = args.database_pass
    DATABASE_NAME               = args.database_name
    MQTT_ENABLED                = args.mqtt_enabled
    MQTT_CLIENT_IDENTIFIER      = args.mqtt_client_identifier
    MQTT_TOPIC                  = args.mqtt_topic
    MQTT_BROKER_ADDRESS         = args.mqtt_host
    MQTT_PORT                   = args.mqtt_port
    MQTT_USER                   = args.mqtt_user
    MQTT_PASS                   = args.mqtt_pass
    MQTT_QOS                    = args.mqtt_qos

    if DATABASE_PORT is None:
        if DATABASE_SYSTEM in ("mariadb", "mysql"):
            DATABASE_PORT = 3306
        elif DATABASE_SYSTEM == "postgres":
            DATABASE_PORT = 5432
        else:
            DATABASE_PORT = None

def main():
    parseArguments()

    os.makedirs(LOG_DIR, exist_ok=True)
    logging.basicConfig(
        handlers=[
            logging.FileHandler(LOG_FILE_NAME, encoding='utf-8'),
            logging.StreamHandler(sys.stdout),
        ],
        level=getattr(logging, LOG_LEVEL),
        format='%(asctime)s %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S',
    )
    logging.info('Script started')

    db = Database(
        database_system=DATABASE_SYSTEM,
        database_config={
            "host": DATABASE_HOST,
            "port": DATABASE_PORT,
            "user": DATABASE_USER,
            "password": DATABASE_PASS,
            "database": DATABASE_NAME
        },
    )

    if not db.enabled and not MQTT_ENABLED:
        print('DB and MQTT disabled, nothing to do for me')
        sys.exit()

    #create new session
    session = requests.Session()

    #Stop the process cleanly for terminal interrupts and Docker shutdowns.
    signal.signal(signal.SIGINT, signalHandler)
    signal.signal(signal.SIGTERM, signalHandler)

    client = None
    mqtt_loop_started = False

    try:
        if MQTT_ENABLED:
            logging.info("MQTT enabled, try to connect to broker")

            mqtt.Client.connected_flag = False
            mqtt.Client.sent_configuration_flag = False

            client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, MQTT_CLIENT_IDENTIFIER)
            client.on_connect = mqttOnConnect
            client.on_connect_fail = mqttOnConnectFail
            client.on_disconnect = mqttOnDisconnect

            if MQTT_USER != "":
                client.username_pw_set(username=MQTT_USER,password=MQTT_PASS)

            client.will_set(MQTT_TOPIC + "/state","offline",MQTT_QOS,retain=True)

            #read device info, only if MQTT is enabled
            readDeviceInfo(session)

            client.reconnect_delay_set(min_delay=1, max_delay=60)
            client.connect_async(MQTT_BROKER_ADDRESS, MQTT_PORT)
            logging.info("Starting MQTT background loop; connecting to broker")
            mqtt_loop_started = True
            client.loop_start()

        while loopEnabled:
            logging.info("main loop")

            #log the current time
            now = time.strftime("%Y-%m-%d %H:%M")

            #calc only if useful
            if db.enabled or MQTT_ENABLED:
                batteryavg, pv1avg, pv2avg, demandavg, feedingridavg, consumptiongridavg, tempavg, feedinbatteryavg, demandbatteryavg, err = calcStats(session)

            db.insert(now, batteryavg, pv1avg, pv2avg, demandavg, feedingridavg, consumptiongridavg, tempavg)

            #push to mqtt and quits connection
            if MQTT_ENABLED and client.connected_flag:
                pushMqttStats(client, now, batteryavg, pv1avg, pv2avg, demandavg, feedingridavg, consumptiongridavg, tempavg, feedinbatteryavg, demandbatteryavg, err)

            #wait another 30 seconds
            time.sleep(30.0 - time.time() % 30.0)
    finally:
        if client is not None and mqtt_loop_started:
            try:
                if client.is_connected():
                    offline_message = client.publish(
                        MQTT_TOPIC + "/state",
                        "offline",
                        qos=MQTT_QOS,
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
                    client.disconnect()
                finally:
                    client.loop_stop()

if __name__ == "__main__":
   main()

