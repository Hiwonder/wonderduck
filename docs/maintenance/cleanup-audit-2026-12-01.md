# WonderDuck 仓库清理清单

2026-12-01 · 主仓 `1b3aa21` · Studio `5803a87` · 含现有未提交改动

本清单记录清理前的源码快照。主仓比较基线为 `d483c10`，Studio 基线为 `b2ec8c3`。清单中已经退役的路径可在这两个提交中查看。

**清理分支的实际处理结果**

- 支持的实机为 HX 步行。已移除 Roller 调度和模型、Dynamixel 驱动与换件、旧 BLE 配网及上游软件更新器。Studio 的设备网络管理、PS3 手柄配对和 WonderDuck 更新器仍有各自的调用入口。
- 协议版本为 63。保留读取 `robot.mode` 获取 `walk`，移除模式写入及旧更新、账户、合唱、特雷门等 42 个 RPC。同步清理请求数据结构、编解码表、命令行和前端控制映射。删除上游远程会合、TURN 刷新、旧媒体网页和鸭子检测通知。保留最近验证过的本地视频、`media.stream`、快照、喊话及 Studio 物体识别。
- 移除上游多鸭广播、音频演示工具以及闲置解码器。保留用于测试的 `--fake`、仍可直接调用的单机 `--sim`、多区 ToF 监控、两份硬件模型和独立镜像维护资产。UNO Q 固件反馈调查记录归入硬件文档。
- 清理后的代码已用设备无关测试和 ARM64 构建验证。真实舵机动作和摄像头硬件需在设备现场验收。

**第一批可以清理两个完整文件、六项直接依赖和一个重复的 Cargo 成员。最能降低长期维护成本的下一步，是决定是否继续支持 MicroDuck 的旧安装与更新体系。** 两套体系都管理软件版本和系统服务，但使用不同的清单、安装根目录与恢复流程。

[逐文件清单（645 项 CSV）](cleanup-audit-2026-12-01-files.csv)

## 审计范围和证据

