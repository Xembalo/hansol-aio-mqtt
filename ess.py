import logging
import time
from dataclasses import dataclass

import requests
from bs4 import BeautifulSoup

from errorcodes import errorcodes

ESS_REQUEST_TIMEOUT = (3.05, 10)


@dataclass
class DeviceInfo:
    model: str
    version: str
    serial_number: str


def _find_value(soup, caption):
    return soup.find(string=caption).parent.next_sibling.contents[0].strip()


def _find_errors(soup):
    error_string = (
        soup.find(string=" Error Code String ")
        .parent.parent.next_sibling.next_sibling.contents[0].contents[0]
        .strip()
        .strip("|$")
    )
    return list(dict.fromkeys(code.strip() for code in error_string.split("$") if code.strip()))


def _summarize_error_field(values, separator="; "):
    summary = separator.join(values)
    if len(summary) > 255:
        return summary[:252] + "..."
    return summary


class ESSClient:
    def __init__(self, host, session=None):
        self.host = host
        self.session = session or requests.Session()
        self.base_url = f"http://{host}:21710"

    def _get_page(self, path):
        response = self.session.get(
            self.base_url + path,
            timeout=ESS_REQUEST_TIMEOUT,
        )
        response.raise_for_status()
        return response

    def _get_page_with_retries(self, path, description):
        for attempt in range(10):
            try:
                logging.info("Fetching %s attempt %s", description, str(attempt))
                return self._get_page(path)
            except requests.RequestException as error:
                logging.warning("Could not fetch %s: %s", description, error)
                time.sleep(10)
        raise ValueError("myess not reachable")

    def read_device_info(self):
        response = self._get_page_with_retries("/f0", "device info")
        soup = BeautifulSoup(response.text, features="html.parser")
        model = _find_value(soup, "EMS-Model Name")
        version = _find_value(soup, "EMS Version")

        response = self._get_page("/f8")
        soup = BeautifulSoup(response.text, features="html.parser")
        serial_number = _find_value(soup, "S-Number")

        return DeviceInfo(model, version, serial_number)

    def read_stats(self, with_errors):
        response = self._get_page_with_retries("/f8", "stats")
        soup = BeautifulSoup(response.text, features="html.parser")

        battery = float(_find_value(soup, "BT_SOC"))
        pv1 = float(_find_value(soup, "PV_1_P(30s)"))
        pv2 = float(_find_value(soup, "PV_2_P(30s)"))
        grid = float(_find_value(soup, "GRID_P(30s)"))
        temp = float(_find_value(soup, "Temp"))
        load = float(_find_value(soup, "LOAD_P(30s)"))

        if grid >= 0:
            demand = grid
            feedin = 0
        else:
            demand = 0
            feedin = grid * -1

        if not with_errors:
            return battery, pv1, pv2, demand, feedin, load, temp

        errors = []
        for errcode in _find_errors(soup):
            error = errorcodes.get(errcode, {
                "category": "WARNUNG",
                "title": "UNBEKANNTER FEHLER",
                "action": "Unbekannter Fehler",
            })
            errors.append({**error, "code": errcode})

        if errors:
            error_summary = {
                "category": _summarize_error_field(
                    dict.fromkeys(error["category"] for error in errors), ", "
                ),
                "title": _summarize_error_field(error["title"] for error in errors),
                "action": _summarize_error_field(error["action"] for error in errors),
                "code": _summarize_error_field(
                    (error["code"] for error in errors), ", "
                ),
                "state": "ON",
                "errors": errors,
            }
        else:
            error_summary = {
                "category": "",
                "title": "",
                "action": "",
                "code": "",
                "state": "OFF",
                "errors": [],
            }

        return battery, pv1, pv2, demand, feedin, load, temp, error_summary
