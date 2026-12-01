# WonderDuck 当前目录用途

2026-12-02 核对清理分支。下表覆盖主仓 Git 跟踪的全部顶层目录，并展开 Studio 子模块。判断依据包括程序入口、构建依赖、按路径加载的资源、对外接口和维护命令。“外部待确认”表示在当前仓内没有找到安装方，还需要镜像工程或客户端的使用记录。[清理前的盘点快照](cleanup-audit-2026-12-01.md)

## Studio

实机上的 `robotd` 从安装根目录启动 `console/server.py --studio`，默认服务端口为 8090。它还会启动同一二进制目录下的 `webpadd`，端口为 8081。Studio 通过 iframe 打开网页操控和舵机调试，并在构建时从 WebPad 导入语言模块。[Studio 启动](../../robotd/src/studio_process.rs) · [WebPad 启动](../../robotd/src/web_process.rs) · [工作区切换](../../extensions/wonderduck_studio/console/web/src/workspace-frames.js)

以下路径相对于 `extensions/wonderduck_studio/`。

| 路径 | 调用方和使用场景 |
| --- | --- |
| `console/` | `server.py` 提供静态页面和 HTTP API。`robot_model_deploy.py` 是模型上传客户端，`model_deploy.py` 是设备接收端，支持命令行单独调用。 |
| `console/app/`、`app/actions/` | `paths.py` 解析运行根目录。动作编辑器通过 HTTP 列表、导入、导出、播放 CSV。偏移配置与 targets API 也有独立入口。 |
| `console/app/robot/` | 服务端使用 robotd 状态订阅、维护会话、休息交接、参数批量读写和直接硬件控制。`--demo` 与独立运行模式也从这里构造控制器。 |
| `console/app/sensors/` | 读 ToF、躯体和头部 IMU，执行校准。独立控制台使用相机与传感器采集入口，Studio 的媒体预览使用实机媒体服务。 |
| `console/app/models/`、`app/system/` | 前者服务模型 HTTP API、暂存、应用、回退及在线更新。后者为 Studio 提供网络、资源、服务控制、软件更新和 HTTPS。 |
| `console/reference/` | 直接硬件控制按文件路径加载 `imu-live.py`，QMI 驱动加载 `imu-i2c-probe.py`，Home 姿态从 `home-pose.json` 读取。 |
| `console/vendor/action_editor/`、`vendor/imu/` | 前者由动作服务导入，保留 CSV 和偏移解析及许可。后者由校准流程按路径加载，包括其自己的 IMU 读写和增益模块。[动作服务](../../extensions/wonderduck_studio/console/app/actions/action_documents.py) · [校准入口](../../extensions/wonderduck_studio/console/app/sensors/qmi_calibration.py) |
| `console/web/`、`web/src/` | Vite 构建主页面和舵机调试页。清理后，从主入口可达 44 个本地 JS、CSS、JSON 模块，从调试入口可达 17 个，去重后覆盖 `src/` 的全部 51 个文件。查看器和校准组件按需加载。[双入口配置](../../extensions/wonderduck_studio/console/web/vite.config.js) |
| `console/web/src/debug/` | `debug.html` 的舵机表、寄存器编辑、限速写入和嵌入式布局。父页面通过消息同步选中关节、主题和布局尺寸。 |
| `console/web/public/assets/imu-viewer-resources/` | 两份模型说明分别指向基础和带翼版 GLB，查看器按机器版本选择。两份模型合计约 159 MiB，同目录有署名和许可证。[查看器](../../extensions/wonderduck_studio/console/web/src/robot-viewer.js) |
| `console/tools/` | `sync_viewer_model.py` 由维护者手动从模型源生成 GLB 与配套描述。 |
| `console/tests/`、`console/web/tests/` | Python unittest 覆盖服务、控制和更新。Node 测试覆盖动作镜像及速度换算。 |
| `webpadd/`、`webpadd/src/` | 独立 Cargo 工作区。Web 服务转接机器人 IPC，管理浏览器会话、视觉检测、音频与设置。构建需要同时检出主仓的控制、协议、检测和像素转换库。[依赖与工作区](../../extensions/wonderduck_studio/webpadd/Cargo.toml) |
| `webpadd/web/`、`web/licenses/` | 网页操控界面和许可下载路由编译进 Rust 二进制。`language.js` 也被 8090 使用。`voice.js` 和 `/voice-message` 是仍可访问的喊话接口，当前首页没有加载该脚本。[路由注册](../../extensions/wonderduck_studio/webpadd/src/main.rs) |
| `webpadd/worker/` | Rust 通过 `include_str!` 嵌入颜色检测 Python 程序，视觉功能按需启动工作进程。[加载方](../../extensions/wonderduck_studio/webpadd/src/color_detection.rs) |
| `webpadd/systemd/`、`systemd/sysusers.d/` | 供在 `/opt/robot/daemon/current` 安装独立服务的镜像使用。当前两板源码启动链由 `robotd` 拉起子进程。外部镜像装机量待确认。 |

