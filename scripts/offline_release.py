"""Package and verify the two signed offline release assets."""

import hashlib
import io
import json
import os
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
LIMITS = dict.fromkeys((*BUNDLES, 'aarch64.tar.gz', 'aarch64-unoq.tar.gz'), MAX_PAYLOAD)
LIMITS.update({SOURCE_MANIFEST: 65536, SOURCE_SIGNATURE: 4096,
               'manifest.json': 65536, 'manifest.json.sig': 4096,
               'manifest-unoq.json': 65536, 'manifest-unoq.json.sig': 4096})


class PackageMember(tarfile.TarInfo):
    @classmethod
    def frombuf(cls, buf, encoding, errors):
        member = super().frombuf(buf, encoding, errors)
        if member.type not in (tarfile.REGTYPE, tarfile.AREGTYPE):
            raise tarfile.InvalidHeaderError('Expected a regular package member')
        return member


def package(runtime, root, output, key, manifest):
    names = runtime.release_asset_names(manifest.get('platform', 'RK3566'))
    package_path = output / BUILD_ASSET
    source_path = output / SOURCE_ASSET
    with tempfile.TemporaryDirectory(prefix='.offline-release-', dir=output) as directory:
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
        staged_source = stage / SOURCE_ASSET
        with tarfile.open(staged_source, 'w:', format=tarfile.USTAR_FORMAT) as tar:
            for name in (*BUNDLES, SOURCE_MANIFEST, SOURCE_SIGNATURE):
                tar.add(stage / name, arcname=name)

        existing = {}
        if package_path.is_file():
            if package_path.is_symlink():
                raise ValueError('离线更新构建包格式无效')
            with open_package(package_path, '离线更新构建包格式无效') as current:
                for entry in current:
                    if (entry.name not in set(LIMITS) or entry.name in existing or not entry.isreg()
                            or entry.sparse is not None or not 0 < entry.size <= LIMITS[entry.name]):
                        raise ValueError('离线更新构建包格式无效')
                    existing[entry.name] = current.extractfile(entry).read()
            validate_build_contents(runtime, root, existing, stage)
            for old_manifest in manifests_from_contents(runtime, existing).values():
                if any(old_manifest[field] != manifest[field]
                       for field in ('tag', 'source_revision', 'studio_revision')):
                    raise ValueError('不同源码版本不能合并到同一个离线构建包')
            for asset in names.values():
                existing.pop(asset, None)
        for asset in names.values():
            existing[asset] = (output / asset).read_bytes()

        validate_build_contents(runtime, root, existing, stage)
        staged_build = stage / BUILD_ASSET
        with tarfile.open(staged_build, 'w:', format=tarfile.USTAR_FORMAT) as tar:
            for name, contents in sorted(existing.items()):
                info = tarfile.TarInfo(name)
                info.size = len(contents)
                info.mode = 0o644
                tar.addfile(info, io.BytesIO(contents))

        runtime_offline_verify = verify(runtime, root, staged_source, staged_build,
                                        allow_development=True,
                                        expected_platform=manifest.get('platform', 'RK3566'))
        if any(runtime_offline_verify[field] != manifest[field]
               for field in ('tag', 'source_revision', 'studio_revision')):
            raise ValueError('离线更新源码包与构建包版本不一致')
        replace_packages_atomically(((staged_source, source_path), (staged_build, package_path)), stage)


def manifests_from_contents(runtime, contents):
    manifests = {}
    for name in ('manifest.json', 'manifest-unoq.json'):
        if name not in contents:
            continue
        try:
            manifest = json.loads(contents[name])
            platform = manifest.get('platform', 'RK3566') if isinstance(manifest, dict) else None
            names = runtime.release_asset_names(platform)
        except (TypeError, ValueError, json.JSONDecodeError) as error:
            raise ValueError('离线更新构建包格式无效') from error
        if name != names['manifest'] or platform in manifests:
            raise ValueError('离线更新构建包格式无效')
        manifests[platform] = manifest
    return manifests


