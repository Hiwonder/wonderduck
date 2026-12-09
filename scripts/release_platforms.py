"""Names for platform-specific runtime assets published under one release tag."""


RELEASE_ASSETS = {
    "RK3566": {
        "manifest": "manifest.json",
        "signature": "manifest.json.sig",
        "archive": "aarch64.tar.gz",
    },
    "UNOQ": {
        "manifest": "manifest-unoq.json",
        "signature": "manifest-unoq.json.sig",
        "archive": "aarch64-unoq.tar.gz",
    },
}


def assets_for(platform):
    try:
        return RELEASE_ASSETS[platform]
    except KeyError as error:
        raise ValueError("设备平台不支持软件更新") from error
