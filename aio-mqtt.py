#!/usr/bin/env python3

import time
import sys
import argparse
import signal
import logging
import os
 
from database import Database
from calculations import calculate_stats
from ess import ESSClient
from mqtt_client import MqttPublisher

#global Variables
loopEnabled = True
ESS_HOST = ""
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


#Name of log file storage
LOG_DIR = "/log"
LOG_FILE_NAME = os.path.join(LOG_DIR, "aio-mqtt.log")
LOG_LEVEL = "DEBUG"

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

    # Handle terminal interrupts and Docker shutdowns during startup too.
    signal.signal(signal.SIGINT, signalHandler)
    signal.signal(signal.SIGTERM, signalHandler)

    # Setup logging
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

    # Setup database
    db = Database(
        database_system=DATABASE_SYSTEM,
        database_config={
            "host": DATABASE_HOST,
            "port": DATABASE_PORT,
            "user": DATABASE_USER,
            "password": DATABASE_PASS,
            "database": DATABASE_NAME
        }
    )

    # Setup ESS client and read device info
    ess = ESSClient(ESS_HOST)
    device_info = ess.read_device_info()

    # Setup MQTT publisher
    mqtt = MqttPublisher(
        broker_address=MQTT_BROKER_ADDRESS,
        port=MQTT_PORT,
        client_identifier=MQTT_CLIENT_IDENTIFIER,
        topic=MQTT_TOPIC,
        qos=MQTT_QOS,
        user=MQTT_USER,
        password=MQTT_PASS,
        ess_host=ESS_HOST,
        device_info=device_info,
        enabled=MQTT_ENABLED,
    )

    if not db.enabled and not mqtt.enabled:
        print('DB and MQTT disabled, nothing to do for me')
        sys.exit()

    #start the mqtt publisher in a separate thread
    mqtt.start()

    while loopEnabled:
        logging.info("main loop")

        #log the current time
        now = time.strftime("%Y-%m-%d %H:%M")

        #calc only if useful
        if db.enabled or mqtt.enabled:
            first_reading = ess.read_stats(with_errors=True)
            time.sleep(30)
            second_reading = ess.read_stats(with_errors=False)
            
            (
                batteryavg,
                pv1avg,
                pv2avg,
                demandavg,
                feedingridavg,
                consumptiongridavg,
                tempavg,
                feedinbatteryavg,
                demandbatteryavg,
                err,
            ) = calculate_stats(first_reading, second_reading)

        if db.enabled:
            db.insert(now, batteryavg, pv1avg, pv2avg, demandavg, feedingridavg, consumptiongridavg, tempavg)

        #push to mqtt and quits connection
        if mqtt.enabled and mqtt.connected:
            mqtt.publish_stats(
                now,
                batteryavg,
                pv1avg,
                pv2avg,
                demandavg,
                feedingridavg,
                consumptiongridavg,
                tempavg,
                feedinbatteryavg,
                demandbatteryavg,
                err,
            )

        #wait another 30 seconds
        time.sleep(30.0 - time.time() % 30.0)

    if mqtt.enabled and mqtt.connected:
        mqtt.stop()

if __name__ == "__main__":
   main()

