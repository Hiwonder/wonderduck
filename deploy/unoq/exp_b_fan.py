"""Manage the EXP B fan from the hottest CPU thermal zone."""

import json
import logging
from pathlib import Path
import time

SETTINGS_PATH = Path("/etc/robot/studio-data/unoq-fan.json")
DEFAULT_THRESHOLD_C = 75
MIN_THRESHOLD_C = 40
MAX_THRESHOLD_C = 85
HYSTERESIS_C = 10


def validate_settings(settings):
    always_on = settings.get("always_on")
    threshold_c = settings.get("threshold_c")
    if type(always_on) is not bool:
        raise ValueError("风扇设置无效")
    if type(threshold_c) is not int or not MIN_THRESHOLD_C <= threshold_c <= MAX_THRESHOLD_C:
        raise ValueError("风扇启动温度须为 40–85 °C 的整数")
    return dict(always_on=always_on, threshold_c=threshold_c)


def read_settings():
    try:
        settings = json.loads(SETTINGS_PATH.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return dict(always_on=False, threshold_c=DEFAULT_THRESHOLD_C)
    if not isinstance(settings, dict):
        raise ValueError("风扇设置无效")
    return validate_settings(settings)


def automatic_state(temperature, threshold_c, enabled):
    cutoff_c = threshold_c - HYSTERESIS_C if enabled else threshold_c
    return temperature > cutoff_c * 1000


def cpu_temperature():
    zones = Path("/sys/class/thermal").glob("thermal_zone*")
    temperatures = [
        int((zone / "temp").read_text())
        for zone in zones
        if (zone / "type").read_text().strip().startswith("cpuss")
    ]
    if not temperatures:
        raise ValueError("No CPU thermal zones")
    return max(temperatures)


def main():
    from unoq_io import Router

    logging.basicConfig(level=logging.INFO, format="%(message)s")
    automatic_enabled = False
    previous_error = None
    delivered = None
    while True:
        try:
            settings = read_settings()
            temperature = cpu_temperature()
            automatic_enabled = automatic_state(temperature, settings["threshold_c"], automatic_enabled)
            enabled = settings["always_on"] or automatic_enabled
            previous_error = None
        except (OSError, ValueError) as error:
            if str(error) != previous_error:
                logging.warning("Cannot read fan settings or CPU temperature. Keeping fan on: %s", error)
                previous_error = str(error)
            enabled = True
        if not enabled or delivered != enabled:
            try:
                with Router(timeout=.3) as router:
                    if router.call("fan", enabled) is not enabled:
                        raise OSError("Unexpected fan state from STM32")
                if delivered != enabled:
                    logging.info("Fan %s", "on" if enabled else "off")
                delivered = enabled
            except OSError as error:
                logging.warning("Fan state unconfirmed. STM32 will turn it on: %s", error)
                delivered = None
        time.sleep(2)


if __name__ == "__main__":
    main()