- 盘点主仓 468 个、Studio 177 个文件，共 645 项，包括 639 个已跟踪文件和 6 个未跟踪源码或测试。未纳入 Git 子模块指针、被忽略的构建缓存和本次输出的两份清单。CSV 记录文件大小、Git 状态、上游同路径内容比较、所属包、包级依赖关系及处理建议。“保留/局部审查”表示已有证据不足以整文件删除，包级依赖不代表每个函数都运行。
- 对照 GitHub 上游 `main` 的 Git blob，主仓有 43 个文件同路径且字节相同，184 个同路径但已修改，241 个在上游无同路径。Studio 177 个文件在上游也无同路径。另选本项目首次提交前一日的上游快照交叉比较。主仓历史从 `Initialize WonderDuck` 开始，历史快照用于参考，确切分叉提交未得到确认。[上游 main 快照](https://github.com/pollen-robotics/microduck/tree/1e7c5cf037e5d0088c668afeebe9d9a2a08887f9) · [历史快照](https://github.com/pollen-robotics/microduck/tree/d1fcd5f8568107e98a249ee60e4e1ef901bb6de4)
- 反查的五个产品及维护入口为 `robotd`、`padd`、`webpadd`、`mediad`、`robotctl`。其中 Studio 的 `webpadd` 是独立 Cargo 工作区。当前运行包直接打包前三个控制/操控程序及预构建媒体运行时，README 另要求编译 `robotctl`。同时核查 CLI、IPC、systemd、Vite 两个入口、Python 动态加载、按文件名查找的资源和两种板级启动器。[发布清单](../../scripts/runtime_release.py#L61) · [构建入口](../../README_zh.md#L71) · [Studio 工作区](../../extensions/wonderduck_studio/webpadd/Cargo.toml)
- RK3566（`192.168.32.112`）本轮只读核对到设备配置为 HX、Walk、策略启用，进程有 `robotd/padd/webpadd`。`btd/configd/updaterd/tofd/robot-boot-check` 的同名 systemd unit 均为 `not-found`，Wi-Fi 管理服务在运行。UNO Q（`192.168.34.86`）本轮 SSH 连接超时，相关判断依据仓库启动脚本与先前只读记录。两台样机的状态不能覆盖其他客户镜像和仓外 SDK。

## 第一批可执行的清理

| 项目 | 具体位置和动作 | 验证及影响 |
|---|---|---|
| A1 动作目标旧前端 | 删除 `console/web/src/target-actions.js`，位于 Studio 子模块 | 3,506 B。53 个 Vite 源文件中仅它没有进入首页或调试页的模块图，导出函数也无仓内调用者。服务端三个 targets API 另有公开入口。[文件](../../extensions/wonderduck_studio/console/web/src/target-actions.js) · [服务端](../../extensions/wonderduck_studio/console/server.py#L611) |
| A2 上游编辑器状态对象 | 删除 Studio 的 `console/vendor/action_editor/editing.py`，同步修订 NOTICE 的来源文件清单 | 11,175 B。仓内没有导入者。Studio 实际使用相邻的 CSV、模型和偏差格式模块，保留它们及许可证。[文件](../../extensions/wonderduck_studio/console/vendor/action_editor/editing.py) · [导入位置](../../extensions/wonderduck_studio/console/app/actions/action_documents.py) · [NOTICE](../../extensions/wonderduck_studio/console/vendor/action_editor/NOTICE.md) |
| A3 六项直接依赖 | `duck-control` 去掉 `signal-hook`。 `duck-detect` 去掉 `clap`、`tracing-subscriber`、`image`。 `duck-ether` 和 `robotd` 各去掉 `thiserror` | 在临时清单中删除后，Rust 1.99 的 Linux `cargo check --offline --all-targets -p duck-control -p duck-detect -p duck-ether -p robotd` 通过。正式改动需刷新并核对主仓与 Studio 各自的锁文件。其他包仍用到的依赖可能继续保留在锁文件中。[duck-control](../../duck-control/Cargo.toml) · [duck-detect](../../duck-detect/Cargo.toml) · [duck-ether](../../duck-ether/Cargo.toml) · [robotd](../../robotd/Cargo.toml) |
| A4 默认工作区重复成员 | `default-members` 去掉第二个 `duck-ble`，修正旁边注释 | 主工作区 21 个包，默认列表写了 20 项，唯一成员 19 个。实际默认排除 `duckctl`、`duck-ether` 两项。[工作区](../../Cargo.toml#L8) |
| A5 可局部裁掉的私有实现 | `Previous` 与 `ServoSample::decode` | 两处显式允许死代码。目前 HX 诊断取样返回不可用。作者注明它们为将来恢复离线解码预留。若该计划已结束，可删除这两个私有项，保留 CLI、采样记录类型与已有响应。此项只做源码引用核对。[解码器](../../duck-control/src/servo_diagnostics.rs#L68) · [采集入口](../../duck-control/src/hx/servo_diagnostics.rs#L30) |

**A1 和 A2 已联合做过删除试验。** 在隔离副本移除两文件后，57 项 Python 和 4 项前端测试通过。恢复文件后重新构建，两次构建目录逐文件、逐字节一致，包含首页、调试页与两个 GLB。两项共减少 14,681 B 源码，当前前端包的体积收益为零。验证覆盖当前两个仓库的调用者，独立第三方直接导入 vendor 文件的情况未知。

## 值得决定是否继续支持的功能

| 项目 | 候选范围 | 删除之前要确认的用户或替代路径 |
|---|---|---|
| **B1 旧镜像安装、更新与救援** | `updater/`（31 文件，496,187 B）、`scripts/install.sh`、`scripts/provision.sh`、`scripts/robot-boot-check`、`scripts/robot-rescue`、`deploy/updater.toml`、`deploy/trusted_keys/`、`hooks/{preinstall.in,postinstall}` 及独立服务模板 | 这些路径维护 `/opt/robot/daemon`、发布组件、golden 恢复和旧签名体系。旧清单仍列必备组件，安装脚本会启用服务。若正式停止支持，先从支持矩阵、设备镜像制作和 CLI 中移除该入口，再收缩脚本与软件包。WonderDuck 当前更新链使用 `scripts/update.py`、`update-source.py`、`runtime_release.py` 和 `deploy/system/runtime-release.pub`，四者均保留。检查旧公钥是否被其他镜像信任。[旧清单](../../deploy/updater.toml#L78) · [旧安装脚本](../../scripts/install.sh#L754) · [现有更新入口](../../scripts/update.py#L962) |
| **B2 BLE 配网与上位机 CLI** | `btd/`、`configd/`、`duckctl/`、`duck-ble/`。四个包合计 32 个文件，详见 CSV | `duckctl` 与 `btd` 共享 BLE 线协议，`configd` 处理网络和系统配置。确认客户是否用手机或上位机首次配网、鉴权、查状态和更新。WonderDuck Studio 的网络页、`extensions/network/` 及 PS3 手柄蓝牙配对是不同调用链。[BLE 路由](../../btd/src/route.rs#L509) · [上位机](../../duckctl/src/main.rs) · [Wi-Fi 服务](../../extensions/network/wifi-manager.service) |
| **B3 HF 账户、云端会合与 TURN** | `mediad/src/relay.rs`、`turn.rs` 共 81,145 B，另涉及 `updater/src/account.rs`、两个 CLI 的账户命令、浏览器远程模式 | 两个 WonderDuck 启动器均传 `--no-remote`，局域网 Studio 使用本地信令。当前 TURN 刷新仍会启动，若存在设备令牌则可访问代理，通用 `mediad.service` 仍支持远程模式。若产品仅需 LAN，先验证无公网注册、TURN、STUN 时的两板预览，再撤掉账户路径。当前工作树刚修过媒体功能，保留本地 WebRTC 及控制数据通道。[RK3566](../../scripts/run-web-camera.sh#L99) · [UNO Q](../../deploy/unoq/camera-launch#L64) · [TURN 启动](../../mediad/src/main.rs#L353) · [Studio 预览](../../extensions/wonderduck_studio/console/web/src/media-preview.js#L116) |
| **B4 上游摄像控制台、主动外推、鸭子检测** | 分开评估 `mediad/webclient/index.html`（88,667 B）、`mediad/src/web.rs`、`stream.rs` 及独立 H.264 分支、`detect.rs` | 内置页面与 Studio 是两个前端，内置 HTTP 服务还提供 PNG 快照。Studio 未调用主动外推，但 LAN SDK 仍可调用 `media.stream`，且此路径刚增加回归。旧鸭子检测默认关闭，仍有通知消费者。分别确认外部网页、SDK 与检测需求。保留 Studio 的帧接口、RKNN/NCNN 检测及 RK3566 自动曝光。[HTTP 路由](../../mediad/src/web.rs#L91) · [外推入口](../../mediad/src/session.rs#L203) · [Studio 检测](../../extensions/wonderduck_studio/webpadd/src/object_detection.rs) |
| **B5 轮式模式与 Dynamixel 兼容** | 分开评估 `Roller` 模式及 `robot.setMode`、手柄/网页运动映射，以及 `duck-control/src/bus.rs` 的 Dynamixel 单缺件自动换 ID 逻辑 | RK 样机配置为 HX/Walk。源码默认支持 Dynamixel，设备配置可以覆盖，Roller 仍可通过公开接口选择。先盘点其他硬件、替换舵机售后流程及客户参数文件。只退役自动换件时，保留正常总线读写。[模式定义](../../robotd-params/src/lib.rs#L874) · [自动换件](../../duck-control/src/bus.rs#L290) · [手柄适配](../../padd/src/main.rs#L622) |
| **B6 多机及物理仿真** | `duck-ether/`、`duck-control/src/sim.rs` 与 `robotd --sim` | 前者给模拟多机提供无线广播，后者通过 TCP 连接物理模拟器。即使退役两者，也应保留 `--fake`。现有无硬件策略并发和舵机回归直接用它。[模拟广播](../../duck-ether/src/main.rs) · [后端选择](../../robotd/src/main.rs#L2348) |
| **B7 多机合唱** | `robotd/src/chorale.rs`、`sounds/src/chorale/`、合唱乐谱、BLE 信标和对应 IPC | `chorale.accept` 默认关，仍有运行时实现和本地 RPC。确认是否保留多机演示。退役后仍需普通播音、嘴部声音和提示音。[配置](../../robotd-params/src/lib.rs#L691) · [编排](../../robotd/src/chorale.rs) · [信标](../../btd/src/chorale.rs) |
| **B8 特雷门和多区 ToF** | `robotd/src/theremin.rs`、`tof/`（23 文件，1,328,665 B，含传感器驱动）和相关监控命令 | 特雷门默认关，WebRTC 仍允许调用。多区深度流也有 CLI 监控消费者，先确认硬件和诊断支持。普通单区避障另有实现，应独立保留。[特雷门](../../robotd/src/theremin.rs#L216) · [协议入口](../../mediad/src/route.rs#L74) · [单区避障](../../robotd/src/obstacle.rs#L224) |
| **B9 抚摸识别** | `pet-detect/`、`robotd` 的分类线程、模型及独立诊断命令 | 默认关闭，需启用音频并存在分类模型。它仍是 `robotd` 的编译依赖。确认是否保留触摸互动后，再移除调用链与旧包清单中的必需项。[默认值](../../robotd-params/src/lib.rs#L837) · [运行入口](../../robotd/src/main.rs#L5315) |
| **B10 HF 模型目录** | `updater/src/policy.rs` 的目录/搜索和下载、`scripts/seed-policies.sh`、旧 CLI 及 BLE 命令 | Studio 使用 Hiwonder 模型来源，旧装机流程仍用 HF 做首装。确认新装机能完全通过 WonderDuck 补齐默认模型，保留本地 ONNX、模型管理与回退能力。[旧初装](../../scripts/seed-policies.sh#L53) · [Studio 来源](../../extensions/wonderduck_studio/console/app/models/online_update.py#L37) |
| **B11 对外兼容入口** | Studio 的 `webpadd/web/voice.js`、`webpadd/src/voice.rs` 与 `/voice-message`，旧 targets API | 当前首页加载 13 个已注册 JS 中的 12 个，余下 `voice.js` 仍公开，语音接口本轮之前刚做过修复和 HTTP 验证。需要兼容旧页面或 SDK 时保留。A1 的删除不要求删除 targets API。[语音路由](../../extensions/wonderduck_studio/webpadd/src/main.rs#L683) · [targets API](../../extensions/wonderduck_studio/console/server.py#L611) |
| **B12 板级研发和调查材料** | `scripts/rk3566*` 10 项共 34,735 B，`deploy/rk3566/imx219-binning.patch` 5,484 B，UNO Q 反馈调查记录 30,299 B | 语音工具有各自手工入口及共享库，先确认工厂和开发人员是否还用。摄像补丁暂无仓内自动应用方，需核外部镜像工程。反馈记录可移到维护文档目录，并保留固件实现旁的相对链接。[语音实现](../../scripts/rk3566_voice.py) · [内核补丁](../../deploy/rk3566/imx219-binning.patch) · [调查记录](../../deploy/unoq/firmware/feedback-investigation.md) |

## 容易误删的文件

- **C1 · 两个 3D 模型。** 两份 GLB 合计 166,336,856 B，约占本次盘点文件字节的 93%。基础模型有 70 个网格，带翼版本有 80 个，查看器根据硬件版本选择。它们是目前最大的仓库体积来源。如果目的是瘦身，应另做几何/纹理压缩与双机显示验收。[模型选择](../../extensions/wonderduck_studio/console/web/src/robot-viewer.js#L235)
- **C2 · 54 个提示音。** 其中 18 个由运行包收录，36 个数字和字母音按字符动态读取。全仓文本检索单个音频文件名很容易漏掉这条路径。`sounds/` 的乐谱还通过 Rust 宏编译期嵌入。[发布清单](../../scripts/runtime_release.py#L71) · [播报程序](../../scripts/network_announcement.py#L20) · [乐谱](../../sounds/src/chorale/mod.rs)
- **C3 · 共有实现与许可证。** 主仓和 Studio 的 `imu_gyro_gains.py` 内容完全相同（5,806 B），两个可独立交付的调用方都按本目录加载。若要去重，应先确定两边使用的共享包或同步机制。Apache/LGPL 文本也有相同副本，分别用于授权声明与网页下载。Studio 的 `console/reference/` 三份资源由运行路径使用，`debug/` 的独立入口和包装也仍有消费者。[主仓 IMU](../../scripts/imu-live.py#L45) · [Studio IMU](../../extensions/wonderduck_studio/console/vendor/imu/imu-live.py#L35)
- **C4 · 双平台入口及动态输入。** RK3566 和 UNO Q 的相机启动器、UNO Q 的相机/音频/固件适配、`extensions/network/`、`policies/` 模型入口和 `robotd/tests/fixtures/*.onnx` 均有用途。`deploy/unoq/firmware/rpclite/parse_packet.txt` 是构建时读取的源码补丁。`robotd/assets/identified-robot.xml` 是视觉跟踪编译期输入。保留当前未跟踪的 6 个源码和测试文件，逐文件表已标注。[固件构建](../../deploy/unoq/firmware/build.py#L60) · [跟踪几何](../../robotd/src/coordinated_tracking.rs#L39)

## D · 开发说明与本机构建缓存

- 修正指向仓库中不存在脚本的文字。涉及 `scripts/board-test.sh`、`cross-sysroot.sh`、`ci-cross-deps.sh`、`dev-push.sh`、`publish-console.sh`、`provision-board.sh`，以及根清单对 `xtask package`/旧 release workflow 的描述。能映射到 WonderDuck 现有工具的写出实际命令，其余标注为外部镜像工程或补齐工具。当前仓库确实存在的 `setup-board.sh`、`setup-gstreamer.sh` 等仍被旧链调用。[交叉编译说明](../../.cargo/config.toml#L19) · [媒体编译](../../mediad/Cargo.toml#L26) · [页面发布](../../mediad/webclient/index.html#L394) · [装机](../../scripts/provision.sh#L125)
- 本地磁盘的主要可再生成内容是主仓 `target/debug/` 约 20 GiB、`target/aarch64-unknown-linux-gnu/` 约 3.7 GiB、Studio `webpadd/target/` 约 6.1 GiB。释放它们减少开发机占用，清理后下一次构建会重新编译。主仓 `target/` 还存放审查报告，安装目录下还可能有声音、发布程序和运行设置，应按子目录处理。Studio 网页 `build/` 是打包输入，在确认可重新构建后再清理。
- 盘点 `scripts`、`deploy` 下的 24 个未跟踪 Python 缓存，共 384,462 B。19 个有对应源码。其余 5 个在原目录没有源码，包括 `managed_cross_build`、`tof-distance-test`、`imu-i2c-calibrate`、`imu-i2c-probe`、`imu_accel_calibration`。如需追溯旧构建或标定工具，先归档这些历史散件。这些字节不计入源码删除收益。

## 建议的实施顺序

1. **源码卫生。** A1/A2 在 Studio 单独提交，A3/A4 在主仓单独提交。保留 vendor 来源和许可证，随后更新主仓的 Studio 子模块指针。将缺失工具的文档修正在独立提交中，便于核对。
2. **先确定两条支持边界。** 确认仍支持哪些 `/opt/robot/daemon` 旧镜像或客户，以及是否承诺 BLE 上位机和 HF 公网远控。B1–B4 的答案会决定最多的跨库清理工作。CSV 按组筛选能看到相关文件，每组仍有跨目录接口，不能把筛选结果直接当作批量删除命令。
3. **按功能裁剪。** 优先一次关闭一项选配功能，再从 CLI、IPC 路由、板级配置、服务 unit 和发布清单向实现收缩。涉及控制与传感器的 B5–B9 分开做，保留 `--fake` 回归。每批运行主工作区和独立 webpadd 测试、Studio 后端测试和双入口 Vite 构建。涉及图像、固件、音频或总线的变更再做 RK3566/UNO Q 的对应功能验收。

本次在工作仓库新增本报告和 CSV，删除试验均在临时副本中进行。

