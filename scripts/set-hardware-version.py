#!/usr/bin/env python3
"""Set a device hardware version while preserving other device metadata."""

import json
import os
from pathlib import Path
import re
import stat
import sys
import tempfile


VERSION_PATTERN = re.compile(r'(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\Z')


def validate_version(value):
    if not isinstance(value, str) or not VERSION_PATTERN.fullmatch(value):
        raise ValueError('硬件版本须为三段数字，例如 1.0.1')
    return value


def set_hardware_version(path, version):
    validate_version(version)
    destination = Path(path)
    try:
        current = json.loads(destination.read_text(encoding='utf-8'))
    except FileNotFoundError:
        current = {"image_version": "1.0.0"}
    if not isinstance(current, dict):
        raise ValueError('设备信息文件格式无效')
    if current.get('hardware_version') == version:
        return False
    current['hardware_version'] = version

    existing = destination.stat() if destination.exists() else None
    descriptor, temporary_name = tempfile.mkstemp(
        prefix='.' + destination.name + '.', dir=destination.parent)
    temporary = Path(temporary_name)
    try:
        with os.fdopen(descriptor, 'w', encoding='utf-8') as stream:
            json.dump(current, stream, ensure_ascii=False, indent=2)
            stream.write('\n')
            stream.flush()
            os.fsync(stream.fileno())
            if existing:
                os.fchmod(stream.fileno(), stat.S_IMODE(existing.st_mode))
                os.fchown(stream.fileno(), existing.st_uid, existing.st_gid)
            else:
                os.fchmod(stream.fileno(), 0o644)
        os.replace(temporary, destination)
        directory = os.open(destination.parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)
    finally:
        temporary.unlink(missing_ok=True)
    return True


def main():
    if len(sys.argv) != 3:
        print('Usage: set-hardware-version.py DEVICE_VERSION_JSON VERSION',
              file=sys.stderr)
        return 2
    try:
        changed = set_hardware_version(sys.argv[1], sys.argv[2])
    except (OSError, ValueError, UnicodeError, json.JSONDecodeError) as error:
        print('Cannot update hardware version: ' + str(error), file=sys.stderr)
        return 1
    print('Updated hardware version' if changed else 'Hardware version unchanged')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
