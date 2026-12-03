import importlib.util
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch


VOICE = Path(__file__).resolve().parents[1] / 'voice'


class VoiceConfigTests(unittest.TestCase):
    def test_bundled_config_and_custom_config_resolve_their_own_model_roots(self):
        for layout in ('scripts/voice/assets', 'target/voice-demo'):
            with self.subTest(layout=layout), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                scripts = root / 'scripts/voice'
                scripts.mkdir(parents=True)
                assets = root / layout
                (assets / 'runtime').mkdir(parents=True)
                module = shutil.copy(VOICE / 'rk3566_voice.py', scripts)
                config = scripts / 'rk3566-voice-demo.json'
                shutil.copy(VOICE / config.name, config)
                spec = importlib.util.spec_from_file_location('test_voice', module)
                voice = importlib.util.module_from_spec(spec)
                with patch.dict(sys.modules, numpy=Mock()):
                    spec.loader.exec_module(voice)
                with patch.object(voice, 'load_sherpa') as loader:
                    chosen = voice.test_parser('voice').parse_args([]).config
                    self.assertEqual(chosen, config)
                    self.assertEqual(voice.load_config(chosen, section='kws')[0], assets)
                    loader.assert_called_with(assets, use_rknn=True)
                    custom = root / 'custom.json'
                    custom.write_text(json.dumps({'kws': {'provider': 'cpu'}}))
                    chosen = voice.test_parser('voice').parse_args(['--config', str(custom)]).config
                    self.assertEqual(voice.load_config(chosen, section='kws')[0], custom.parent)
                    loader.assert_called_with(custom.parent, use_rknn=False)
