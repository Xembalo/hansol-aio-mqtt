# Hansol/Samsung AIO MQTT

Hansol AIO MQTT is a Python script for reading out the photovoltaic battery storage from Samsung or Hansol of the All-in-One series. [Hansol AIO photovoltaic devices](https://myess.hansoltechnics.com/prod/prod.do#1). 

The maintenance page integrated there is read out twice a minute and the values determined for the battery level, house consumption, feed-in, grid withdrawal and PV production are made available for HomeAssistant via MQTT. The values can also be written directly to a MariaDB/MySQL/Postgres database.

I generally wrote the script for myself, as I want to evaluate the data over days, weeks and months. At the same time, however, I also wanted to use the energy display in [Home Assistant](https://www.home-assistant.io), so I decided to transfer the values via MQTT.

## Download the Repository

To use the script standalone, select one of the following options to get started:

- Clone the repository: `git clone https://github.com/Xembalo/hansol-aio-mqtt.git`
- [Fork, Clone, or Download on GitHub](https://github.com/Xembalo/hansol-aio-dashboard)

## Preparation and installation

If you want to use all functions, you need the following:

- a Home Assistant installation
- a MariaDB/MySQL or PostgreSQL database
- a MQTT broker, for example [Mosquitto](https://mosquitto.org/)
- a runtime environment with Python3 or Docker, which is available 24/7 in the local network

### Setting up the database

For MariaDB/MySQL, use `setup/init_db_mariadb.sql` to initialize the database and adjust the user name and password in the script.
For PostgreSQL, use `setup/init_db_postgres.sql` the same way.

### Setting up the environment (Python)

The script requires Python3. It is best installed in a `venv`. 

```bash
cd /path/to/dir/hansol-aio-mqtt
python3 -m venv .
source bin/activate
pip install paho-mqtt PyMySQL BeautifulSoup4 requests "psycopg[binary]"
python3 aio-mqtt.py --help
```

The possible call parameters are then displayed.

The script can be integrated into systemd for permanent startup. 

### Setting up the environment (Docker)

Alternatively, the script can also be packaged into a Docker image. For example, I run it on a Synology NAS. The required files are located in the `docker` subfolder and can be created using the following commands if you want to build the container yourself:

```bash
docker build -t username/imagename .
docker push username/imagename
```

Alternatively, you can use [my container](https://hub.docker.com/r/xembalo/hansol-aio-mqtt/) directly, but please note: This was created purely as a hobby project for my own use; I haven't implemented a versioning scheme, and breaking changes may occur at any time.

The script parameters can be specified via environment variables:

```bash
docker container run \
  -v /path/on/host/data:/data \
  -v /path/on/host/log:/log \
  -e ESS_HOST=192.168.1.111 \
  -e DATABASE_SYSTEM=mariadb \
  -e DATABASE_HOST=mariadb.example.local \
  -e DATABASE_USER=qhome \
  -e DATABASE_PASS=secret \
  -e DATABASE_NAME=qhome \
  xembalo/hansol-aio-mqtt
```

Or use Docker Compose to create a new `docker-compose.yml` file on your host based on the following template, and create two subfolders, `data` and `log`.

```yml
name: hansol-aio-mqtt

services:
  hansol-aio-mqtt:
    image: xembalo/hansol-aio-mqtt:latest
    container_name: hansol-aio-mqtt
    restart: unless-stopped
    environment:
      - TZ=Europe/Berlin
      - LOG_LEVEL=ERROR
      - ESS_HOST=192.168.1.111
      - DATABASE_SYSTEM=mariadb
      - DATABASE_HOST=mariadb.example.local
      - DATABASE_PORT=3306
      - DATABASE_NAME=qhome
      - DATABASE_USER=qhome
      - DATABASE_PASS=secret
      - MQTT_ENABLED=1
      - MQTT_CLIENT_IDENTIFIER=hansol-aio
      - MQTT_TOPIC=hansol-aio
      - MQTT_HOST=mosquitto.example.local
      - MQTT_USER=mqtt-user
      - MQTT_PASS=secret
      - MQTT_PORT=1883
      - MQTT_QOS=0

    volumes:
      - ./data:/data
      - ./log:/log
      
    networks:
      - infrastructure 
      - default

networks:
  # in my case: connect to the network with mariadb and mosquitto, depends on your environment
  infrastructure:
    external: true
    name: infrastructure
  default:
```

The container stores missing database inserts in `/data` and his logs in `/log`. Failed database entries will be retried as soon as possible once the connection is reestablished. Mount host directories at those paths to keep the files persistent and accessible outside the container.

| Variable | Description | Example|
|-----------|--------------|----------|
|TZ|Time Zone|Europe/Berlin|
|ESS_HOST|Hostname or IP of you hansol device|192.168.1.111|
|DATABASE_SYSTEM|used Database, keep it empty for no logging<br>Possible values: mariadb / mysql / postgres|mariadb|
|DATABASE_HOST|database hostname or its internal containername|mariadb.example.local|
|DATABASE_PORT|3306 for mariadb, 5432 for postgres|3306|
|DATABASE_USER|database user|qhome|
|DATABASE_PASS|database password|_secret_|
|DATABASE_NAME|database name|qhome|
|MQTT_ENABLED|publish sensor data via MQTT<br>keep it empty or set it to 0 to disable mqtt|1|
|MQTT_CLIENT_IDENTIFIER|how this script identifies at the mqtt broker|hansol-aio|
|MQTT_TOPIC|topic prefix|hansol-aio|
|MQTT_HOST|hostname or its internal containername from mqtt broker|mosquitto.example.local|
|MQTT_USER|username for the MQTT broker|mqtt-user|
|MQTT_PASS|password for the MQTT broker|_secret_|
|MQTT_PORT|port of the mqtt broker|1883|
|MQTT_QOS|QoS of your messages [0/1]|0|
|LOG_LEVEL|DEBUG, INFO, WARNING, ERROR or CRITICAL<br>logs are written to both the log file and Docker's log output|ERROR|

## Integration in Home Assistant

If MQTT integration is already active in Home Assistant, the new device and its sensors will be found directly. Otherwise, the [MQTT integration still needs to be set up](https://www.home-assistant.io/integrations/mqtt).

![Preview of the MQTT view in Home Assistant](docs/ha-device.png)

In order to use the sensors in the energy dashboard, I had to create helper for each sensor:

* Integral sensor
* Name: _Your choise, matches the input sensor_
* Metric prefix: k (kilo)
* Time unit: Hours
* Input Sensor: _one for each, e.g. "Einspeisung in Batterie Leistung"_ 
* Integration method: Trapezoidal rule
* Precision: 1 or 2
* Max sub-interval: _empty_
* Device class: Energy

These new helper-sensors can then be used for the energy dashboard.

![Preview of the energy dashboard in Home Assistant](docs/ha-energy.png)

## Bugs and Issues

Have a bug or an issue or an idea for further statistics? [Open a new issue](https://github.com/Xembalo/hansol-aio-mqtt/issues) here on GitHub.

## About

This project was created by and is maintained by **Sebastian Wienecke**.


-   <https://github.com/Xembalo>

Special thanks to the users from [Photovoltaikforum.com](www.photovoltaikforum.com) in particular but not exclusively to user "fsg4u" for his [bash skript](https://www.photovoltaikforum.com/thread/102631-hat-schon-jemand-erfahrung-mit-dem-samsung-sdi-ess/?postID=1758839#post1758839) to collect the data. 

## Copyright and License

All named trademarks and productnames are the property of their respective owners.

Copyright 2019-2026 Sebastian Wienecke. Code released under the [MIT](https://github.com/Xembalo/hansol-aoi-dashboard/LICENSE) license.