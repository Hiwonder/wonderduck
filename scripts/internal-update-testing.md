# 内网更新测试 / Intranet update testing

此配置仅用于测试设备。默认没有配置，Studio 和终端继续使用 GitHub 或 Gitee。

将下面的地址换成内网 Gitea 的 WonderDuck 主仓库地址，在设备终端执行：

```bash
sudo install -d -m 755 /etc/wonderduck
printf '%s\n' '{"source":"internal","repository":"http://GITEA_HOST:3000/OWNER/wonderduck.git"}' | sudo tee /etc/wonderduck/update-source.json >/dev/null
```

配置生效后，Studio 在线更新和本机更新程序都会从该仓库的 `develop` 测试版获取源码与构建，仍会校验发布签名、构建摘要和源码版本。终端可先检查，再更新：

```bash
python3 ~/wonderduck/scripts/update.py --lang zh --source gitee --check
python3 ~/wonderduck/scripts/update.py --lang zh
```

内网发布必须是 `develop` 分支上的预发行版，标签格式为 `v0.1.7-dev.1.1`。分别用 RK3566 和 UNO Q 对应的 ARM64 构建产物及运行资源执行 `scripts/runtime_release.py package`，两次使用相同源码版本、签名密钥和输出目录。RK3566 使用 `--platform RK3566`，产出 `manifest.json`、`manifest.json.sig` 和 `aarch64.tar.gz`。UNO Q 使用 `--platform UNOQ`，产出 `manifest-unoq.json`、`manifest-unoq.json.sig` 和 `aarch64-unoq.tar.gz`。两次打包会合并成同一份 `wonderduck-build.tar`，离线更新时设备会按设备编码和设备树校验并选择对应平台的包。两个平台共用 `wonderduck-source.tar`。

发行名称与标签一致，例如 `v0.1.7-dev.1.1`。发布中需要包含上述两套平台运行包及 `wonderduck-source.tar`、`wonderduck-build.tar`。设备根据 `/etc/robot/device-version.json` 中的 `device_profile` 选择平台，并检查设备树是否一致。UNO Q 首次安装服务时会写入通用 `WD-UNOQ` 编码，已设置内存和存储规格的设备编码会保留。发布中的更新程序必须支持内网配置；较旧或不支持该配置的版本不会被安装。版本低于已安装版本时不会降级。

删除配置即可恢复正常来源：

```bash
sudo rm /etc/wonderduck/update-source.json
```

旧镜像上从固定历史标签下载的更新程序没有此功能。先安装包含内网更新支持的版本，再使用本机 `scripts/update.py`。

## English

This configuration is intended for test devices. With no configuration, Studio and the terminal continue to use GitHub or Gitee. Replace the example URL above with the intranet Gitea repository and run the two setup commands on the device.

Studio online updates and the installed `scripts/update.py` then use signed prereleases on the intranet `develop` branch. Build one ARM64 runtime package for each platform with the same source revision, signing key, and output directory. Use `--platform RK3566` to produce `manifest.json`, `manifest.json.sig`, and `aarch64.tar.gz`. Use `--platform UNOQ` to produce `manifest-unoq.json`, `manifest-unoq.json.sig`, and `aarch64-unoq.tar.gz`. The two packaging runs merge both signed runtime packages into `wonderduck-build.tar`. Devices select and verify their package using the device code and device tree. Both platforms share `wonderduck-source.tar`.

Use the tag as the release name, for example `v0.1.7-dev.1.1`. The release must contain both sets of platform assets and the two offline packages. The device selects its platform using `device_profile` in `/etc/robot/device-version.json` and checks that it matches the device tree. The UNO Q service installer writes the generic `WD-UNOQ` code when none for that platform is present, while preserving codes that include memory and storage specifications. The updater must support intranet configuration. Older versions without that support cannot install the prerelease. Older versions are not installed over newer versions. Remove the configuration file with the command above to restore the normal update sources.

An updater downloaded from an older fixed tag cannot read this configuration. First install a version that supports intranet updates, then use the device's `scripts/update.py`.
