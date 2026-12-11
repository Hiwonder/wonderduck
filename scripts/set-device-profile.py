#!/usr/bin/env python3
"""Set a device platform code while preserving hardware and image versions."""

import json
import os
from pathlib import Path
import stat
import sys
import tempfile

from device_profile import profile_platform


def set_profile(path, profile):
    profile_platform(profile)
    destination = Path(path)
    try:
        current = json.loads(destination.read_text(encoding="utf-8"))
    except FileNotFoundError:
        current = {"hardware_version": "1.0.0", "image_version": "1.0.0"}
    if not isinstance(current, dict):
        raise ValueError("设备信息文件格式无效")
    existing_profile = current.get("device_profile")
    try:
        if existing_profile is not None and profile_platform(existing_profile) == profile_platform(profile):
            return
    except ValueError:
        pass
    current["device_profile"] = profile
    existing = destination.stat() if destination.exists() else None
    descriptor, temporary_name = tempfile.mkstemp(prefix="." + destination.name + ".",
                                                   dir=destination.parent)
    temporary = Path(temporary_name)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
            json.dump(current, stream, ensure_ascii=False, indent=2)
            stream.write("\n")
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


def main():
    if len(sys.argv) != 3:
        print("Usage: set-device-profile.py DEVICE_VERSION_JSON DEVICE_PROFILE", file=sys.stderr)
        return 2
    try:
        set_profile(sys.argv[1], sys.argv[2])
    except (OSError, ValueError, UnicodeError, json.JSONDecodeError) as error:
        print("Cannot update device profile: " + str(error), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
