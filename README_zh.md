<div align="center">

<img src="./docs/media/hero-wonderduck.jpg" alt="幻尔科技 WonderDuck 全栈开源双足机器鸭" width="100%" />

# WonderDuck

**面向强化学习与具身智能的国产全栈开源 15 自由度双足机器鸭**

[![License: Apache-2.0](https://img.shields.io/badge/Code-Apache--2.0-blue.svg)](LICENSE)
[![Hardware: CC BY-NC-SA 4.0](https://img.shields.io/badge/Hardware%20%26%203D-CC%20BY--NC--SA%204.0-orange.svg)](https://github.com/Hiwonder/wonderduck_hardware)
[![Rust Runtime](https://img.shields.io/badge/Runtime-Rust%20%2B%20ONNX-000000.svg?logo=rust)](#仓库模块架构)
[![Platform](https://img.shields.io/badge/Hardware-RK3566%20%2B%20AT32-green.svg)](#核心硬件与规格参数)
[![RL Stack](https://img.shields.io/badge/RL-MuJoCo%20Warp%20%2B%20PPO-FF7A2F.svg)](https://github.com/Hiwonder/wonderduck_rl)
[![Online Simulator](https://img.shields.io/badge/在线仿真器-立即体验-brightgreen.svg)](https://wonderrl.hiwonder.com.cn/WonderDuck/Simulator/)

[**体验在线仿真器**](https://wonderrl.hiwonder.com.cn/WonderDuck/Simulator/) · [**天猫官方购买**](https://detail.tmall.com/item.htm?id=1098489279281) · [**国内产品官网**](https://hiwonder.com.cn/product-detail/WonderDuck.html) · [**海外官网**](https://www.hiwonder.com/products/wonderduck) · [**中文社区**](https://forum.hiwonder.com.cn/)

[English](README.md) | **简体中文**

</div>

---

## 产品理念

具身智能与双足强化学习，不应被封闭的黑盒硬件或高昂的科研门槛阻挡。**WonderDuck** 从设计第一天起就坚持一个理念：**成品交付、开箱即用，同时把从结构、硬件、固件到训练栈的每一层真正彻底开源。**

我们不卖需要折腾几天的散件包，而是交付一台出厂即完成标定与预置动作的整机；与此同时，完全开放 **3D 结构图纸、PCB 原理图、板端 Rust 实时控制系统、Web 调试控制台以及基于 MuJoCo Warp 的强化学习训练工程**。开发者和高校师生既能在几分钟内开箱上手、在浏览器中体验策略，也能自主训练全新步态与动作，并将 `.onnx` 策略无缝部署到真实机器鸭上。

---

## 核心卖点与技术优势

- **异构双脑架构（RK3566 + AT32）**：自研四核 **RK3566 Cortex-A55** Linux 主控（集成 `1 TOPS NPU`、WebRTC 实时图传、RKNN 视觉推理与 ONNX 策略运行）协同 **AT32** 实时协处理器，专职高频串行总线舵机通信与双六轴 IMU 姿态融合。
- **15 自由度高精双足驱动**：全身关键关节采用 **HX-08LCM** 空心杯磁编码智能总线舵机（`8 kg·cm` 扭矩、`0.06 s/60°` 响应、不锈钢齿轮、金属主副舵盘）+ **HTS-01A** 微型高速总线舵机，配合**双轴支撑硬质铝合金承重框架**与防滑硅胶脚垫，经得起强化学习实机测试的反复跌倒冲击。
- **完整 Sim-to-Real 闭环**：基于 MuJoCo Warp 与 PPO，通过 [wonderduck_rl](https://github.com/Hiwonder/wonderduck_rl) 或零代码 **WonderRL 桌面端**完成并发训练与训练后仿真验证，导出 `.onnx` 即可经 [WonderDuck Studio](https://github.com/Hiwonder/wonderduck_studio) 上传真机按 `50 Hz` 运行（另提供[在线浏览器仿真器](https://wonderrl.hiwonder.com.cn/WonderDuck/Simulator/)供快速体验内置动作）。
- **多模态感知与端侧 AI**：集成 `800 万像素` 广角摄像头（IMX219）、`TOF200C`（VL53L0X，最远 `2 m`）激光测距传感器、内置麦克风与扬声器，支持 YOLO26n 目标识别、视觉跟随/巡线、测距避障与语音交互。
- **免安装 Web 控制台 & App**：开机连上 Wi-Fi 即可打开 **WonderDuck Studio**（`http://<设备IP>:8090`），实时查看 3D IMU 姿态、WebRTC 图传、在线调试舵机、编辑动作组、一键切换 ONNX 策略与 OTA 升级；配套 Android/iOS 手机 App 与手柄控制。
- **不是开源一部分，而是全栈开源**：整机成品发货、无需组装；结构件、原理图、板端控制、前端控制台与 RL 训练工程全部公开可查、协同演进。

---

## 实机动作演示

以下动作均直接运行在实体 WonderDuck 机器鸭上，涵盖动态平衡行走、自主摔倒起身、踢球以及喙部抓取等预置与训练策略：

<table>
  <tr>
    <td align="center" width="50%">
      <img src="./docs/media/motion-walking.gif" alt="WonderDuck 动态行走" width="100%" /><br />
      <b>动态双足行走</b><br />
      <sub>50 Hz 闭环控制 · 全向速度与头部姿态跟踪</sub>
    </td>
    <td align="center" width="50%">
      <img src="./docs/media/motion-fall-recovery.gif" alt="WonderDuck 摔倒自主起身" width="100%" /><br />
      <b>摔倒自主起身</b><br />
      <sub>支持俯卧、仰卧、侧卧等多种姿态自主恢复站立</sub>
    </td>
  </tr>
  <tr>
    <td align="center" width="50%">
      <img src="./docs/media/motion-ball-kicking.gif" alt="WonderDuck 动态踢球" width="100%" /><br />
      <b>动态踢球</b><br />
      <sub>单腿动态支撑平衡 · 支持左/右脚循环踢球策略</sub>
    </td>
    <td align="center" width="50%">
      <img src="./docs/media/motion-object-grasping.gif" alt="WonderDuck 喙部抓取物体" width="100%" /><br />
      <b>喙部抓取物体</b><br />
      <sub>下蹲配合嘴部精准啄取并起身（标配 35 mm EVA 骰子）</sub>
    </td>
  </tr>
</table>

### 官方视频与技术专栏

<div align="center">

[![WonderDuck 官方发布演示视频](https://i.ytimg.com/vi/tiY8MkiwefY/maxresdefault.jpg)](https://www.youtube.com/watch?v=tiY8MkiwefY)

*点击观看 WonderDuck 官方发布与实机演示视频（YouTube）*

</div>

- **国内视频主页**：[幻尔科技 Bilibili 官方频道](https://space.bilibili.com/470819482)
- **YouTube 专题视频**：[发布总览](https://www.youtube.com/watch?v=tiY8MkiwefY) · [为什么 WonderDuck 抓取这么稳？](https://www.youtube.com/watch?v=Abi70oFPnNg) · [舵机性能为什么决定双足强化学习上限](https://www.youtube.com/watch?v=iJJosiVP4Yg) · [踢球策略训练演示](https://www.youtube.com/watch?v=-IWX_yf1CeM)
- **工程专栏文章**：[全栈自研！幻尔 WonderDuck 凭什么与众不同？](https://forum.hiwonder.com.cn/t/wonderduck/1521) · [How WonderDuck Learns to Walk (EN)](https://www.hiwonder.com/blogs/news/wonderduck)

---

## 在线浏览器仿真器（免安装即开即玩）

直接在浏览器中**快速体验**官方内置的行走、踢球、坐立与拾取策略，无需安装软件或独立显卡（自行训练新策略后的仿真验证请在 **WonderRL 桌面端** 或 `wonderduck_rl` 中完成）：

- **国内版在线仿真器**：https://wonderrl.hiwonder.com.cn/WonderDuck/Simulator/
- **海外英文版在线仿真器**：https://wonderrl.hiwonder.com/WonderDuck/Simulator/

<table>
  <tr>
    <td align="center" width="50%">
      <a href="https://wonderrl.hiwonder.com.cn/WonderDuck/Simulator/">
        <img src="./docs/media/simulator-title-en.jpg" alt="WonderDuck 在线仿真器" width="100%" />
      </a><br />
      <sub>浏览器在线仿真器首页</sub>
    </td>
    <td align="center" width="50%">
      <a href="https://wonderrl.hiwonder.com.cn/WonderDuck/Simulator/">
        <img src="./docs/media/simulator-arena-en.jpg" alt="WonderDuck MuJoCo WASM 实时物理场" width="100%" />
      </a><br />
      <sub>浏览器内 MuJoCo 物理引擎 + 50 Hz ONNX 策略控制</sub>
    </td>
  </tr>
</table>

---

## WonderDuck 全栈开源生态

本仓库（`Hiwonder/wonderduck`）是机器人的**板端核心运行时与控制中枢**。整个 WonderDuck 生态由 4 个紧密协同的开源仓库与在线/桌面工具组成：

| 组件 | 仓库 / 入口 | 定位与职责 | 开源协议 |
| :--- | :--- | :--- | :--- |
| **板端控制运行时** | **[Hiwonder/wonderduck](https://github.com/Hiwonder/wonderduck)** *（本仓库）* | Rust 实时主控守护进程 `robotd`、ONNX 策略推理、总线舵机驱动、双 IMU/BLE/手柄/ToF/WebRTC | Apache-2.0 |
| **Web 控制台 (Studio)** | **[Hiwonder/wonderduck_studio](https://github.com/Hiwonder/wonderduck_studio)** | Web 控制台（`:8090`）：运动控制、3D IMU 标定、舵机调试、动作编辑与 `.onnx` 模型部署 *（子模块）* | AGPL-3.0 |
| **强化学习训练工程** | **[Hiwonder/wonderduck_rl](https://github.com/Hiwonder/wonderduck_rl)** | MuJoCo Warp + `mjlab` + `rsl_rl` PPO 训练、BAM 执行器建模、任务配置与 ONNX 导出 | Apache-2.0 |
| **开源硬件与结构** | **[Hiwonder/wonderduck_hardware](https://github.com/Hiwonder/wonderduck_hardware)** | 全套 45 个 3D 打印 STL 零件（躯干/头部/颈部/双腿）及 RK3566 扩展板/电源板 PCB 原理图 | CC BY-NC-SA 4.0 |
| **在线浏览器仿真器** | **[wonderrl.hiwonder.com.cn](https://wonderrl.hiwonder.com.cn/WonderDuck/Simulator/)** | 免安装浏览器快速体验内置动作策略（[海外英文版](https://wonderrl.hiwonder.com/WonderDuck/Simulator/)） | — |
| **WonderRL 桌面端** | **Windows / macOS / Linux** *（下方直链）* | 零代码可视化强化学习训练、训练后仿真验证与模型导出工作台 | — |

```mermaid
flowchart LR
    HW["wonderduck_hardware<br/>(3D 结构件 + PCB 原理图)"] --> Robot["WonderDuck 实体机器鸭<br/>(15 自由度 · RK3566 + AT32)"]
    Sim["在线浏览器仿真器<br/>(免安装快速体验内置策略)"] -.->|"了解机器鸭能力"| Robot
    RL["wonderduck_rl / WonderRL 桌面端<br/>(MuJoCo Warp PPO 训练与仿真验证)"] -->|"上传 *.onnx"| Studio["wonderduck_studio<br/>(Web 控制台 :8090)"]
    Studio <-->|"JSON-RPC / WebRTC"| Runtime["wonderduck<br/>(板端 Rust robotd · 50 Hz)"]
    Runtime --> Robot
```

---

## 四色外观、核心硬件与开箱清单

<div align="center">
  <img src="./docs/media/color-lineup.jpg" alt="WonderDuck 四种配色：白色、黄色、黑色、蓝色" width="100%" />
  <p><em>提供黄、白、黑、蓝四种模块化 3D 打印外观配色，<b>成品整机发货、开箱即用</b>。</em></p>
</div>

<table>
  <tr>
    <td align="center" width="50%">
      <img src="./docs/media/hw-rk3566.jpg" alt="自研 RK3566 主控核心板" width="100%" /><br />
      <b>自研 RK3566 主控核心板</b><br />
      <sub>四核 Cortex-A55 Linux · 1 TOPS NPU · 1 GB 内存 · 32 GB microSD</sub>
    </td>
    <td align="center" width="50%">
      <img src="./docs/media/hw-at32.jpg" alt="AT32 协处理器与供电板" width="100%" /><br />
      <b>AT32 协处理器与供电管理板</b><br />
      <sub>实时舵机总线轮询 · 双 IMU 姿态融合 · 7–12V 宽压输入</sub>
    </td>
  </tr>
  <tr>
    <td align="center" width="50%">
      <img src="./docs/media/hw-servos.jpg" alt="HX-08LCM 空心杯磁编码总线舵机" width="100%" /><br />
      <b>HX-08LCM 空心杯磁编码总线舵机</b><br />
      <sub>磁编码反馈 · 8 kg·cm 扭矩 · 0.06 s/60° · 不锈钢齿轮与金属舵盘</sub>
    </td>
    <td align="center" width="50%">
      <img src="./docs/media/hw-frame.jpg" alt="双轴支撑铝合金承重框架" width="100%" /><br />
      <b>双轴支撑金属承重框架</b><br />
      <sub>双轴轴承固定减少虚位 · 抗跌落冲击</sub>
    </td>
  </tr>
</table>

<div align="center">
  <img src="./docs/media/unboxing-wonderduck.jpg" alt="WonderDuck 开箱清单" width="88%" />
  <p><em><b>随箱清单：</b>WonderDuck 整机 · 8.4 V 2 A 充电器 · 读卡器 · 35 mm EVA 骰子 · 配件包 · 产品单页</em></p>
</div>

### 详细硬件参数

| 项目 | 参数详情 |
| :--- | :--- |
| **产品名称** | WonderDuck 国产全开源双足机器鸭 |
| **整机尺寸与重量** | `158.6 × 143.9 × 285.8 mm` · `815 g`（包装：`283 × 205 × 165 mm`，约 `1.2 kg`） |
| **主体材质与外观** | 硬质铝合金承重框架 + 模块化 3D 打印外壳（黄 / 白 / 黑 / 蓝四色可选） |
| **自由度** | `15 自由度` |
| **关节舵机** | `HX-08LCM` 空心杯磁编码智能总线舵机（`8 kg·cm`、`0.06 s/60°`、不锈钢齿轮、金属舵盘）+ `HTS-01A` 微型高速总线舵机 |
| **主控系统** | 四核 `RK3566` Cortex-A55（`1 TOPS NPU`、`1 GB` 内存 + `32 GB` microSD 卡），运行 Linux |
| **协处理器** | `AT32` 协处理器，负责高频舵机总线通信与传感器同步 |
| **传感器与音频** | `800 万像素` 高清广角摄像头（IMX219）、双 `QMI8658` 六轴 IMU（躯干 + 头部）、`TOF200C` 激光测距（最远 `2 m`）、麦克风 & 扬声器 |
| **电池与充电** | `7.4 V 2200 mAh 10C` 高倍率锂聚合物电池，标配 `8.4 V 2 A` 充电器 |
| **通信与软件** | Wi-Fi、BLE、WebRTC 图传；WonderDuck Studio Web 控制台（`:8090`）、Android / iOS App、手柄、WonderRL 桌面端 |

---

## 购买渠道、教程资料与软件下载

### 购买链接

| 区域 | 购买渠道 | 入口 |
| :--- | :--- | :--- |
| **国内现货** | **天猫幻尔官方旗舰店（WonderDuck 专属链接）** | **[天猫立即购买](https://detail.tmall.com/item.htm?id=1098489279281)** · **[幻尔天猫旗舰店首页](https://huaner.tmall.com)** |
| **国内官网** | **幻尔科技官方产品页（介绍 / 视频 / FAQ）** | **[hiwonder.com.cn/product-detail/WonderDuck.html](https://hiwonder.com.cn/product-detail/WonderDuck.html)** |
| **海外商城** | **Hiwonder Global Store** | **[hiwonder.com/products/wonderduck](https://www.hiwonder.com/products/wonderduck)** |

### 资料文档、社区与配套软件

- **课程与资料中心**：[幻尔科技在线课程与资料](https://hiwonder.com.cn/course.html) · [海外英文 Wiki 文档](https://wiki.hiwonder.com/projects/WonderDuck/en/latest/)
- **技术交流社区**：[Hiwonder 中文社区](https://forum.hiwonder.com.cn/) · [Hiwonder Global Forum (EN)](https://forum.hiwonder.com/)
- **国内代码镜像**：[Gitee 官方仓库](https://gitee.com/hiwonder_official/wonderduck)
- **WonderRL 桌面强化学习软件下载**：
  - **国内高速下载（阿里云深圳）**：[Windows 安装包 (.exe)](https://wonder-hub.oss-cn-shenzhen.aliyuncs.com/wonderrl/releases/latest/WonderRL-windows-x64.exe) · [macOS Apple Silicon (.dmg)](https://wonder-hub.oss-cn-shenzhen.aliyuncs.com/wonderrl/releases/latest/WonderRL-macos-arm64.dmg) · [Linux (.deb)](https://wonder-hub.oss-cn-shenzhen.aliyuncs.com/wonderrl/releases/latest/WonderRL-linux-x64.deb)
  - **海外下载（阿里云美东）**：[Windows (.exe)](https://hiwonder-overseas.oss-us-east-1.aliyuncs.com/wonderrl/releases/latest/WonderRL-windows-x64.exe) · [macOS (.dmg)](https://hiwonder-overseas.oss-us-east-1.aliyuncs.com/wonderrl/releases/latest/WonderRL-macos-arm64.dmg) · [Linux (.deb)](https://hiwonder-overseas.oss-us-east-1.aliyuncs.com/wonderrl/releases/latest/WonderRL-linux-x64.deb)

---

## 仓库模块架构

本仓库为 Rust Workspace，包含机器人板端各守护进程、驱动模块与调试工具：

| 目录 / Crate | 功能说明 |
| :--- | :--- |
| `robotd/`、`duck-control/` | 机器人控制核心守护进程、ONNX 策略推理主循环、舵机总线与传感器采集 |
| `robotd-params/`、`kinematics/`、`odometry/` | `robotd` 启动参数校验与默认配置、运动学定义、里程计估计 |
| `mediad/`、`uyvy/`、`duck-detect/`、`pet-detect/` | 摄像头 UYVY 转 RGB、麦克风/音频处理、WebRTC 推流与 RKNN NPU 目标检测 |
| `btd/`、`duck-ble/`、`padd/`、`pad-imu/` | 低功耗蓝牙 GATT JSON-RPC 通信协议与无线手柄控制映射 |
| `configd/`、`tof/`、`sounds/`、`duck-ipc-proto/` | Wi-Fi 与设备标识服务、ToF 测距（`tofd`）、提示音管理与服务间 IPC 契约 |
| `updater/`、`robotctl/`、`duckctl/` | 带签名校验与回滚保护的 OTA 更新器（`updaterd`）以及本机 / BLE CLI 工具 |
| `extensions/wonderduck_studio/` | Git 子模块，指向 [WonderDuck Studio](https://github.com/Hiwonder/wonderduck_studio)（`:8090` 控制台与 `webpadd`） |
| `deploy/`、`scripts/` | Systemd 服务配置、`robotd.toml`、`updater.toml`、RK3566 / UNO Q 配置及装机更新脚本 |

---

## TODO

- [ ] 
- [ ] 
- [ ] 

---

## 更新与部署

以下两种更新方式均适用于已烧录并完成配置的设备。更新前，先在 Studio 的「网络管理 → 局域网模式」中将机器人连接到可访问互联网的可信 Wi-Fi 网络。

### Studio 0.2.0 及以上

在 Studio 打开「系统设置 → 软件版本 → 检查更新」。确认版本后开始更新。页面显示下载进度、安装状态，以及安装或启动失败后的恢复结果。

### Studio 0.2.0 之前的版本

通过设备终端更新。先在 Studio 点击「休息」并等待完成，然后在设备终端执行以下命令。

```bash
python3 <(curl -fsSL --connect-timeout 10 https://gitee.com/hiwonder_official/wonderduck/raw/main/scripts/update.py) --lang zh
```

选择 **2（Gitee）**。输入版本号，或直接回车安装最新正式版。

安装时会覆盖开机启动配置，保留设备标定、模型和动作组。如果本地文件与新版本冲突，更新会停止并提示，原文件会保留。处理问题后可重新执行更新命令。

## 在电脑上交叉编译

x86-64 Ubuntu 20.04 与 x86-64 WSL 2 Ubuntu 使用同一套交叉编译命令。构建需要一台已配置 WonderDuck 镜像的设备。在电脑上安装 Git、curl、rsync、pkg-config、带 `venv` 的 Python 3、C 编译器和 Node.js 20。在 WSL 2 中，请在 Ubuntu 的 Bash 终端执行命令，并将仓库克隆到 Linux 家目录。

```bash
git clone --branch develop --recurse-submodules https://gitee.com/hiwonder_official/wonderduck.git
cd wonderduck
```

安装 Rust、ARM64 目标、cargo-zigbuild 和 Zig。

```bash
curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh -s -- -y --profile minimal
. "$HOME/.cargo/env"
rustup toolchain install 1.99.0 --profile minimal
rustup target add aarch64-unknown-linux-gnu --toolchain 1.99.0
cargo +1.99.0 install cargo-zigbuild --version 0.23.4 --locked
build_env="$HOME/.local/share/wonderduck-build"
python3 -m venv "$build_env"
"$build_env/bin/pip" install ziglang==0.14.1
ln -sf "$("$build_env/bin/python" -c 'import pathlib, ziglang; print(pathlib.Path(ziglang.__file__).parent / "zig")')" "$build_env/bin/zig"
export PATH="$build_env/bin:$PATH" CARGO_ZIGBUILD_PYTHON_PATH="$build_env/bin/python"
```

将示例 IP 改为设备 IP，复制设备上的 ARM64 `libudev`，然后编译程序和网页：

```bash
robot=wonderduck@192.0.2.1
sysroot="$HOME/.local/share/wonderduck-sysroot"
mkdir -p "$sysroot/lib/aarch64-linux-gnu" "$sysroot/usr/lib/aarch64-linux-gnu/pkgconfig"
scp "${robot}:/lib/aarch64-linux-gnu/libudev.so.1" "$sysroot/lib/aarch64-linux-gnu/libudev.so"
cat > "$sysroot/usr/lib/aarch64-linux-gnu/pkgconfig/libudev.pc" <<'EOF'
prefix=/usr
libdir=/lib/aarch64-linux-gnu
includedir=/usr/include
Name: libudev
Description: Library to access udev device information
Version: 245
Libs: -L${libdir} -ludev
Cflags: -I${includedir}
EOF
export PKG_CONFIG_SYSROOT_DIR="$sysroot"
export PKG_CONFIG_LIBDIR="$sysroot/usr/lib/aarch64-linux-gnu/pkgconfig"
export PKG_CONFIG_ALLOW_CROSS=1
cargo +1.99.0 zigbuild --release --target aarch64-unknown-linux-gnu.2.31 -p robotd -p padd -p robotctl --bins --locked
cargo +1.99.0 zigbuild --release --target aarch64-unknown-linux-gnu.2.31 --manifest-path extensions/wonderduck_studio/webpadd/Cargo.toml --bin webpadd --locked
npm ci --prefix extensions/wonderduck_studio/console/web
npm run build --prefix extensions/wonderduck_studio/console/web
```

部署本机编译结果前，先在 Studio 点击「休息」并等待完成，再回到电脑上用于编译的终端执行以下命令。源码同步只包含 Git 已跟踪的文件。部署会覆盖程序文件，并保留设备上的模型、动作组、标定和 `/etc/robot`。

```bash
(
set -euo pipefail
test -s extensions/wonderduck_studio/console/web/build/index.html
test -s extensions/wonderduck_studio/console/web/build/debug.html
ssh "$robot" 'sudo systemctl stop robotd'
git ls-files scripts/ assets/prompt-sounds/network/ | rsync -a --files-from=- ./ "${robot}:/home/wonderduck/wonderduck/"
git -C extensions/wonderduck_studio ls-files console/ webpadd/web/ | rsync -a --files-from=- extensions/wonderduck_studio/ "${robot}:/home/wonderduck/wonderduck/extensions/wonderduck_studio/"
rsync -a extensions/wonderduck_studio/console/web/build/ "${robot}:/home/wonderduck/wonderduck/extensions/wonderduck_studio/console/web/build/"
scp target/aarch64-unknown-linux-gnu/release/{robotd,padd,robotctl} extensions/wonderduck_studio/webpadd/target/aarch64-unknown-linux-gnu/release/webpadd "${robot}:/home/wonderduck/wonderduck/target/release/"
scp assets/prompt-sounds/*.wav "${robot}:/home/wonderduck/wonderduck/target/prompt-sounds/"
ssh "$robot" 'sudo systemctl restart wonderduck-prompt-sounds && sudo systemctl start robotd'
)
```

如果部署失败，机器人服务可能保持停止。请排除错误后重新部署。如需更新固件、驱动或系统服务配置，请单独操作。若之后安装正式版时提示设备上的本地文件有冲突，请先处理冲突再重试。

## 在实机上编译和部署

在 RK3566 实机上，从 Gitee 更新现有的 `~/wonderduck` 仓库及 Studio 子模块。

```bash
(
set -euo pipefail
cd "$HOME/wonderduck"
test -z "$(git status --porcelain --untracked-files=no --ignore-submodules=all)"
test -z "$(git -C extensions/wonderduck_studio status --porcelain --untracked-files=no)"
git remote set-url origin https://gitee.com/hiwonder_official/wonderduck.git
git fetch --no-tags --no-recurse-submodules origin main
git merge-base --is-ancestor HEAD FETCH_HEAD
git merge --ff-only --no-overwrite-ignore FETCH_HEAD
git submodule sync --recursive
git submodule update --init --recursive --checkout
)
```

如果任一仓库有已跟踪文件的本地修改，或主仓无法快进，命令会停止更新。

首次编译前，安装系统依赖、Rust 1.99.0，以及带 npm 的 ARM64 Node.js 22。[Node.js 下载](https://nodejs.org/en/download)

```bash
sudo apt-get update && sudo apt-get install -y build-essential pkg-config libudev-dev rsync
curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh -s -- -y --profile minimal --default-toolchain 1.99.0
```

将程序和 Studio 网页编译到 `target/native-build`。内存为 1 GB 且未启用交换空间的设备，执行时会启用 2 GiB 临时交换空间并在结束时清理。

```bash
(
set -euo pipefail
cd "$HOME/wonderduck"
. "$HOME/.cargo/env"
export CARGO_TARGET_DIR="$PWD/target/native-build"
export DUCK_REVISION="$(git rev-parse HEAD)"
export CARGO_NET_GIT_FETCH_WITH_CLI=true
if [ "$(awk '/^MemTotal:/ {print $2}' /proc/meminfo)" -le 1048576 ] &&
   [ "$(awk '/^SwapTotal:/ {print $2}' /proc/meminfo)" -eq 0 ]; then
  mkdir -p "$CARGO_TARGET_DIR"
  swap_file=$(mktemp "$CARGO_TARGET_DIR/.swap.XXXXXX")
  trap 'if ! grep -qF "$swap_file" /proc/swaps || sudo swapoff "$swap_file"; then unlink "$swap_file"; fi' EXIT
  fallocate -l 2G "$swap_file"
  sudo chown root:root "$swap_file"
  sudo mkswap "$swap_file"
  sudo swapon "$swap_file"
fi
cargo +1.99.0 build --release --locked -j 1 -p robotd -p padd -p robotctl --bins
cargo +1.99.0 build --release --locked -j 1 --manifest-path extensions/wonderduck_studio/webpadd/Cargo.toml --bin webpadd
cd extensions/wonderduck_studio/console/web
npm ci
./node_modules/.bin/vite build --outDir "$CARGO_TARGET_DIR/web" --emptyOutDir
)
```

编译成功后，在网页点击「休息」并等待完成，再执行下方命令部署程序和网页。此步骤使用系统镜像已有的媒体运行库。

```bash
(
set -euo pipefail
cd "$HOME/wonderduck"
build="$PWD/target/native-build"
for program in robotd padd robotctl webpadd; do test -x "$build/release/$program"; done
test -s "$build/web/index.html"
test -s "$build/web/debug.html"
sudo systemctl stop robotd
install -m 0755 "$build"/release/{robotd,padd,robotctl,webpadd} target/release/
rsync -a --delete "$build/web/" extensions/wonderduck_studio/console/web/build/
install -m 0644 assets/prompt-sounds/*.wav target/prompt-sounds/
sudo systemctl restart wonderduck-prompt-sounds
sudo systemctl start robotd
systemctl is-active robotd
)
```

打开 Studio 验证部署，再清理 `target/native-build` 中的编译产物。

## 恢复状态读取故障

设备状态读取发生串口故障时，机器人会关闭运动控制，尝试恢复通信并逐个确认舵机卸力。如果故障持续，请检查舵机和 MCU 的连接及供电，再重新打开设备状态页；仍无法恢复时请联系技术支持。

## 开源协议

- 本仓库核心运行时源码采用 [Apache-2.0 License](LICENSE) 开源。
- 子模块 `extensions/wonderduck_studio` 采用 AGPL-3.0 协议；[wonderduck_hardware](https://github.com/Hiwonder/wonderduck_hardware) 中的三维结构模型采用 CC BY-NC-SA 4.0 协议。

## 致谢

- [MicroDuck](https://github.com/pollen-robotics/microduck)
- [MjLab](https://github.com/mujocolab/mjlab)
- [MuJoCo](https://github.com/google-deepmind/mujoco)
- [BAM](https://github.com/Rhoban/bam)