## 主仓

| 路径 | 调用方和使用场景 |
| --- | --- |
| `.cargo/` | ARM64 交叉编译别名。目标 glibc 版本与 README 的板端构建命令一致。 |
| `robotd/` | 运动控制主进程、IPC、模型切换、休息与停服、提示音及子进程管理。`src/sound/` 负责播音，`assets/identified-robot.xml` 编入视觉跟踪，`tests/fixtures/` 的 ONNX 用于测试。 |
| `duck-control/` | robotd 使用的控制、策略和硬件 I/O 库。`src/hx/` 负责两板的舵机、IMU 和反馈，`src/policy/` 含精细动作实现，`tests/` 验证控制逻辑。 |
| `duck-ipc-proto/`、`robotd-params/` | 各服务和 CLI 共用 IPC 消息、参数结构、默认值与校验。`robotctl configure` 也用参数库读写 TOML。 |
| `kinematics/`、`odometry/` | 运动学库在编译期读取 `assets/alpha/robot_walk.xml`。robotd 用关节反馈更新里程计，robotctl 也使用运动学计算。[运动学模型](../../kinematics/src/lib.rs) · [控制循环](../../robotd/src/main.rs) |
| `padd/`、`pad-imu/` | padd 将实体手柄操作发给 robotd，也提供原始输入流。pad-imu 的当前 Rust 消费者是 `robotctl monitor`，用于计算并绘制手柄姿态。 |
| `mediad/`、`uyvy/` | 摄像启动器拉起 mediad，提供本地 WebRTC、快照和帧流。uyvy 的像素转换还被网页视觉检测和 robotctl 预览使用。[摄像启动器](../../scripts/run-web-camera.sh) |
| `duck-detect/` | WebPad 的目标和行人检测后端，按硬件和配置选择推理路径；可从独立 WebPad 的 Cargo 依赖查到调用方。[检测调用方](../../extensions/wonderduck_studio/webpadd/src/object_detection.rs) |
| `tof/` | 独立 `tofd` 发布 8×8 深度帧，供 `robotctl monitor` 订阅。`build.rs` 编译 `vendor/` 下两代 ST 驱动和内嵌固件。当前机器人避障单独调用单区测距服务。[深度服务](../../tof/src/main.rs) · [避障](../../robotd/src/obstacle.rs) |
| `robotctl/` | README 中可单独安装的 CLI，提供监视和配置。`assets/duck.bin` 编入终端模型视图，`tests/` 校验命令结果。 |
| `sounds/`、`assets/` | `sounds ensure-bank` 是可手动运行的个体音色生成器。随运行包分发的提示音来自 `assets/prompt-sounds/`。网络播报按字符动态读取 `network/` 里的 36 个字母和数字音。 |
| `extensions/` | 包含上表的 Studio 子模块，以及 Wi-Fi 管理扩展。`extensions/network/` 下的服务由 UNO Q 安装脚本接入，`wifi_conf.py` 可独立调用。[安装方](../../deploy/unoq/install-wifi-manager.sh) |
| `scripts/` | 包含更新器、运行包构建、制镜、板级配置、播报、ToF 及手工总线诊断。`runtime_release.py` 明确列出发布包和系统文件，`tests/` 覆盖软件更新。 |
| `deploy/` | `audio/`、`input/`、`overlays/` 用于板级设备配置。`unoq/` 有独立的服务、相机、固件及 GPU runner 构建入口。`system/`、`systemd/` 含安装器引用项及镜像模板。`rk3566/` 保留内核相机补丁。[装板脚本](../../scripts/setup-board.sh) · [UNO Q 安装](../../deploy/unoq/install-services.sh) · [发布清单](../../scripts/runtime_release.py) |
| `docs/` | `hardware/` 保存 UNO Q 反馈调查，`maintenance/` 保存代码和资源盘点，仅用于开发维护。 |

