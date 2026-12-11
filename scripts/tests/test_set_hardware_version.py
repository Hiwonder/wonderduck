import importlib.util
import json
from pathlib import Path
import stat
import tempfile
import unittest


SPEC = importlib.util.spec_from_file_location(
    'set_hardware_version', Path(__file__).resolve().parents[1] / 'set-hardware-version.py')
set_hardware_version = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(set_hardware_version)


class SetHardwareVersionTests(unittest.TestCase):
    def test_version_is_preserved_with_other_device_metadata(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / 'device-version.json'
            path.write_text(json.dumps({
                'hardware_version': '1.0.0',
                'image_version': '1.0.1',
                'device_profile': 'WD-RK3566-1G-SD32G',
                'extra': True,
            }), encoding='utf-8')
            path.chmod(0o640)
            self.assertTrue(set_hardware_version.set_hardware_version(path, '1.0.1'))
            self.assertEqual(json.loads(path.read_text(encoding='utf-8')), {
                'hardware_version': '1.0.1',
                'image_version': '1.0.1',
                'device_profile': 'WD-RK3566-1G-SD32G',
                'extra': True,
            })
            self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o640)
            self.assertFalse(set_hardware_version.set_hardware_version(path, '1.0.1'))

    def test_invalid_versions_are_rejected(self):
        for value in ('1.0', '1.0.1.1', '01.0.1', 'v1.0.1', ''):
            with self.subTest(value=value), self.assertRaises(ValueError):
                set_hardware_version.validate_version(value)


if __name__ == '__main__':
    unittest.main()
