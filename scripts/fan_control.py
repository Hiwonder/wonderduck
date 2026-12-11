#!/usr/bin/env python3
"""Thermal fan control shared by RK3566 GPIO and UNO Q MCU backends."""

from __future__ import annotations

import argparse
import json
import logging
import os
from pathlib import Path
import re
import time


DEFAULT_CONFIG_PATH = Path('/etc/robot/fan-control.json')
DEVICE_VERSION_PATH = Path('/etc/robot/device-version.json')
DEFAULT_SETTINGS_PATH = Path('/etc/robot/studio-data/fan.json')
LEGACY_SETTINGS_PATHS = (
    Path('/etc/robot/unoq-fan.json'),
    Path('/etc/robot/studio-data/unoq-fan.json'),
)
DEFAULT_THRESHOLD_C = 75
MIN_THRESHOLD_C = 40
MAX_THRESHOLD_C = 85
HYSTERESIS_C = 10
DEFAULT_POLL_SECONDS = 2.0
MAX_JSON_BYTES = 64 * 1024


def _read_json(path):
    with Path(path).open('rb') as stream:
        data = stream.read(MAX_JSON_BYTES + 1)
    if len(data) > MAX_JSON_BYTES:
        raise ValueError('JSON 文件过大')
    return json.loads(data)


def validate_configuration(data):
    if not isinstance(data, dict):
        raise ValueError('风扇硬件配置格式无效')
    allowed = {'backend', 'settings', 'thermal_types', 'poll_seconds', 'gpio', 'router', 'consumer'}
    if set(data) - allowed:
        raise ValueError('风扇硬件配置包含未知字段')

    backend = data.get('backend')
    if backend not in ('gpio', 'unoq'):
        raise ValueError('风扇后端须为 gpio 或 unoq')

    settings = data.get('settings', str(DEFAULT_SETTINGS_PATH))
    if not isinstance(settings, str) or not settings.startswith('/'):
        raise ValueError('风扇设置文件须为绝对路径')

    thermal_types = data.get('thermal_types')
    if (not isinstance(thermal_types, list) or not 1 <= len(thermal_types) <= 16
            or any(not isinstance(value, str) or not value or len(value) > 64
                   for value in thermal_types)):
        raise ValueError('风扇热区类型无效')

    poll_seconds = data.get('poll_seconds', DEFAULT_POLL_SECONDS)
    if type(poll_seconds) not in (int, float) or not .25 <= poll_seconds <= 60:
        raise ValueError('风扇轮询周期须为 0.25–60 秒')

    consumer = data.get('consumer', 'wonderduck-fan')
    if not isinstance(consumer, str) or not consumer or len(consumer) > 64:
        raise ValueError('风扇 GPIO consumer 无效')

    normalized = {
        'backend': backend,
        'settings': Path(settings),
        'thermal_types': tuple(thermal_types),
        'poll_seconds': float(poll_seconds),
        'consumer': consumer,
    }

    if backend == 'gpio':
        gpio = data.get('gpio')
        if not isinstance(gpio, dict) or set(gpio) - {'chip', 'line', 'active_high'}:
            raise ValueError('风扇 GPIO 配置无效')
        chip = gpio.get('chip')
        line = gpio.get('line')
        active_high = gpio.get('active_high', True)
        if not isinstance(chip, str) or not chip:
            raise ValueError('风扇 GPIO 芯片无效')
        if type(line) is not int or not 0 <= line <= 1023:
            raise ValueError('风扇 GPIO 线号无效')
        if type(active_high) is not bool:
            raise ValueError('风扇 GPIO 极性无效')
        normalized['gpio'] = {
            'chip': chip,
            'line': line,
            'active_high': active_high,
        }
    else:
        router = data.get('router')
        if router is not None and (not isinstance(router, str) or not router):
            raise ValueError('UNO Q Router 路径无效')
        normalized['router'] = router

    return normalized


def load_configuration(path=DEFAULT_CONFIG_PATH):
    try:
        return validate_configuration(_read_json(path))
    except FileNotFoundError as error:
        raise ValueError('缺少风扇硬件配置：' + str(path)) from error
    except (OSError, UnicodeError, json.JSONDecodeError) as error:
        raise ValueError('无法读取风扇硬件配置：' + str(path)) from error


