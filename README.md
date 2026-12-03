<div align="center">

<img src="./docs/media/hero-wonderduck.jpg" alt="Hiwonder WonderDuck Open-Source Bipedal Robot" width="100%" />

# WonderDuck

**Fully Open-Source 15-DOF Bipedal Robot for Reinforcement Learning & Embodied AI**

[![License: Apache-2.0](https://img.shields.io/badge/Code-Apache--2.0-blue.svg)](LICENSE)
[![Hardware: CC BY-NC-SA 4.0](https://img.shields.io/badge/Hardware%20%26%203D-CC%20BY--NC--SA%204.0-orange.svg)](https://github.com/Hiwonder/wonderduck_hardware)
[![Rust Runtime](https://img.shields.io/badge/Runtime-Rust%20%2B%20ONNX-000000.svg?logo=rust)](#repository-architecture)
[![Platform](https://img.shields.io/badge/Hardware-RK3566%20%2B%20AT32-green.svg)](#hardware--specifications)
[![RL Stack](https://img.shields.io/badge/RL-MuJoCo%20Warp%20%2B%20PPO-FF7A2F.svg)](https://github.com/Hiwonder/wonderduck_rl)
[![Online Simulator](https://img.shields.io/badge/Browser%20Sim-Try%20Live%20Demo-brightgreen.svg)](https://wonderrl.hiwonder.com/WonderDuck/Simulator/)

[**Try Browser Simulator**](https://wonderrl.hiwonder.com/WonderDuck/Simulator/) · [**Buy WonderDuck**](https://www.hiwonder.com/products/wonderduck) · [**Official Wiki**](https://wiki.hiwonder.com/projects/WonderDuck/en/latest/) · [**Watch Launch Video**](https://www.youtube.com/watch?v=tiY8MkiwefY) · [**Community Forum**](https://forum.hiwonder.com/)

**English** | [简体中文](README_zh.md)

</div>

---

## Product Philosophy

True embodied AI shouldn't stay locked inside closed black-box hardware or fragile lab prototypes. **WonderDuck** was engineered around a single conviction: **developers, researchers, and students deserve a bipedal robot that works out of the box yet opens every layer of its engineering stack.**

Unlike toy kits that hide firmware or research platforms that cost tens of thousands of dollars, WonderDuck ships **fully assembled and factory-calibrated** while open-sourcing its **3D mechanical CAD, PCB schematics, onboard Rust real-time runtime, web debugging console, and GPU-accelerated MuJoCo Warp reinforcement learning pipeline**. You can unbox it in minutes, test policies in your browser, train new behaviors on a GPU, and deploy ONNX models straight to the physical robot at 50 Hz.

---

## Why WonderDuck: Key Advantages & Highlights

- **Heterogeneous Dual-Brain Architecture (RK3566 + AT32)** — Combines an in-house quad-core **RK3566 Cortex-A55** Linux computer (`1 TOPS NPU`, WebRTC video streaming, RKNN edge vision, ONNX policy inference) with a dedicated **AT32** real-time co-processor for deterministic high-frequency serial bus servo control and dual 6-axis IMU fusion.
- **15-DOF Precision Bipedal Actuation** — Driven by custom **HX-08LCM** coreless magnetic-encoder bus servos (`8 kg·cm` torque, `0.06 s/60°` speed, stainless steel gears, metal servo horns) and an **HTS-01A** micro high-speed bus servo inside a **dual-axis hard aluminum alloy frame** with anti-slip silicone foot pads — tough enough to survive repeated falls during RL training.
- **True Sim2Real Closed Loop** — Train PPO policies across thousands of parallel environments in MuJoCo Warp via [wonderduck_rl](https://github.com/Hiwonder/wonderduck_rl) or the zero-code **WonderRL Desktop** app, validate trained policies inside **WonderRL**'s simulation environment, and drop the exported `.onnx` policy straight onto WonderDuck via [WonderDuck Studio](https://github.com/Hiwonder/wonderduck_studio) (plus an [Online Browser Simulator](https://wonderrl.hiwonder.com/WonderDuck/Simulator/) for quick zero-install hands-on previews).
- **Multimodal Edge AI & Perception** — Integrated `8 MP` wide-angle camera (`IMX219`), `TOF200C` (`VL53L0X`, up to `2 m`) laser ranging sensor, microphone, and speaker — enabling YOLO26n object detection, person/target following, visual line tracking, ToF obstacle avoidance, and voice interaction.
- **Zero-Install Web Console & App Control** — Connect over Wi-Fi to **WonderDuck Studio** (`http://<device-ip>:8090`) for live 3D IMU telemetry, WebRTC FPV camera view, servo debugging, action editing, ONNX policy switching, and one-click OTA updates — plus iOS/Android App and gamepad control.
- **Fully Assembled, Full-Stack Open Source** — Zero assembly required to start playing; every mechanical part, schematic, Rust daemon, and RL reward function is open for research, coursework, and custom modifications.

---

## See WonderDuck in Action

Every movement below runs learned or pre-installed policies directly on the physical hardware — from dynamic bipedal walking and autonomous fall recovery to ball kicking and beak-based object grasping.

<table>
  <tr>
    <td align="center" width="50%">
      <img src="./docs/media/motion-walking.gif" alt="WonderDuck Dynamic Bipedal Walking" width="100%" /><br />
      <b>Dynamic Bipedal Walking</b><br />
      <sub>Omnidirectional velocity & head-pose tracking at 50 Hz</sub>
    </td>
    <td align="center" width="50%">
      <img src="./docs/media/motion-fall-recovery.gif" alt="WonderDuck Autonomous Fall Recovery" width="100%" /><br />
      <b>Autonomous Fall Recovery</b><br />
      <sub>Self-righting from prone, supine, or side falls</sub>
    </td>
  </tr>
  <tr>
    <td align="center" width="50%">
      <img src="./docs/media/motion-ball-kicking.gif" alt="WonderDuck Ball Kicking" width="100%" /><br />
      <b>Dynamic Ball Kicking</b><br />
      <sub>Single-leg balance & recurrent kick policies (left / right)</sub>
    </td>
    <td align="center" width="50%">
      <img src="./docs/media/motion-object-grasping.gif" alt="WonderDuck Beak Object Pickup" width="100%" /><br />
      <b>Beak Object Grasping</b><br />
      <sub>Coordinated squat, beak pickup & recovery with 35 mm EVA dice</sub>
    </td>
  </tr>
</table>

### Official Videos & Engineering Deep-Dives

<div align="center">

[![Watch WonderDuck Launch Video on YouTube](https://i.ytimg.com/vi/tiY8MkiwefY/maxresdefault.jpg)](https://www.youtube.com/watch?v=tiY8MkiwefY)

*Click above to watch the official WonderDuck launch & demo video on YouTube*

</div>

- **Launch & Order Overview**: [WonderDuck is now open for orders (YouTube)](https://www.youtube.com/watch?v=tiY8MkiwefY)
- **Engineering Deep-Dives**:
  - [Why can WonderDuck grab things so easily?](https://www.youtube.com/watch?v=Abi70oFPnNg)
  - [Why the Servo Matters on Reinforcement Learning on Biped Robot](https://www.youtube.com/watch?v=iJJosiVP4Yg)
  - [WonderDuck is learning how to kick](https://www.youtube.com/watch?v=-IWX_yf1CeM)
- **Written Articles**: [How WonderDuck Learns to Walk](https://www.hiwonder.com/blogs/news/wonderduck) · [What Makes WonderDuck Different](https://www.hiwonder.com/blogs/news/wonderduck-different)
- **Official Channels**: [Hiwonder YouTube Channel](https://www.youtube.com/channel/UCsQ9JmAk1Mjiz5AvQHUEYdg) · [Hiwonder Bilibili (中文视频)](https://space.bilibili.com/470819482)

---

## Try It Live in Your Browser

Run the **built-in locomotion, kick, sit-stand, and ground-pickup ONNX policies** directly in your browser for a quick zero-install hands-on experience (no GPU required; for validating your own newly trained policies after training, use **WonderRL Desktop** or `wonderduck_rl`):

- **Global / English Simulator**: https://wonderrl.hiwonder.com/WonderDuck/Simulator/
- **China / Chinese Simulator**: https://wonderrl.hiwonder.com.cn/WonderDuck/Simulator/

<table>
  <tr>
    <td align="center" width="50%">
      <a href="https://wonderrl.hiwonder.com/WonderDuck/Simulator/">
        <img src="./docs/media/simulator-title-en.jpg" alt="WonderDuck Browser Simulator Start Screen" width="100%" />
      </a><br />
      <sub>Browser Simulator — Launch Screen</sub>
    </td>
    <td align="center" width="50%">
      <a href="https://wonderrl.hiwonder.com/WonderDuck/Simulator/">
        <img src="./docs/media/simulator-arena-en.jpg" alt="WonderDuck Browser Simulator 3D Arena" width="100%" />
      </a><br />
      <sub>Live MuJoCo WASM Physics + 50 Hz ONNX Policy Control</sub>
    </td>
  </tr>
</table>

---

## WonderDuck Open-Source Ecosystem

This repository (`Hiwonder/wonderduck`) is the **onboard robot runtime and control core**. All layers of the WonderDuck stack live in four tightly coupled repositories plus the online tools:

| Component | Repository / Link | Role in Ecosystem | License |
| :--- | :--- | :--- | :--- |
| **Onboard Control Runtime** | **[Hiwonder/wonderduck](https://github.com/Hiwonder/wonderduck)** *(this repo)* | Rust real-time control daemon (`robotd`), ONNX policy runner, servo bus, dual-IMU, BLE/gamepad/ToF/WebRTC | Apache-2.0 |
| **Web Console (Studio)** | **[Hiwonder/wonderduck_studio](https://github.com/Hiwonder/wonderduck_studio)** | Web UI (`:8090`) for motion control, 3D IMU calibration, servo tuning, action editing & `.onnx` deployment *(git submodule)* | AGPL-3.0 |
| **RL Training Stack** | **[Hiwonder/wonderduck_rl](https://github.com/Hiwonder/wonderduck_rl)** | MuJoCo Warp + `mjlab` + `rsl_rl` PPO training, BAM actuator model, task configs & ONNX export | Apache-2.0 |
| **Hardware & CAD/PCB** | **[Hiwonder/wonderduck_hardware](https://github.com/Hiwonder/wonderduck_hardware)** | 45 printable 3D STL parts (`01_trunk`–`05_right_leg`) and RK3566/power board PCB schematics | CC BY-NC-SA 4.0 |
| **Online Simulator** | **[wonderrl.hiwonder.com](https://wonderrl.hiwonder.com/WonderDuck/Simulator/)** | Zero-install browser sandbox for quick try-out of built-in policies ([CN Mirror](https://wonderrl.hiwonder.com.cn/WonderDuck/Simulator/)) | — |
| **WonderRL Desktop** | **Windows / macOS / Linux** *(links below)* | Visual no-code RL training, simulation validation & model export workbench | — |

```mermaid
flowchart LR
    HW["wonderduck_hardware<br/>(3D STL + PCB Schematics)"] --> Robot["Physical WonderDuck<br/>(15-DOF · RK3566 + AT32)"]
    Sim["Online Browser Simulator<br/>(Quick Try-Out · Built-in Policies)"] -.->|"Explore Capabilities"| Robot
    RL["wonderduck_rl / WonderRL Desktop<br/>(MuJoCo Warp PPO Training & Sim Validation)"] -->|"Upload *.onnx"| Studio["wonderduck_studio<br/>(Web Console :8090)"]
    Studio <-->|"JSON-RPC / WebRTC"| Runtime["wonderduck<br/>(Rust robotd @ 50 Hz)"]
    Runtime --> Robot
```

---

## Hardware & Visual Showcase

<div align="center">
  <img src="./docs/media/color-lineup.jpg" alt="WonderDuck Color Lineup: White, Yellow, Black, Blue" width="100%" />
  <p><em>Available in four modular 3D-printed colorways — Yellow, White, Black, and Blue — all arriving <b>100% pre-assembled</b>.</em></p>
</div>

<table>
  <tr>
    <td align="center" width="50%">
      <img src="./docs/media/hw-rk3566.jpg" alt="RK3566 Core Board" width="100%" /><br />
      <b>In-House RK3566 Core Controller</b><br />
      <sub>Quad-core Cortex-A55 Linux · 1 TOPS NPU · 1 GB RAM · 32 GB microSD</sub>
    </td>
    <td align="center" width="50%">
      <img src="./docs/media/hw-at32.jpg" alt="AT32 Co-Processor Power Board" width="100%" /><br />
      <b>AT32 Real-Time Co-Processor & Power Board</b><br />
      <sub>High-frequency servo bus polling, dual IMU sampling & 7–12V DC power</sub>
    </td>
  </tr>
  <tr>
    <td align="center" width="50%">
      <img src="./docs/media/hw-servos.jpg" alt="HX-08LCM Coreless Magnetic Encoder Bus Servo" width="100%" /><br />
      <b>HX-08LCM Coreless Bus Servos</b><br />
      <sub>Magnetic encoder · 8 kg·cm torque · 0.06 s/60° · stainless steel gears</sub>
    </td>
    <td align="center" width="50%">
      <img src="./docs/media/hw-frame.jpg" alt="Dual-Axis Aluminum Alloy Frame" width="100%" /><br />
      <b>Dual-Axis Aluminum Alloy Frame</b><br />
      <sub>Dual-bearing joint mounts & metal horns for minimal backlash</sub>
    </td>
  </tr>
</table>

<div align="center">
  <img src="./docs/media/unboxing-wonderduck.jpg" alt="Unboxing WonderDuck" width="88%" />
  <p><em><b>In the Box:</b> Pre-assembled WonderDuck · 8.4 V 2 A Charger · microSD Card Reader · 35 mm EVA Dice · Accessory Pack · Quick-Start Card</em></p>
</div>

### Technical Specifications

| Specification | Detail |
| :--- | :--- |
| **Product Name** | Hiwonder WonderDuck Open-Source Bipedal Robot |
| **Dimensions & Weight** | `158.6 × 143.9 × 285.8 mm` · `815 g` (packaged: `283 × 205 × 165 mm`, ~`1.2 kg`) |
| **Structure** | Hard aluminum alloy load-bearing frame + modular 3D-printed outer shells (Yellow / White / Black / Blue) |
| **Degrees of Freedom** | `15 DOF` (bipedal legs, 2-axis neck, beak + wing actuation) |
| **Actuators** | `HX-08LCM` coreless magnetic-encoder serial bus servos (`8 kg·cm`, `0.06 s/60°`, steel gears, metal horns) + `HTS-01A` micro bus servo |
| **Main Controller** | Quad-core `RK3566` Cortex-A55 (`1 TOPS NPU`, `1 GB RAM`, `32 GB microSD`) running Linux |
| **Co-Processor** | `AT32` MCU for real-time bus I/O and sensor synchronization |
| **Sensors & Audio** | `8 MP` wide-angle MIPI camera (`IMX219`), dual `QMI8658` 6-axis IMUs (body + head), `TOF200C` (`VL53L0X`, up to `2 m`), mic & speaker |
| **Battery & Charging** | `7.4 V 2200 mAh 10C` LiPo battery with `8.4 V 2 A` charger included |
| **Connectivity & Software** | Wi-Fi, BLE, WebRTC video; WonderDuck Studio (`:8090`), Android/iOS App, Gamepad, WonderRL Desktop |

---

## Purchase, Documentation & Downloads

### Where to Buy

| Region | Channel | Link |
| :--- | :--- | :--- |
| **Global / Overseas** | **Hiwonder Official Store** (4 Colorways, Ready-to-Run) | **[hiwonder.com/products/wonderduck](https://www.hiwonder.com/products/wonderduck)** |
| **China Mainland** | **幻尔科技官网产品页** | **[hiwonder.com.cn/product-detail/WonderDuck.html](https://hiwonder.com.cn/product-detail/WonderDuck.html)** |
| **China Mainland** | **天猫幻尔官方旗舰店（WonderDuck 专链）** | **[天猫商品直达](https://detail.tmall.com/item.htm?id=1098489279281)** · **[幻尔旗舰店](https://huaner.tmall.com)** |

### Documentation, Community & Software

- **Official Wiki / Tutorials (EN)**: https://wiki.hiwonder.com/projects/WonderDuck/en/latest/
- **Official Courses & Tutorials (ZH)**: https://hiwonder.com.cn/course.html
- **Community Support**: [Global Forum (forum.hiwonder.com)](https://forum.hiwonder.com/) · [China Forum (forum.hiwonder.com.cn)](https://forum.hiwonder.com.cn/)
- **Gitee Mirror (CN)**: https://gitee.com/hiwonder_official/wonderduck
- **WonderRL Desktop App (Visual RL Training & Model Deployment)**:
  - **Global Download**: [Windows Installer (.exe)](https://hiwonder-overseas.oss-us-east-1.aliyuncs.com/wonderrl/releases/latest/WonderRL-windows-x64.exe) · [macOS Apple Silicon (.dmg)](https://hiwonder-overseas.oss-us-east-1.aliyuncs.com/wonderrl/releases/latest/WonderRL-macos-arm64.dmg) · [Linux (.deb)](https://hiwonder-overseas.oss-us-east-1.aliyuncs.com/wonderrl/releases/latest/WonderRL-linux-x64.deb)
  - **China Mirror**: [Windows 安装包 (.exe)](https://wonder-hub.oss-cn-shenzhen.aliyuncs.com/wonderrl/releases/latest/WonderRL-windows-x64.exe) · [macOS Apple Silicon (.dmg)](https://wonder-hub.oss-cn-shenzhen.aliyuncs.com/wonderrl/releases/latest/WonderRL-macos-arm64.dmg) · [Linux (.deb)](https://wonder-hub.oss-cn-shenzhen.aliyuncs.com/wonderrl/releases/latest/WonderRL-linux-x64.deb)

---

## Repository Architecture

This Rust workspace contains the robot's onboard services, hardware drivers, and development CLIs:

| Crate / Directory | Purpose |
| :--- | :--- |
| `robotd/`, `duck-control/` | Core robot control daemon, ONNX policy inference loop, servo bus & IMU sensing |
| `robotd-params/`, `kinematics/`, `odometry/` | Startup parameter validation, kinematics definitions & odometry estimation |
| `mediad/`, `uyvy/`, `duck-detect/`, `pet-detect/` | Camera UYVY-to-RGB pipeline, mic/audio, WebRTC streaming & RKNN NPU detection |
| `btd/`, `duck-ble/`, `padd/`, `pad-imu/` | Bluetooth Low Energy GATT JSON-RPC transport & gamepad controller mapping |
| `configd/`, `tof/`, `sounds/`, `duck-ipc-proto/` | Wi-Fi & identity config service, ToF ranging (`tofd`), audio prompts & IPC contracts |
| `updater/`, `robotctl/`, `duckctl/` | Rollback-safe signed OTA updater (`updaterd`) & local/BLE CLI tools |
| `extensions/wonderduck_studio/` | Git submodule hosting [WonderDuck Studio](https://github.com/Hiwonder/wonderduck_studio) (`:8090` web console & `webpadd`) |
| `deploy/`, `scripts/` | Systemd units, `robotd.toml`, `updater.toml`, RK3566/UNO Q configs & setup scripts |

---

## TODO

- [ ] 
- [ ] 
- [ ] 

---

## Update and deployment

Both update methods require a device with the system image installed and configured. Before updating, open **Network → Wi-Fi network** in Studio and connect the robot to a trusted Wi-Fi network with internet access.

### Studio 0.2.0 and later

In Studio, open **Settings → Software version → Check for updates**. Confirm the version to start the update. Studio shows download progress, installation, and recovery if installation or startup fails.

### Studio versions earlier than 0.2.0

Update from the device terminal. Select **Rest** in Studio, wait for it to finish, then run the following command in the device terminal.

```bash
python3 <(curl -fsSL --connect-timeout 10 https://raw.githubusercontent.com/Hiwonder/wonderduck/main/scripts/update.py) --lang en
```

Select **1 (GitHub)**. Enter a version or press Enter for the latest stable release.

Installation updates the startup configuration and preserves device calibration, models, and action groups. If a local file conflicts with the new version, the update stops and keeps the original file. Resolve the conflict and run the commands again.

## Cross-compile on a computer

The Gitee `develop` branch uses the same cross-compilation steps on x86-64 Ubuntu and WSL 2. [Gitee build instructions](README_zh.md#在电脑上交叉编译).

These steps are for an x86-64 Ubuntu computer and a robot with a configured WonderDuck image. On the computer, install Git, curl, rsync, pkg-config, Python 3 with `venv`, a C compiler and Node.js 20, then clone the repository.

```bash
git clone --branch main --recurse-submodules https://github.com/Hiwonder/wonderduck.git
cd wonderduck
```

Install Rust, the ARM64 target, cargo-zigbuild and Zig.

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

Replace the example IP with the robot's IP. Copy its ARM64 `libudev` for linking and build the programs and web interface:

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

To deploy the local build, select **Rest** in Studio and wait for it to finish. Run the commands below in the same terminal you used to build the software.

Source synchronization copies only files tracked by Git. Deployment replaces program files and preserves device models, action groups, calibration, and `/etc/robot`.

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

If deployment fails, the robot service may remain stopped. Resolve the error and run the deployment again. Update firmware, drivers, or system service configuration separately as needed. If a later release update reports local file conflicts on the device, resolve them and retry.

## Build and deploy on the robot

On the RK3566 robot, update the existing `~/wonderduck` checkout and its Studio submodule from GitHub.

```bash
(
set -euo pipefail
cd "$HOME/wonderduck"
test -z "$(git status --porcelain --untracked-files=no --ignore-submodules=all)"
test -z "$(git -C extensions/wonderduck_studio status --porcelain --untracked-files=no)"
git remote set-url origin https://github.com/Hiwonder/wonderduck.git
git fetch --no-tags --no-recurse-submodules origin main
git merge-base --is-ancestor HEAD FETCH_HEAD
git merge --ff-only --no-overwrite-ignore FETCH_HEAD
git submodule sync --recursive
git submodule update --init --recursive --checkout
)
```

The source update stops if either repository has tracked changes or the main checkout cannot fast-forward.

Before the first build, install the system dependencies, Rust 1.99.0, and ARM64 Node.js 22 with npm. [Node.js downloads](https://nodejs.org/en/download)

```bash
sudo apt-get update && sudo apt-get install -y build-essential pkg-config libudev-dev rsync
curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh -s -- -y --profile minimal --default-toolchain 1.99.0
```

Build the programs and Studio web interface in `target/native-build`. On devices with 1 GB of RAM and no active swap, this step creates a temporary 2 GiB swap file for compilation and removes it on exit.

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

Once the build succeeds, select **Rest** and wait for it to finish. Deploy the programs and web interface with the commands below. This uses the media runtime installed by the system image.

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

Open Studio to verify the deployment, then remove the build output in `target/native-build`.

## Recover from a device status read failure

If a device status read encounters a serial fault, motion control is disabled while the robot attempts to restore communication and verify each servo is released. If the fault persists, check the servo and MCU connections and power, then reopen the device status page. Contact support if recovery still fails.

## License

- Core runtime source code in this repository is licensed under the [Apache-2.0 License](LICENSE).
- Submodule `extensions/wonderduck_studio` is licensed under AGPL-3.0, and WonderDuck 3D/CAD models in [wonderduck_hardware](https://github.com/Hiwonder/wonderduck_hardware) are licensed under CC BY-NC-SA 4.0.

## Acknowledgments

- [MicroDuck](https://github.com/pollen-robotics/microduck)
- [MjLab](https://github.com/mujocolab/mjlab)
- [MuJoCo](https://github.com/google-deepmind/mujoco)
- [BAM](https://github.com/Rhoban/bam)
