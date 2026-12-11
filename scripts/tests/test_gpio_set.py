import importlib.util
from pathlib import Path
import unittest


SPEC = importlib.util.spec_from_file_location(
    'gpio_set', Path(__file__).resolve().parents[1] / 'gpio-set.py')
gpio_set = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(gpio_set)


class GpioSetTests(unittest.TestCase):
    def test_physical_fan_header_and_known_pin_map_to_linux_gpio(self):
        self.assertEqual(gpio_set.resolve_pin('16'),
                         (16, 'GPIO2_C3', 83, 2, 19))
        self.assertEqual(gpio_set.resolve_pin('12'),
                         (12, 'GPIO0_C2', 18, 0, 18))
        self.assertEqual(gpio_set.resolve_pin('GPIO2_C3'),
                         (16, 'GPIO2_C3', 83, 2, 19))
        self.assertEqual(gpio_set.resolve_pin('GPIO83'),
                         (16, 'GPIO2_C3', 83, 2, 19))

    def test_power_and_ground_pins_are_rejected(self):
        for pin in gpio_set.FIXED_PINS:
            with self.subTest(pin=pin), self.assertRaisesRegex(
                    ValueError, '不能作为 GPIO 驱动'):
                gpio_set.resolve_pin(str(pin))

    def test_level_aliases_are_strict(self):
        for value in ('high', 'on', '1', 'HIGH'):
            self.assertEqual(gpio_set.parse_level(value), 1)
        for value in ('low', 'off', '0', 'LOW'):
            self.assertEqual(gpio_set.parse_level(value), 0)
        for value in ('2', 'toggle', ''):
            with self.subTest(value=value), self.assertRaises(ValueError):
                gpio_set.parse_level(value)


if __name__ == '__main__':
    unittest.main()