def hardware_supported(backend, device_version_path=DEVICE_VERSION_PATH):
    if backend == 'unoq':
        return True
    try:
        device = _read_json(device_version_path)
    except (OSError, UnicodeError, ValueError):
        return False
    version = device.get('hardware_version') if isinstance(device, dict) else None
    return isinstance(version, str) and re.fullmatch(r'1\.(0|[1-9][0-9]*)\.1', version) is not None


def supported_configuration(path=DEFAULT_CONFIG_PATH, device_version_path=DEVICE_VERSION_PATH):
    try:
        config = load_configuration(path)
    except ValueError:
        return None
    return config if hardware_supported(config['backend'], device_version_path) else None


def validate_settings(settings):
    if not isinstance(settings, dict):
        raise ValueError('风扇设置无效')
    always_on = settings.get('always_on')
    threshold_c = settings.get('threshold_c')
    if type(always_on) is not bool:
        raise ValueError('风扇设置无效')
    if type(threshold_c) is not int or not MIN_THRESHOLD_C <= threshold_c <= MAX_THRESHOLD_C:
        raise ValueError('风扇启动温度须为 40–85 °C 的整数')
    return dict(always_on=always_on, threshold_c=threshold_c)


def read_settings(path=None):
    path = Path(DEFAULT_SETTINGS_PATH if path is None else path)
    candidates = (path, *LEGACY_SETTINGS_PATHS) if path == DEFAULT_SETTINGS_PATH else (path,)
    for candidate in candidates:
        try:
            data = _read_json(candidate)
        except FileNotFoundError:
            continue
        except (OSError, UnicodeError, json.JSONDecodeError) as error:
            raise ValueError('无法读取风扇设置') from error
        return validate_settings(data)
    return dict(always_on=False, threshold_c=DEFAULT_THRESHOLD_C)


def automatic_state(temperature, threshold_c, enabled):
    cutoff_c = threshold_c - HYSTERESIS_C if enabled else threshold_c
    return temperature > cutoff_c * 1000


def thermal_temperature(thermal_types, root=Path('/sys/class/thermal')):
    temperatures = []
    for zone in sorted(Path(root).glob('thermal_zone*')):
        try:
            zone_type = (zone / 'type').read_text(encoding='utf-8').strip()
            if not any(zone_type == wanted or zone_type.startswith(wanted + '-')
                       for wanted in thermal_types):
                continue
            temperatures.append(int((zone / 'temp').read_text(encoding='utf-8').strip()))
        except (OSError, ValueError):
            continue
    if not temperatures:
        raise ValueError('未找到可用的风扇温区：' + ', '.join(thermal_types))
    return max(temperatures)


class GpioBackend:
    """Active-high low-side fan switch on a Linux GPIO character device."""

    requires_refresh = False

    def __init__(self, chip, line, active_high=True, consumer='wonderduck-fan'):
        import gpiod

        self._gpiod = gpiod
        self._chip = gpiod.Chip(str(chip))
        self._line = None
        self._active_high = active_high
        self.enabled = None
        try:
            self._line = self._chip.get_line(line)
            initial = 1 if active_high else 0
            try:
                self._line.request(consumer, gpiod.LINE_REQ_DIR_OUT, default_vals=[initial])
            except TypeError:
                self._line.request(consumer, gpiod.LINE_REQ_DIR_OUT)
            self.set_enabled(True)
        except BaseException:
            self.close()
            raise

    def set_enabled(self, enabled):
        physical = 1 if enabled == self._active_high else 0
        self._line.set_value(physical)
        actual = self._line.get_value()
        if bool(actual) != bool(physical):
            raise OSError('风扇 GPIO 回读不一致')
        self.enabled = enabled

    def close(self):
        if self._line is not None:
            try:
                if self._line.is_requested():
                    self._line.release()
            except BaseException:
                pass
            self._line = None
        if self._chip is not None:
            try:
                self._chip.close()
            except BaseException:
                pass
            self._chip = None


class UnoqBackend:
    """Fan switch exposed by the UNO Q STM32 RouterBridge firmware."""

    requires_refresh = True

    def __init__(self, router=None, request_timeout=.3):
        from unoq_io import Router

        self._router_type = Router
        self._router = router
        self._request_timeout = request_timeout
        self.enabled = None
        self.set_enabled(True)

    def set_enabled(self, enabled):
        options = dict(timeout=self._request_timeout)
        if self._router:
            options['path'] = self._router
        with self._router_type(**options) as router:
            result = router.call('fan', enabled)
        if result is not enabled:
            raise OSError('UNO Q 固件未确认风扇状态')
        self.enabled = enabled

    def close(self):
        pass


