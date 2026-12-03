import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest


SPEC = importlib.util.spec_from_file_location('runtime_release', Path(__file__).resolve().parents[1] / 'runtime_release.py')
runtime = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(runtime)


class StudioBuildTests(unittest.TestCase):
    def test_only_matching_build_files_enter_the_package(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            web = root / 'web'
            web.mkdir()
            files = {}
            for name, data in (('index.html', b'<script src="/main.js"></script>'),
                               ('debug.html', b'<html>debug</html>'),
                               ('main.js', b'current')):
                (web / name).write_bytes(data)
                files[name] = hashlib.sha256(data).hexdigest()
            (web / 'old.js').write_text('obsolete')
            (web / 'save.html').write_text('obsolete popup')
            revision = 'a' * 40
            with self.assertRaisesRegex(ValueError, '构建清单'):
                runtime.copy_studio_web(web, root / 'missing', revision)
            (web / 'studio-build.json').write_text(json.dumps({'studio_revision': revision, 'files': files}))
            with self.assertRaisesRegex(ValueError, '子模块提交'):
                runtime.copy_studio_web(web, root / 'stale', 'b' * 40)
            published = root / 'published'
            runtime.copy_studio_web(web, published, revision)
            self.assertEqual({p.name for p in published.iterdir()}, set(files) | {'studio-build.json'})
            (web / 'main.js').write_text('changed after build')
            with self.assertRaisesRegex(ValueError, '校验失败'):
                runtime.copy_studio_web(web, root / 'mixed', revision)
