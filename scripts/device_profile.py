"""Parse the stable WonderDuck device configuration code."""

import json
from pathlib import Path
import re


PROFILE_PATTERN = re.compile(r"WD-(?P<platform>[A-Z0-9]+)(?:-[A-Z0-9]+)*\Z")
SUPPORTED_PLATFORMS = frozenset(("RK3566", "UNOQ"))


def platform_from_compatible(compatible):
    entries = set(compatible.split(b"\0"))
    if b"rockchip,rk3566" in entries:
        return "RK3566"
    if b"arduino,imola" in entries:
        return "UNOQ"
    return None


def profile_platform(profile):
    match = PROFILE_PATTERN.fullmatch(profile) if isinstance(profile, str) else None
    if match is None or match.group("platform") not in SUPPORTED_PLATFORMS:
        raise ValueError("设备配置码无效")
    return match.group("platform")


def configured_platform(path):
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None
    except (OSError, UnicodeError, json.JSONDecodeError) as error:
        raise ValueError("无法读取设备配置码") from error
    if not isinstance(data, dict):
        raise ValueError("设备信息文件格式无效")
    profile = data.get("device_profile")
    return None if profile is None else profile_platform(profile)


def device_platform(profile_path, compatible_path):
    """Read the device code and reject a code that conflicts with the device tree."""
    platform = configured_platform(profile_path)
    try:
        compatible = Path(compatible_path).read_bytes()
    except FileNotFoundError:
        compatible_platform = None
    except OSError as error:
        raise ValueError("无法从设备树确认板型") from error
    else:
        compatible_platform = platform_from_compatible(compatible)

    if platform is not None and compatible_platform is not None and platform != compatible_platform:
        raise ValueError("设备配置码与设备树板型不一致")
    return platform or compatible_platform