def make_backend(config):
    if config['backend'] == 'gpio':
        return GpioBackend(consumer=config['consumer'], **config['gpio'])
    return UnoqBackend(router=config.get('router'))


class FanController:
    def __init__(self, backend, settings_path, thermal_types,
                 poll_seconds=DEFAULT_POLL_SECONDS,
                 thermal_root=Path('/sys/class/thermal'), sleep=time.sleep):
        self.backend = backend
        self.settings_path = Path(settings_path)
        self.thermal_types = tuple(thermal_types)
        self.poll_seconds = poll_seconds
        self.thermal_root = Path(thermal_root)
        self.sleep = sleep
        self.automatic_enabled = False
        self.delivered = None
        self._input_error = None
        self._backend_error = None

    def _report_input_error(self, error):
        message = str(error)
        if message != self._input_error:
            logging.warning('无法读取风扇设置或温度，保持风扇开启：%s', message)
            self._input_error = message

    def _report_backend_error(self, error):
        message = str(error)
        if message != self._backend_error:
            logging.warning('无法确认风扇状态，将重试：%s', message)
            self._backend_error = message

    def update(self):
        temperature = None
        try:
            settings = read_settings(self.settings_path)
            temperature = thermal_temperature(self.thermal_types, self.thermal_root)
            self.automatic_enabled = automatic_state(
                temperature, settings['threshold_c'], self.automatic_enabled)
            enabled = settings['always_on'] or self.automatic_enabled
            self._input_error = None
        except (OSError, ValueError) as error:
            self._report_input_error(error)
            enabled = True

        refresh = self.backend.requires_refresh and enabled
        if self.delivered != enabled or refresh:
            try:
                self.backend.set_enabled(enabled)
            except OSError as error:
                self._report_backend_error(error)
                self.delivered = None
            else:
                if self.delivered != enabled:
                    if temperature is None:
                        logging.info('风扇%s', '开启' if enabled else '关闭')
                    else:
                        logging.info('风扇%s（%.1f °C）', '开启' if enabled else '关闭',
                                     temperature / 1000)
                self._backend_error = None
                self.delivered = enabled
        return dict(enabled=enabled, temperature=temperature, delivered=self.delivered)

    def run(self, max_updates=None):
        updates = 0
        try:
            while max_updates is None or updates < max_updates:
                self.update()
                updates += 1
                if max_updates is None or updates < max_updates:
                    self.sleep(self.poll_seconds)
        finally:
            self.close()

    def close(self):
        self.backend.close()


def check(config_path):
    config = load_configuration(config_path)
    settings = read_settings(config['settings'])
    try:
        temperature = thermal_temperature(config['thermal_types'])
        temperature_c = temperature / 1000
    except ValueError as error:
        temperature_c = None
        error = str(error)
    else:
        error = None
    print(json.dumps(dict(
        backend=config['backend'],
        settings=settings,
        temperature_c=temperature_c,
        error=error,
        tach_supported=False,
        fan_presence_detectable=False,
    ), ensure_ascii=False))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', type=Path,
                        default=Path(os.environ.get('WONDERDUCK_FAN_CONFIG', DEFAULT_CONFIG_PATH)))
    checks = parser.add_mutually_exclusive_group()
    checks.add_argument('--check', action='store_true', help='打印配置和温度后退出，不驱动风扇')
    checks.add_argument('--check-hardware', action='store_true',
                        help='Check fan configuration and hardware compatibility without driving the fan')
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format='%(message)s')
    if args.check:
        try:
            check(args.config)
        except (OSError, ValueError) as error:
            logging.error('无法检查风扇配置：%s', error)
            return 1
        return 0
    try:
        config = load_configuration(args.config)
        if not hardware_supported(config['backend']):
            logging.error('Fan control is unavailable for this hardware version. RK3566 requires 1.x.1.')
            return 1
        if args.check_hardware:
            return 0
        backend = make_backend(config)
    except (ImportError, OSError, ValueError) as error:
        logging.error('风扇控制器启动失败：%s', error)
        return 1
    FanController(backend, config['settings'], config['thermal_types'],
                  config['poll_seconds']).run()
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
