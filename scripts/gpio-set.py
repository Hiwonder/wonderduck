#!/usr/bin/env python3
"""Drive one LubanCat Zero 40-pin GPIO high or low for hardware testing."""

from __future__ import annotations

import argparse
import re
import sys
import time


# Physical 40-pin number -> (Rockchip GPIO name, Linux global GPIO number).
# Pins not listed here are power or ground and must never be driven.
PHYSICAL_PINS = {
    3: ('GPIO1_A0', 32),
    5: ('GPIO1_A1', 33),
    7: ('GPIO1_A2', 34),
    8: ('GPIO2_C5', 85),
    10: ('GPIO2_C6', 86),
    11: ('GPIO1_A3', 35),
    12: ('GPIO0_C2', 18),
    13: ('GPIO1_A4', 36),
    15: ('GPIO1_A5', 37),
    16: ('GPIO2_C3', 83),
    18: ('GPIO2_C4', 84),
    19: ('GPIO4_C3', 147),
    21: ('GPIO4_C5', 149),
    22: ('GPIO1_B2', 42),
    23: ('GPIO4_C2', 146),
    24: ('GPIO4_C6', 150),
    26: ('GPIO1_B3', 43),
    27: ('GPIO3_B4', 108),
    28: ('GPIO3_B3', 107),
    29: ('GPIO1_A7', 39),
    31: ('GPIO1_B0', 40),
    32: ('GPIO3_B6', 110),
    33: ('GPIO3_B1', 105),
    35: ('GPIO3_B2', 106),
    36: ('GPIO3_A5', 101),
    37: ('GPIO1_B1', 41),
    38: ('GPIO3_A6', 102),
    40: ('GPIO3_A7', 103),
}

FIXED_PINS = {
    1: '3.3V',
    2: '5V',
    4: '5V',
    6: 'GND',
    9: 'GND',
    14: 'GND',
    17: '3.3V',
    20: 'GND',
    25: 'GND',
    30: 'GND',
    34: 'GND',
    39: 'GND',
}

GPIO_NAME_PATTERN = re.compile(r'GPIO[0-5]_[A-D][0-7]\Z')
GPIO_GLOBAL_PATTERN = re.compile(r'GPIO([0-9]{1,3})\Z')


def parse_level(value):
    normalized = str(value).strip().lower()
    if normalized in ('1', 'high', 'on'):
        return 1
    if normalized in ('0', 'low', 'off'):
        return 0
    raise ValueError('电平须为 high/on/1 或 low/off/0')


def hardware_for_global(gpio):
    if not 0 <= gpio <= 511:
        raise ValueError('Linux GPIO 编号须为 0–511')
    chip = gpio // 32
    line = gpio % 32
    for physical, (name, mapped) in PHYSICAL_PINS.items():
        if mapped == gpio:
            return physical, name, gpio, chip, line
    return None, None, gpio, chip, line


def resolve_pin(value):
    text = str(value).strip().upper()
    if text.isdigit():
        physical = int(text)
        if physical in FIXED_PINS:
            raise ValueError('物理 {} 脚是 {}，不能作为 GPIO 驱动'.format(
                physical, FIXED_PINS[physical]))
        if physical not in PHYSICAL_PINS:
            raise ValueError('物理脚号须为 1–40')
        name, gpio = PHYSICAL_PINS[physical]
        return hardware_for_global(gpio)

    global_match = GPIO_GLOBAL_PATTERN.fullmatch(text)
    if global_match:
        return hardware_for_global(int(global_match.group(1)))

    if GPIO_NAME_PATTERN.fullmatch(text):
        for physical, (name, gpio) in PHYSICAL_PINS.items():
            if name == text:
                return physical, name, gpio, gpio // 32, gpio % 32
        raise ValueError('该 GPIO 名称不在 40-pin 映射中：' + text)

    raise ValueError('引脚须为物理脚号（1–40）、GPIO 名称（如 GPIO2_C3）或 GPIO83')


def describe(physical, name, gpio, chip, line):
    source = 'physical {}'.format(physical) if physical is not None else 'not on 40-pin header'
    hardware = name or 'unnamed GPIO'
    return '{} {} GPIO{} -> gpiochip{} line{}'.format(source, hardware, gpio, chip, line)


def hold_line(value, level, hold_seconds):
    import gpiod

    physical, name, gpio, chip, line_number = resolve_pin(value)
    chip_path = '/dev/gpiochip{}'.format(chip)
    line = None
    device = None
    try:
        device = gpiod.Chip(chip_path)
        line = device.get_line(line_number)
        try:
            line.request('wonderduck-gpio-test', gpiod.LINE_REQ_DIR_OUT,
                         default_vals=[level])
        except TypeError:
            line.request('wonderduck-gpio-test', gpiod.LINE_REQ_DIR_OUT)
        line.set_value(level)
        print('{} level={} latch={}'.format(
            describe(physical, name, gpio, chip, line_number),
            'HIGH' if level else 'LOW', line.get_value()), flush=True)
        if hold_seconds is None:
            print('保持输出；按 Ctrl-C 拉低并释放', flush=True)
            while True:
                time.sleep(1)
        else:
            print('保持 {:.1f} 秒'.format(hold_seconds), flush=True)
            time.sleep(max(0.0, hold_seconds))
    finally:
        if line is not None:
            try:
                line.set_value(0)
            except BaseException:
                pass
            try:
                if line.is_requested():
                    line.release()
            except BaseException:
                pass
        if device is not None:
            try:
                device.close()
            except BaseException:
                pass


def main(argv=None):
    parser = argparse.ArgumentParser(
        description='Control one LubanCat Zero 40-pin GPIO for hardware testing.',
        epilog='''examples:
  gpio-set.py 16 high
  gpio-set.py 12 low --hold 10
  gpio-set.py GPIO2_C3 high
  gpio-set.py GPIO83 high --hold 30

Without --hold, the line stays high/low until Ctrl-C. It is always driven low
and released on exit. Pins 1, 2, 4, 6, 9, 14, 17, 20, 25, 30, 34 and 39 are
power or ground and are rejected.
''',
        formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('pin', help='physical pin 1–40, GPIO2_C3, or GPIO83')
    parser.add_argument('level', help='high/on/1 or low/off/0')
    parser.add_argument('--hold', type=float, metavar='SECONDS',
                        help='hold for this many seconds; default is until Ctrl-C')
    args = parser.parse_args(argv)
    if args.hold is not None and args.hold < 0:
        parser.error('--hold 不能为负数')
    try:
        level = parse_level(args.level)
        hold_line(args.pin, level, args.hold)
    except (ImportError, OSError, ValueError) as error:
        print('gpio-set: {}'.format(error), file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print('\n已拉低并释放', file=sys.stderr)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
