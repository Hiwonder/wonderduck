"""Package and verify the two signed offline release assets."""

import hashlib
import json
from pathlib import Path
import subprocess
import tarfile
import tempfile


SOURCE_ASSET = 'wonderduck-source.tar'
BUILD_ASSET = 'wonderduck-build.tar'
BUNDLES = ('wonderduck.bundle', 'studio.bundle')
SOURCE_MANIFEST = 'source.json'
SOURCE_SIGNATURE = 'source.json.sig'
MAX_PAYLOAD = 1024 ** 3
LIMITS = dict.fromkeys((*BUNDLES, 'aarch64.tar.gz'), MAX_PAYLOAD)
LIMITS.update({SOURCE_MANIFEST: 65536, SOURCE_SIGNATURE: 4096,
               'manifest.json': 65536, 'manifest.json.sig': 4096})


class PackageMember(tarfile.TarInfo):
    @classmethod
    def frombuf(cls, buf, encoding, errors):
        member = super().frombuf(buf, encoding, errors)
        if member.type not in (tarfile.REGTYPE, tarfile.AREGTYPE):
            raise tarfile.InvalidHeaderError('Expected a regular package member')
        return member


def package(runtime, root, output, key, manifest):
    with tempfile.TemporaryDirectory(prefix='offline-release-') as directory:
        stage = Path(directory)
        for name, repo in zip(BUNDLES, (root, root / 'extensions/wonderduck_studio')):
            subprocess.run(['git', '-C', str(repo), 'bundle', 'create', str(stage / name), 'HEAD'],
                           check=True)
            if (stage / name).stat().st_size > LIMITS[name]:
                raise ValueError('离线更新源码包过大')
        attestation = {field: manifest[field] for field in ('tag', 'source_revision', 'studio_revision')}
        attestation['bundles'] = {name: runtime.digest_file(stage / name) for name in BUNDLES}
        source_manifest = stage / SOURCE_MANIFEST
        source_signature = stage / SOURCE_SIGNATURE
        source_manifest.write_text(json.dumps(attestation, sort_keys=True) + '\n', encoding='utf-8')
        subprocess.run(['openssl', 'dgst', '-sha256', '-sign', str(key), '-out',
                        str(source_signature), str(source_manifest)], check=True)
        runtime.verify_signature(root / runtime.PUBLIC_KEY, source_manifest, source_signature)
        with tarfile.open(output / SOURCE_ASSET, 'w:', format=tarfile.USTAR_FORMAT) as tar:
            for name in (*BUNDLES, SOURCE_MANIFEST, SOURCE_SIGNATURE):
                tar.add(stage / name, arcname=name)
    with tarfile.open(output / BUILD_ASSET, 'w:', format=tarfile.USTAR_FORMAT) as tar:
        for name in (runtime.MANIFEST_NAME, runtime.SIGNATURE_NAME, runtime.ARCHIVE_NAME):
            tar.add(output / name, arcname=name)


def members(tar, names, invalid):
    found = {}
    for member in tar:
        if (member.name not in names or member.name in found or not member.isreg()
                or member.sparse is not None or not 0 < member.size <= LIMITS[member.name]):
            raise ValueError(invalid)
        found[member.name] = member
    if set(found) != set(names):
        raise ValueError(invalid)
    return found


def open_package(path, error):
    try:
        return tarfile.open(path, 'r:', tarinfo=PackageMember)
    except tarfile.TarError as cause:
        raise ValueError(error) from cause


def metadata(tar, entries, stage, name):
    with tar.extractfile(entries[name]) as stream:
        contents = stream.read()
    path = stage / name
    path.write_bytes(contents)
    return path


def verify_payload(tar, entry, expected, destination, error):
    digest = hashlib.sha256()
    with tar.extractfile(entry) as stream:
        output = destination.open('xb') if destination else None
        try:
            for chunk in iter(lambda: stream.read(1024 * 1024), b''):
                digest.update(chunk)
                if output:
                    output.write(chunk)
        finally:
            if output:
                output.close()
    if digest.hexdigest() != expected:
        raise ValueError(error)


def verify(runtime, root, source, build, destination=None, *, allow_development=False):
    """Check both release assets before importing any Git objects or installing."""
    invalid_build = '离线更新构建包格式无效'
    invalid_source = '离线更新源码包格式无效'
    if not source.is_file():
        raise ValueError('请加载源码包')
    if not build.is_file():
        raise ValueError('请加载构建包')
    try:
        with tempfile.TemporaryDirectory(prefix='offline-metadata-') as directory, \
                open_package(build, invalid_build) as build_tar, open_package(source, invalid_source) as source_tar:
            stage = Path(directory)
            build_entries = members(build_tar, (runtime.MANIFEST_NAME, runtime.SIGNATURE_NAME,
                                                runtime.ARCHIVE_NAME), invalid_build)
            source_entries = members(source_tar, (*BUNDLES, SOURCE_MANIFEST, SOURCE_SIGNATURE), invalid_source)
            public_key = root / runtime.PUBLIC_KEY
            manifest_path = metadata(build_tar, build_entries, stage, runtime.MANIFEST_NAME)
            signature = metadata(build_tar, build_entries, stage, runtime.SIGNATURE_NAME)
            runtime.verify_signature(public_key, manifest_path, signature)
            manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
            runtime.validate_manifest(manifest, manifest['tag'])
            if runtime.development_release(manifest['version']) and not allow_development:
                raise ValueError('安装预发布版本前请启用内网测试更新')
            source_manifest = metadata(source_tar, source_entries, stage, SOURCE_MANIFEST)
            source_signature = metadata(source_tar, source_entries, stage, SOURCE_SIGNATURE)
            runtime.verify_signature(public_key, source_manifest, source_signature)
            attestation = json.loads(source_manifest.read_text(encoding='utf-8'))
            if not isinstance(attestation, dict) or any(attestation.get(field) != manifest[field]
                    for field in ('tag', 'source_revision', 'studio_revision')):
                raise ValueError('离线更新源码包与构建包版本不一致')
            bundles = attestation.get('bundles')
            if (not isinstance(bundles, dict) or set(bundles) != set(BUNDLES)
                    or not all(isinstance(value, str) and runtime.SHA_PATTERN.fullmatch(value)
                               for value in bundles.values())):
                raise ValueError(invalid_source)
            archive = build_entries[runtime.ARCHIVE_NAME]
            if archive.size != manifest['size']:
                raise ValueError('运行包大小与发布清单不一致')
            release = destination / manifest['tag'] if destination else None
            if release:
                release.mkdir()
                (release / manifest_path.name).write_bytes(manifest_path.read_bytes())
                (release / signature.name).write_bytes(signature.read_bytes())
            verify_payload(build_tar, archive, manifest['sha256'],
                           release / archive.name if release else None, '运行包 SHA-256 不匹配')
            for name in BUNDLES:
                verify_payload(source_tar, source_entries[name], bundles[name],
                               destination / name if destination else None, '离线更新源码包校验失败')
            return manifest
    except (tarfile.TarError, KeyError, TypeError, UnicodeError, json.JSONDecodeError) as error:
        raise ValueError('离线更新包格式无效') from error
