import importlib.util
from pathlib import Path
import subprocess
import tempfile
import unittest


SPEC = importlib.util.spec_from_file_location('update_source', Path(__file__).resolve().parents[1] / 'update-source.py')
source = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(source)


class SourceUpdateTests(unittest.TestCase):
    def test_only_unmodified_tracked_test_models_can_be_replaced(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            subprocess.run(['git', 'init', '-q', str(root)], check=True)
            fixture = 'robotd/tests/fixtures/feedforward.onnx'
            policy = 'policies/velocity.onnx'
            for name in (fixture, policy):
                (root / name).parent.mkdir(parents=True)
                (root / name).write_bytes(b'original')
            old = ('100644', 'blob', source.output(root, 'hash-object', fixture))
            new = ('100644', 'blob', 'a' * 40)
            source.protect_existing_data(root, {fixture: old}, {fixture: new})
            with self.assertRaises(ValueError):
                source.protect_existing_data(root, {}, {fixture: new})
            with self.assertRaises(ValueError):
                source.protect_existing_data(root, {policy: old}, {policy: new})
            (root / fixture).write_bytes(b'edited on the robot')
            with self.assertRaises(ValueError):
                source.protect_existing_data(root, {fixture: old}, {fixture: new})
