import importlib.util
import json
from pathlib import Path
import sys
import tempfile
from types import ModuleType
import unittest


ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location('fan_control', ROOT / 'scripts/fan_control.py')
fan = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(fan)


class FakeBackend:
    def __init__(self, requires_refresh=False, fail=False):
        self.requires_refresh = requires_refresh
        self.fail = fail
        self.states = []

    def set_enabled(self, enabled):
        if self.fail:
            raise OSError('backend unavailable')
        self.states.append(enabled)

    def close(self):
        pass


class FanSettingsTests(unittest.TestCase):
    def test_settings_are_strict_and_default_to_automatic(self):
        self.assertEqual(fan.validate_settings({'always_on': True, 'threshold_c': 40}),
                         {'always_on': True, 'threshold_c': 40})
        for value in ({'always_on': 1, 'threshold_c': 75},
                      {'always_on': False, 'threshold_c': True},
                      {'always_on': False, 'threshold_c': 39},
                      {'always_on': False, 'threshold_c': 86}):
            with self.subTest(value=value), self.assertRaises(ValueError):
                fan.validate_settings(value)
        with tempfile.TemporaryDirectory() as temporary:
            self.assertEqual(fan.read_settings(Path(temporary) / 'missing.json'),
                             {'always_on': False, 'threshold_c': 75})

    def test_legacy_settings_are_read_when_the_common_file_is_missing(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            legacy = root / 'unoq-fan.json'
            legacy.write_text(json.dumps({'always_on': True, 'threshold_c': 67}))
            common = root / 'fan.json'
            original_common = fan.DEFAULT_SETTINGS_PATH
            original = fan.LEGACY_SETTINGS_PATHS
            fan.DEFAULT_SETTINGS_PATH = common
            fan.LEGACY_SETTINGS_PATHS = (legacy,)
            try:
                self.assertEqual(fan.read_settings(),
                                 {'always_on': True, 'threshold_c': 67})
            finally:
                fan.DEFAULT_SETTINGS_PATH = original_common
                fan.LEGACY_SETTINGS_PATHS = original


class FanPolicyTests(unittest.TestCase):
    def test_hysteresis_uses_ten_degrees_after_start(self):
        self.assertFalse(fan.automatic_state(75_000, 75, False))
        self.assertTrue(fan.automatic_state(75_001, 75, False))
        self.assertTrue(fan.automatic_state(65_001, 75, True))
        self.assertFalse(fan.automatic_state(65_000, 75, True))

    def test_temperature_uses_only_configured_zones_and_the_hottest_value(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            for index, (name, value) in enumerate((
                    ('soc-thermal', 66_250),
                    ('gpu-thermal', 63_888),
                    ('cpuss-0', 91_000),
                    ('battery', 20_000))):
                zone = root / ('thermal_zone%d' % index)
                zone.mkdir()
                (zone / 'type').write_text(name + '\n')
                (zone / 'temp').write_text(str(value) + '\n')
            self.assertEqual(fan.thermal_temperature(
                ('soc-thermal', 'gpu-thermal'), root), 66_250)
            self.assertEqual(fan.thermal_temperature(('cpuss',), root), 91_000)
            with self.assertRaisesRegex(ValueError, '未找到'):
                fan.thermal_temperature(('cpu-thermal',), root)

    def test_configuration_validates_both_backends(self):
        gpio = fan.validate_configuration({
            'backend': 'gpio',
            'thermal_types': ['soc-thermal'],
            'gpio': {'chip': '/dev/gpiochip1', 'line': 5, 'active_high': True},
        })
        self.assertEqual(gpio['gpio']['line'], 5)
        self.assertEqual(gpio['settings'], fan.DEFAULT_SETTINGS_PATH)
        unoq = fan.validate_configuration({
            'backend': 'unoq',
            'thermal_types': ['cpuss'],
            'router': '/run/arduino-router.sock',
        })
        self.assertEqual(unoq['backend'], 'unoq')
        with self.assertRaises(ValueError):
            fan.validate_configuration({
                'backend': 'gpio',
                'thermal_types': ['soc-thermal'],
                'gpio': {'chip': '/dev/gpiochip1', 'line': True},
            })


class FanControllerTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        self.settings = self.root / 'fan.json'
        self.thermal = self.root / 'thermal'
        self.thermal.mkdir()
        self.zone = self.thermal / 'thermal_zone0'
        self.zone.mkdir()
        (self.zone / 'type').write_text('soc-thermal\n')
        self.write_temperature(50_000)
        self.write_settings(False, 75)

    def tearDown(self):
        self.temporary.cleanup()

    def write_temperature(self, value):
        (self.zone / 'temp').write_text(str(value) + '\n')

    def write_settings(self, always_on, threshold_c):
        self.settings.write_text(json.dumps({
            'always_on': always_on,
            'threshold_c': threshold_c,
        }))

    def controller(self, backend):
        return fan.FanController(backend, self.settings, ('soc-thermal',),
                                 thermal_root=self.thermal, sleep=lambda _: None)

    def test_cool_fan_stays_off_and_hot_fan_turns_on(self):
        backend = FakeBackend()
        controller = self.controller(backend)
        controller.update()
        self.assertEqual(backend.states, [False])
        self.write_temperature(75_001)
        controller.update()
        self.assertEqual(backend.states, [False, True])

    def test_sensor_failure_is_fail_safe_on_and_recovers(self):
        backend = FakeBackend()
        controller = self.controller(backend)
        controller.update()
        (self.zone / 'type').write_text('gpu-thermal\n')
        controller.update()
        self.assertEqual(backend.states, [False, True])
        (self.zone / 'type').write_text('soc-thermal\n')
        self.write_temperature(50_000)
        controller.update()
        self.assertEqual(backend.states, [False, True, False])

    def test_router_backend_renews_the_on_lease_but_not_the_off_state(self):
        backend = FakeBackend(requires_refresh=True)
        controller = self.controller(backend)
        controller.update()
        controller.update()
        self.assertEqual(backend.states, [False])
        self.write_temperature(80_000)
        controller.update()
        controller.update()
        self.assertEqual(backend.states, [False, True, True])

    def test_backend_failure_is_retried(self):
        backend = FakeBackend(fail=True)
        controller = self.controller(backend)
        first = controller.update()
        self.assertIsNone(first['delivered'])
        backend.fail = False
        controller.update()
        self.assertEqual(backend.states, [False])


class UnoqBackendTests(unittest.TestCase):
    def test_router_backend_sends_the_same_boolean_contract(self):
        calls = []

        class Router:
            def __init__(self, path=None, timeout=.1):
                calls.append(('connect', path, timeout))

            def __enter__(self):
                return self

            def __exit__(self, *_):
                pass

            def call(self, method, enabled):
                calls.append((method, enabled))
                return enabled

        module = ModuleType('unoq_io')
        module.Router = Router
        previous = sys.modules.get('unoq_io')
        sys.modules['unoq_io'] = module
        try:
            backend = fan.UnoqBackend(router='/run/arduino-router.sock')
            backend.set_enabled(False)
            backend.set_enabled(True)
        finally:
            if previous is None:
                sys.modules.pop('unoq_io', None)
            else:
                sys.modules['unoq_io'] = previous
        self.assertEqual(calls, [
            ('connect', '/run/arduino-router.sock', .3),
            ('fan', True),
            ('connect', '/run/arduino-router.sock', .3),
            ('fan', False),
            ('connect', '/run/arduino-router.sock', .3),
            ('fan', True),
        ])


class FanDeploymentTests(unittest.TestCase):
    def test_checked_in_hardware_configurations_are_valid(self):
        rk3566 = fan.load_configuration(ROOT / 'deploy/fan/rk3566-exp-v1.1.json')
        self.assertEqual(rk3566['backend'], 'gpio')
        self.assertEqual(rk3566['gpio'], {
            'chip': '/dev/gpiochip2',
            'line': 19,
            'active_high': True,
        })
        self.assertIn('soc-thermal', rk3566['thermal_types'])
        rework = fan.load_configuration(ROOT / 'deploy/fan/rk3566-exp-v1.1-pin12.json')
        self.assertEqual(rework['backend'], 'gpio')
        self.assertEqual(rework['gpio'], {
            'chip': '/dev/gpiochip0',
            'line': 18,
            'active_high': True,
        })
        unoq = fan.load_configuration(ROOT / 'deploy/fan/unoq-exp-b.json')
        self.assertEqual(unoq['backend'], 'unoq')
        self.assertEqual(unoq['thermal_types'], ('cpuss',))

    def test_units_use_the_shared_controller_and_require_hardware_marker(self):
        for name in ('wonderduck-fan-rk3566.service', 'wonderduck-fan-unoq.service'):
            unit = (ROOT / 'deploy/fan' / name).read_text(encoding='utf-8')
            self.assertIn('scripts/fan_control.py', unit)
            self.assertIn('ConditionPathExists=/etc/robot/fan-control.json', unit)
