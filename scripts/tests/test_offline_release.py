import hashlib
from pathlib import Path
import json
import runpy
import subprocess
import tarfile
import tempfile
import unittest


SCRIPTS = Path(__file__).resolve().parents[1]
RUNTIME = runpy.run_path(str(SCRIPTS / 'runtime_release.py'))
OFFLINE = runpy.run_path(str(SCRIPTS / 'offline_release.py'))


class Runtime:
    def __getattr__(self, name):
        return RUNTIME[name]


def git(repo, *args):
    return subprocess.check_output([
        'git', '-C', str(repo), '-c', 'user.name=Release Test',
        '-c', 'user.email=release@example.test', *args,
    ], text=True).strip()


class OfflineReleaseTests(unittest.TestCase):
    def test_generated_packages_verify_extract_and_import_from_local_bundles(self):
        runtime = Runtime()
        with tempfile.TemporaryDirectory() as folder:
            directory = Path(folder)
            root = directory / 'repo'
            studio = root / 'extensions/wonderduck_studio'
            studio.mkdir(parents=True)
            for repo in (root, studio):
                git(repo, 'init', '--quiet')
                git(repo, 'commit', '--quiet', '--allow-empty', '-m', 'Offline test')
            key = directory / 'private.pem'
            subprocess.run(['openssl', 'genpkey', '-algorithm', 'EC', '-pkeyopt',
                            'ec_paramgen_curve:P-256', '-out', str(key)], check=True)
            public_key = root / runtime.PUBLIC_KEY
            public_key.parent.mkdir(parents=True)
            subprocess.run(['openssl', 'pkey', '-in', str(key), '-pubout', '-out', str(public_key)], check=True)
            output = directory / 'release'
            output.mkdir()
            payload = b'test runtime'
            bundle = output / runtime.ARCHIVE_NAME
            bundle.write_bytes(payload)
            manifest = dict(schema=1, tag='v0.1.6', version='0.1.6', architecture='aarch64',
                            source_revision=git(root, 'rev-parse', 'HEAD'),
                            studio_revision=git(studio, 'rev-parse', 'HEAD'),
                            min_hardware_version='1.0.0', min_image_version='1.0.0',
                            archive=bundle.name, size=len(payload), sha256=hashlib.sha256(payload).hexdigest())
            manifest_path = output / runtime.MANIFEST_NAME
            manifest_path.write_text(json.dumps(manifest))
            subprocess.run(['openssl', 'dgst', '-sha256', '-sign', str(key),
                            '-out', str(output / runtime.SIGNATURE_NAME), str(manifest_path)], check=True)
            OFFLINE['package'](runtime, root, output, key, manifest)
            source = output / OFFLINE['SOURCE_ASSET']
            build = output / OFFLINE['BUILD_ASSET']
            stage = directory / 'staged'
            stage.mkdir()
            self.assertEqual(OFFLINE['verify'](runtime, root, source, build, stage), manifest)
            self.assertEqual((stage / manifest['tag'] / bundle.name).read_bytes(), payload)
            with self.assertRaisesRegex(ValueError, '不包含当前设备平台'):
                OFFLINE['verify'](runtime, root, source, build, expected_platform='UNOQ')
            for file, revision in zip(OFFLINE['BUNDLES'], (manifest['source_revision'], manifest['studio_revision'])):
                empty = directory / (file + '-clone')
                empty.mkdir()
                git(empty, 'init', '--quiet')
                git(empty, 'fetch', '--quiet', '--no-tags', '--', str(stage / file), 'HEAD')
                self.assertEqual(git(empty, 'rev-parse', 'FETCH_HEAD^{commit}'), revision)

            unoq_names = runtime.release_asset_names('UNOQ')
            unoq_payload = b'test UNO Q runtime'
            (output / unoq_names['archive']).write_bytes(unoq_payload)
            unoq_manifest = {**manifest, 'platform': 'UNOQ', 'archive': unoq_names['archive'],
                             'size': len(unoq_payload), 'sha256': hashlib.sha256(unoq_payload).hexdigest()}
            unoq_manifest_path = output / unoq_names['manifest']
            unoq_manifest_path.write_text(json.dumps(unoq_manifest))
            subprocess.run(['openssl', 'dgst', '-sha256', '-sign', str(key),
                            '-out', str(output / unoq_names['signature']), str(unoq_manifest_path)], check=True)
            OFFLINE['package'](runtime, root, output, key, unoq_manifest)
            self.assertEqual(OFFLINE['verify'](runtime, root, source, build,
                                               expected_platform='RK3566'), manifest)
            unoq_stage = directory / 'unoq-staged'
            unoq_stage.mkdir()
            self.assertEqual(OFFLINE['verify'](runtime, root, source, build, unoq_stage,
                                               expected_platform='UNOQ'), unoq_manifest)
            self.assertEqual((unoq_stage / unoq_manifest['tag'] / unoq_names['archive']).read_bytes(),
                             unoq_payload)
            with tarfile.open(build, 'r:') as tar:
                offset = tar.getmember(bundle.name).offset_data
            with build.open('r+b') as stream:
                stream.seek(offset)
                stream.write(b'x')
            with self.assertRaisesRegex(ValueError, 'SHA-256'):
                OFFLINE['verify'](runtime, root, source, build, expected_platform='RK3566')
            original_source = source.read_bytes()
            original_build = build.read_bytes()
            with self.assertRaisesRegex(ValueError, '运行包校验失败'):
                OFFLINE['package'](runtime, root, output, key, unoq_manifest)
            self.assertEqual(source.read_bytes(), original_source)
            self.assertEqual(build.read_bytes(), original_build)
            with self.assertRaisesRegex(ValueError, '请加载源码包'):
                OFFLINE['verify'](runtime, root, directory / 'missing', build)

            dev_output = directory / 'prerelease'
            dev_output.mkdir()
            (dev_output / runtime.ARCHIVE_NAME).write_bytes(payload)
            dev_manifest = {**manifest, 'tag': 'v0.1.7-dev.1.1', 'version': '0.1.7-dev.1.1'}
            dev_manifest_path = dev_output / runtime.MANIFEST_NAME
            dev_manifest_path.write_text(json.dumps(dev_manifest))
            subprocess.run(['openssl', 'dgst', '-sha256', '-sign', str(key),
                            '-out', str(dev_output / runtime.SIGNATURE_NAME), str(dev_manifest_path)], check=True)
            OFFLINE['package'](runtime, root, dev_output, key, dev_manifest)
            dev_source = dev_output / OFFLINE['SOURCE_ASSET']
            dev_build = dev_output / OFFLINE['BUILD_ASSET']
            with self.assertRaisesRegex(ValueError, '启用内网测试更新'):
                OFFLINE['verify'](runtime, root, dev_source, dev_build)
            self.assertEqual(OFFLINE['verify'](runtime, root, dev_source, dev_build,
                                               allow_development=True), dev_manifest)
            with self.assertRaisesRegex(ValueError, '版本不一致'):
                OFFLINE['verify'](runtime, root, source, dev_build, allow_development=True)