def validate_build_contents(runtime, root, contents, stage):
    invalid = '离线更新构建包格式无效'
    manifests = manifests_from_contents(runtime, contents)
    if not manifests:
        raise ValueError(invalid)
    names_by_platform = {platform: runtime.release_asset_names(platform)
                         for platform in manifests}
    expected = {asset for names in names_by_platform.values() for asset in names.values()}
    if set(contents) != expected:
        raise ValueError(invalid)

    release_identity = None
    for platform, manifest in manifests.items():
        names = names_by_platform[platform]
        identity = tuple(manifest.get(field) for field in ('tag', 'source_revision', 'studio_revision'))
        if release_identity is None:
            release_identity = identity
        elif identity != release_identity:
            raise ValueError('不同源码版本不能合并到同一个离线构建包')

        manifest_path = stage / names['manifest']
        signature_path = stage / names['signature']
        manifest_path.write_bytes(contents[names['manifest']])
        signature_path.write_bytes(contents[names['signature']])
        runtime.verify_signature(root / runtime.PUBLIC_KEY, manifest_path, signature_path)
        runtime.validate_manifest(manifest, manifest.get('tag'), platform)

        archive = contents[names['archive']]
        if (len(archive) != manifest['size']
                or hashlib.sha256(archive).hexdigest() != manifest['sha256']):
            raise ValueError('离线更新构建包运行包校验失败')


def replace_packages_atomically(replacements, stage):
    backups = {}
    for _, destination in replacements:
        if destination.is_symlink():
            raise ValueError('离线更新包输出路径无效')
        if destination.exists():
            if not destination.is_file():
                raise ValueError('离线更新包输出路径无效')
            backup = stage / (destination.name + '.backup')
            os.link(destination, backup)
            backups[destination] = backup

    replaced = []
    try:
        for source, destination in replacements:
            os.replace(source, destination)
            replaced.append(destination)
    except BaseException:
        for destination in reversed(replaced):
            backup = backups.get(destination)
            if backup is None:
                destination.unlink(missing_ok=True)
            else:
                os.replace(backup, destination)
        raise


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


def verify(runtime, root, source, build, destination=None, *, allow_development=False,
           expected_platform=None):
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
            source_entries = members(source_tar, (*BUNDLES, SOURCE_MANIFEST, SOURCE_SIGNATURE), invalid_source)
            public_key = root / runtime.PUBLIC_KEY
            manifest_candidates = {'manifest.json', 'manifest-unoq.json'}
            build_members = {}
            for entry in build_tar:
                if (entry.name not in manifest_candidates | {'manifest.json.sig', 'manifest-unoq.json.sig',
                                                            'aarch64.tar.gz', 'aarch64-unoq.tar.gz'}
                        or entry.name in build_members or not entry.isreg() or entry.sparse is not None
                        or not 0 < entry.size <= LIMITS.get(entry.name, 65536)):
                    raise ValueError(invalid_build)
                build_members[entry.name] = entry
            manifest_names = [name for name in manifest_candidates if name in build_members]
            if not manifest_names:
                raise ValueError(invalid_build)
            manifests = {}
            names_by_platform = {}
            for candidate in manifest_names:
                candidate_path = metadata(build_tar, build_members, stage, candidate)
                candidate_manifest = json.loads(candidate_path.read_text(encoding='utf-8'))
                if not isinstance(candidate_manifest, dict):
                    raise ValueError(invalid_build)
                candidate_platform = candidate_manifest.get('platform', 'RK3566')
                candidate_names = runtime.release_asset_names(candidate_platform)
                if candidate != candidate_names['manifest']:
                    raise ValueError(invalid_build)
                manifests[candidate_platform] = candidate_manifest
                names_by_platform[candidate_platform] = candidate_names
            if len(manifests) != len(manifest_names):
                raise ValueError(invalid_build)
            expected_names = {asset for values in names_by_platform.values() for asset in values.values()}
            if set(build_members) != expected_names:
                raise ValueError(invalid_build)
            platform = expected_platform or next(iter(manifests))
            if platform not in manifests:
                raise ValueError('离线更新包不包含当前设备平台')
            names = names_by_platform[platform]
            manifest_name = names['manifest']
            manifest_path = stage / manifest_name
            manifest = manifests[platform]
            signature_name = names['signature']
            archive_name = names['archive']
            signature = metadata(build_tar, build_members, stage, signature_name)
            runtime.verify_signature(public_key, manifest_path, signature)
            runtime.validate_manifest(manifest, manifest['tag'], expected_platform)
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
            archive = build_members[archive_name]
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
