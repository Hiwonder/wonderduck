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

内网发布必须是 `develop` 分支上的预发行版，标签格式为 `v0.1.7-dev.1.1`，并提供 `manifest.json`、`manifest.json.sig` 和 `aarch64.tar.gz`。启用内网配置后，也可以使用该发布中的 `wonderduck-source.tar` 和 `wonderduck-build.tar` 离线更新。发布中的更新程序必须支持内网配置；较旧或不支持该配置的版本不会被安装。版本低于已安装版本时不会降级。

删除配置即可恢复正常来源：

```bash
sudo rm /etc/wonderduck/update-source.json
```

旧镜像上从固定历史标签下载的更新程序没有此功能。先安装包含内网更新支持的版本，再使用本机 `scripts/update.py`。

## English

This configuration is intended for test devices. With no configuration, Studio and the terminal continue to use GitHub or Gitee. Replace the example URL above with the intranet Gitea repository and run the two setup commands on the device.

Studio online updates and the installed `scripts/update.py` then use signed prereleases on the intranet `develop` branch. The release must contain the three assets listed above and an updater that supports this configuration. With the intranet setting enabled, the same prerelease can also be installed using its two offline packages. Older versions are not installed over newer versions. Remove the configuration file with the command above to restore the normal update sources.

An updater downloaded from an older fixed tag cannot read this configuration. First install a version that supports intranet updates, then use the device's `scripts/update.py`.