## 本轮从现用目录中删掉的实现

| 位置 | 删掉的内容与依据 |
| --- | --- |
| Studio 舵机调试页 | 页面独立打开和嵌入时，原样式都强制隐藏旧侧栏、相机、姿态图和 IMU 对比。删除这些 DOM、轮询中的渲染和对应样式，调试页继续显示舵机与寄存器。主控制台实际使用的相机和校准工作区有各自的入口。 |
| Studio Python | 动作列表与读写 API 均使用 CSV，删除未接入的 SQLite `.d6a` 转换器。对两份按路径加载的 IMU 模块分别裁掉未调用的同步读、旧诊断或校准代码，并清除状态订阅中未读取的本地串口工厂及旧状态。 |
| WebPad | 删除无发送方的 `console-reveal-field` 事件、对应 DOM 标记、121 条失效 CSS 规则及部分选择器。共享语言表合并了 7 个重复键。 |
| 主仓 Rust | 删除 HX 驱动中未被启动或校准流程调用的两条 RAM 校准写入路径，以及无仓内调用的手柄相对旋转、ToF 深度解释和里程计辅助接口。原始 ToF 帧及手柄实时姿态仍有监视客户端。 |

## 可以继续裁剪的边界

- **镜像来源待确认。** 当前仓内安装器没有自动应用以下文件的路径。需要核对外部镜像工程是否复制了这些模板或补丁。其他 `deploy/system*` 文件中有发布清单明确引用的资源，例如登录横幅、运行包公钥和服务 drop-in。

  | 文件 | 用途 |
  | --- | --- |
  | `deploy/rk3566/imx219-binning.patch` | RK3566 镜像的 IMX219 RAW10 2×2 采样内核补丁 |
  | `deploy/system/locale`、`deploy/system/cups-filters.conf` | 默认语言环境、打印模块加载配置 |
  | `deploy/system/logrotate-rsyslog`、`deploy/systemd/logrotate.timer.d/hourly.conf` | rsyslog 日志轮转规则和定时器 |
  | `deploy/systemd/journald.conf.d/90-storage-limits.conf` | 持久日志容量和保留时间 |

- **可选功能有明确入口。** 如需退役独立 ToF 深度监视、手工音色生成、Studio 独立运行、公开喊话或 targets API，应按功能决定。删除这些路径会影响诊断命令、独立客户端或公开 HTTP 接口。
- **仅当前检出可见。** `configd/` 和 `pet-detect/` 当时只剩空目录，已从本机移除。更新脚本继续识别旧设备数据路径。`policies/` 存放设备模型固定入口，本机只剩被忽略的 `.gitignore`。更新包的目标检测模型由外部运行资产提供。Cargo 的 `target/`、前端 `node_modules/` 和 `console/web/build/` 都是本地产物，网页发布使用其中的 `build/`。[模型入口](../../extensions/wonderduck_studio/console/app/models/model_management.py) · [发布清单](../../scripts/runtime_release.py)
