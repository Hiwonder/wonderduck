import hashlib
import importlib.util
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from subprocess import CompletedProcess
from unittest.mock import patch


SPEC = importlib.util.spec_from_file_location('record_policy', Path(__file__).resolve().parents[1] / 'record_policy.py')
record = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(record)


class RecordPolicyTests(unittest.TestCase):
    @patch.object(record.os, 'geteuid', return_value=0)
    @patch.object(record.subprocess, 'run', return_value=CompletedProcess([], 1))
    def test_explicit_velstand_with_another_enabled_slot(self, _run, _geteuid):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            model = root / 'selected.onnx'
            model.write_bytes(b'velstand test model')
            config = root / 'robotd.toml'
            config.write_text('[policy]\nvelstand = "old.onnx"\nsitstand = "other.onnx"\n')
            script = str(root / 'robot/scripts/record_policy.py')
            args = [script, '--policy', str(model), '--policy-slot', 'velstand',
                    '--enable-policies', 'velstand,sitstand', '--imu-source', 'id200',
                    '--deployment-like', '--port', '/dev/null', '--robotd', '/bin/true',
                    '--params', str(config), '--name', 'combined.jsonl']
            with patch.object(record, '__file__', script), patch.object(sys, 'argv', args), redirect_stdout(io.StringIO()):
                self.assertEqual(record.main(), 0)
            run = root / 'records/deployment-like/combined'
            receipt = json.loads((run / 'request.json').read_text())
            self.assertEqual(receipt['selected_policy_slot'], 'velstand')
            self.assertEqual(receipt['policy_sha256'], hashlib.sha256(model.read_bytes()).hexdigest())
            self.assertEqual((run / 'params.toml').read_text(),
                             f'[policy]\nvelstand = "{model}"\nsitstand = "other.onnx"\n')
