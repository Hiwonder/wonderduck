# 手机 App 接入协议

将接口地址中的 `IP` 替换为设备的局域网地址。

## 目录

- [接入流程](#接入流程)
- [公共连接](#公共连接) · [视频预览](#视频预览) · [视觉绑定](#视觉绑定)
- [运动控制](#运动控制) · [翅膀开合](#翅膀开合)
- [行人跟随](#行人跟随)
- [目标跟踪](#目标跟踪)
- [避障行走](#避障行走)
- [输入发送与恢复](#输入发送与恢复)

## 接入流程

```text
连接 /control → 获取 lease 与 status → 持续发送中性 input → 启动并等待机器人就绪
  ├─ 运动控制 → 每 40 ms 发送当前 input → 松手立即发送中性值
  ├─ 行人跟随 → 视频 + /objects → 绑定识别流 → 发送当前参数 start → stop
  ├─ 目标跟踪 → 视频 + /colors → 取色并绑定 → 发送当前参数 start → stop
  └─ 避障行走 → 发送当前参数 maze.start → 参数变化时更新 → maze.stop
```

1. 连接 `/control`，接收 `lease` 和 `status`。网页和 App 可以同时保持连接。
2. 每 **40 ms** 发送完整的中性 `input`，等待 `controls.human_connected` 和 `controls.armed` 为 `true`。App 的「启动」按钮发送 `{"type":"action","name":"manual_prepare_drive"}`。
3. 等待 `status.motion_enabled=true`、`motion_homed=true` 和 `rest_phase="idle"`。切换功能前，先停止正在运行的功能。
4. 离开跟踪时，发 `stop` 并关闭识别连接。需要让 ID 31 回到 HOME 时，发送 `{"type":"studio_leave","request_id":1,"person_follow":true}`，等待同编号的 `studio_leave_result`。返回运动控制时重新发送中性输入。

## 公共连接

| 用途 | 地址 | 格式 |
|---|---|---|
| 控制与状态 | `ws://IP:8081/control?client=app` | JSON WebSocket |
| 功能支持 | `GET http://IP:8081/capabilities` | JSON，`wing_flap_enabled` 表示设备支持翅膀控制 |
| Studio 当前语言 | `GET http://IP:8090/api/language` | JSON，无需会话头 |
| 行人检测 | `ws://IP:8081/objects` | JSON WebSocket |
| 取色及识别 | `ws://IP:8081/colors` | JSON WebSocket |
| 视频信令 | `ws://IP:8443/` | JSON WebSocket，媒体走 WebRTC |
| 相机参数 | `GET http://IP:8081/camera-metadata` | JSON，相机不可用时返回 503 |

Studio 语言接口返回 `{"language":"zh","configured":false}`。语言可为 `zh`（简体中文）或 `en`（英语）。`configured:false` 表示使用设备默认语言简体中文。网页保存语言后，接口返回所选语言和 `configured:true`，设备重启后仍会保留。

控制请求使用 UTF-8 JSON 文本，按 `type` 分发。含 `accepted` 的响应以该字段判断是否接受请求，失败原因读 `reason`。`type:"error"` 的错误文本读 `message`。运动进度以服务推送的 `status.status` 为准。

连接时携带 `client=app`，机器人会向其他客户端显示当前控制者的类型。每条连接使用自己收到的 `vision_token`。关闭操控时关闭控制 WebSocket，设备结束本端运行并释放控制权。全局停止使用 `{"type":"action","name":"stop"}`，任何已连接端均可发送。

| 数据来源 | App 使用的字段 |
|---|---|
| `lease` | `controls`、`defaults`、`settings`、`vision_token` |
| `lease.controls` 或 `controls.controls` | `human_connected`、`armed`、`control_owner`、`control_owned`、`mode`、`linear_speed`、`turn_speed`、`obstacle` |
| `status.status` | `robotd_connected`、`motion_enabled`、`motion_homed`、`rest_phase`、`head_positions`、`tracking_phase`、`tof_sensor_status`、`tof_distance_mm` |

电池电压随 `/control` 的 `type:"status"` 消息推送。读取 `status.battery_volts`，单位为 V。`status.battery_percent` 为估算电量百分比。字段缺省或设备离线时显示未知。

| 字段 | 用途 |
|---|---|
| `status.low_voltage.warning_active` | 持续低于 7.0 V 约 1 秒后为 `true`。Studio 网页首次检测到低压时立即提醒，两次弹窗至少间隔 30 秒。报警期间维持低电量样式，收到 `false` 后恢复普通样式。 |
| `status.low_voltage.triggered` | 持续低于 7.0 V 约 30 秒后为 `true`，表示低压保护已经触发。 |
| `status.low_voltage.voltage_v` | 保护监测使用的最低舵机电压，单位 V。有新鲜采样时返回。 |
| `status.low_voltage.low_for_ms` | 连续低压时间，单位毫秒，有新鲜低压采样时返回。 |
| `status.low_voltage.threshold_v`、`status.low_voltage.duration_s` | 保护阈值和持续时间，目前为 7.0 V、30 秒。 |

App 以 `warning_active` 为准，字段缺失或断线时显示报警状态未知。保护触发后，电压须达到 **7.2 V** 并持续约 **2 秒**，才能由用户重新启动运动。

```json
{"type":"status","status":{"robotd_connected":true,"battery_volts":6.94,"battery_percent":8,"low_voltage":{"warning_active":true,"triggered":false,"voltage_v":6.9,"low_for_ms":1200,"threshold_v":7.0,"duration_s":30}}}
```

服务每 **500 ms** 发送 WebSocket Ping，App 回复 Pong。普通超时 **5 秒**，头部定位保持期间为 **1.5 秒**。输入超时和重连操作见[输入发送与恢复](#输入发送与恢复)。

### 视频预览

| 顺序 | 方向 | WebRTC 信令 |
|---|---|---|
| 1 | 设备 → App | `{"type":"welcome","peerId":"consumer-id"}` |
| 2 | App → 设备 | `{"type":"list"}` |
| 3 | 设备 → App | `{"type":"list","producers":[{"id":"producer-id","meta":{}}]}` |
| 4 | App → 设备 | `{"type":"startSession","peerId":"producer-id"}` |
| 5 | 设备 → App | `{"type":"sessionStarted","peerId":"producer-id","sessionId":"session-id"}` |
| 6 | 设备 → App | `{"type":"peer","sessionId":"session-id","sdp":{"type":"offer","sdp":"v=0…"}}` |
| 7 | App → 设备 | `{"type":"peer","sessionId":"session-id","sdp":{"type":"answer","sdp":"v=0…"}}` |
| ICE | 双向 | `{"type":"peer","sessionId":"session-id","ice":{"candidate":"candidate:…","sdpMLineIndex":0}}` |

App 选第一个 producer，列表为空时可每 2 秒重试。设置远端 offer 后再加入先前收到的 ICE。视频使用 H.264，RK3566 使用 **1280×960**。按相机回读的 `width`、`height` 和 `rotate` 确定预览比例和方向。

相机信息可通过 `GET /camera-metadata` 取得，也可在设备创建的 `control` DataChannel 上发送 `{"jsonrpc":"2.0","id":1,"method":"media.video","params":{}}`，读取响应的 `result`。

### 视觉绑定

在对应的 `/objects` 或 `/colors` 连接上发送下列消息，替换为本次控制连接的 `lease.vision_token`。

```json
{"type":"bind_tracking","token":"<lease.vision_token>"}
```

等待 `tracking_bound.accepted=true` 和新识别帧后，再在 `/control` 发送启动报文。服务直接使用绑定的识别结果，App 在报文中置 `target:null`。换识别源时关闭原连接后重新绑定。

`camera` 使用设备返回的原始 `width`、`height` 和 `rotate`（0、90、180 或 270），将 `intrinsics` 展平成 `fx`、`fy`、`cx`、`cy` 和 `distortion`。畸变按 OpenCV 的 `[k1,k2,p1,p2,k3]` 排列，缺省时填五个零。

行人跟随和目标跟踪通过 `/control` 发送 `type:"coordinated_tracking"`。将所选功能的两个配置对象中的字段放在报文顶层，再按下表填写对应值。

| 字段 | 行人跟随 | 目标跟踪 |
|---|---|---|
| 配置来源 | `lease.person_coordinated_settings` 和 `lease.person_tracking_phases` | `lease.coordinated_settings` 和 `lease.tracking_phases` |
| `head_deadzone`、`head_gains` | 沿用配置 | 分别读取 `lease.head_settings.deadzone` 和 `lease.head_settings.gains` |
| `body_gains`、`final_body_gains` | 沿用配置 | 均填 `[0,0,0]` |
| `stop_area_px`、`stop_area_deadzone_px` | 取 `vision.person_stop_area` 和 `vision.person_area_deadzone`，以 1280×960 为基准，按当前画面总像素数同比缩放并四舍五入。前者至少为 1 | 分别填 `null` 和 `0` |

`vision` 从 `lease.settings.vision` 读取，未保存时使用 `lease.defaults.vision`。启动时发送 `action:"start"`、`target:null` 和上述 `camera`。行人跟随的 `initial_pitch` 取 `vision.person_pitch`，目标跟踪取 `vision.target_tracking_pitch`，空值时使用 `lease.head_home_pitch_raw`。两种功能的 `arrival_skill` 均填空字符串，`arrival_delay_s` 填 `0`，`mouth_before` 和 `mouth_after` 沿用配置并将各自的 `enabled` 设为 `false`。

跟踪请求返回 `coordinated_tracking_result`。更新参数或重绑识别连接时，发送完整报文，令 `action:"update"`。停止时改为 `action:"stop"`，将 `initial_pitch`、`target` 和 `camera` 置为 `null`。跟踪期间保持控制和识别连接。

## 运动控制

使用 `drive` 模式。需要切回时发送 `{"type":"action","name":"drive_mode"}`，等待 `controls.mode="drive"`。下面是全中性输入帧。

```json
{"type":"input","seq":1,"left_x":0,"left_y":0,"right_x":0,"right_y":0,"head_stick":[0,0],"left_trigger":0,"right_trigger":0,"buttons":[],"active":true}
```

| 参数 | 默认 / 中性值 | 范围与用途 |
|---|---|---|
| `seq` | 1 | 同一个控制 WebSocket 内严格递增的无符号整数 |
| `left_x` | 0 | `-1..1`，左移至右移 |
| `left_y` | 0 | `-1..1`，后退至前进 |
| `right_x` | 0 | `-1..1`，左转至右转 |
| `right_y` | 0 | 行走模式固定为 0 |
| `head_stick` | `[0,0]` | `[x,y]`，每轴 `-1..1`，每帧最多一轴非零 |
| 嘴部开度（`left_trigger`） | 0 | `0..1`，界面步长 0.01 |
| `right_trigger`、`buttons` | `0`、`[]` | App 按示例填入 |
| `wing_flap` | `"off"`，可省略 | `"off"`、`"slow"`、`"fast"`，见[翅膀开合](#翅膀开合) |
| `active` | `true` | 前台控制有效时为 `true`，切后台或主动停用时为 `false` |

| 速度参数 | 默认值 | 可用范围 |
|---|---:|---|
| 移动速度（`linear_speed`） | 0.30 m/s | `0..0.30`，界面步长 0.01。横移上限为 `min(linear_speed, 0.25)` |
| 转向速度（`turn_speed`） | 1.0 rad/s | `0..1.0`，界面步长 0.1 |

通过 `{"type":"set_speed","linear_speed":0.30,"turn_speed":1.0}` 修改速度，成功时读取 `controls`。左右摇杆的速度锁定默认关闭。锁定时松手继续发送该摇杆的当前值，解除锁定时归零。

头部摇杆 `x` 控制水平转向，左负右正。`y` 控制 ID 31 俯仰，下负上正，范围 1100～2300，HOME 为 1820。满幅每 5 ms 累加 10 个编码器计数。控制有效时，`head_stick:[0,0]` 停止递增并保持最后的目标。ID 31 的实际位置读取 `status.head_positions[0]`。

### 翅膀开合

读取 `GET /capabilities`。仅当 `wing_flap_enabled` 为 `true` 时显示「慢扇动」和「快扇动」，并在 `/control?client=app` 的完整 `input` 帧中发送 `wing_flap`。字段缺失或为 `false` 时省略 `wing_flap`。

| `wing_flap` | 动作 |
|---|---|
| `"slow"` | 连续慢扇，每半程 800 ms |
| `"fast"` | 连续快扇，每半程 150 ms |
| `"off"` | 停止，两侧回中至 2048 |

两档都同步驱动右翅膀 ID 35 和左翅膀 ID 36，张开目标分别为 683 和 3413。两档互斥，再点当前档位时发 `"off"`。直接切到另一档时，新速度从下一半程生效。

完成中性输入准备，并等待 `status.motion_enabled=true`、`motion_homed=true`、`rest_phase="idle"` 后接受用户操作。设备空闲时，非 `"off"` 的输入会申请手动控制权，取得后从后续输入生效。

以下是开启慢扇的完整输入帧示例。切档或关闭时立即随下一帧发送新值，并继续每 40 ms 发送当前档位。

```json
{"type":"input","seq":42,"left_x":0,"left_y":0,"right_x":0,"right_y":0,"head_stick":[0,0],"left_trigger":0,"right_trigger":0,"wing_flap":"slow","buttons":[],"active":true}
```

切到后台、进入其他功能、失去控制权或断线时，清除 App 的档位状态并在连接可用时发送 `"off"`。输入 150 ms 未更新后，服务按关闭处理。恢复控制时从 `"off"` 开始，由用户重新开启。

动作统一发送 `{"type":"action","name":"center_head"}` 格式，只替换 `name`，读取 `action_result`。

| `name` | 用途 |
|---|---|
| `manual_prepare_drive` | 用户点击启动 |
| `center_head` | 先松开头部摇杆，再请求回中 |
| `stop` | 停止运动与跟踪 |
| `rest` | 坐下、关闭策略、播放休息动作并卸力。进度读取 `status.rest_phase` |
| `relax` | 卸力 |

### 自动避障

运动控制中的自动避障使用 `type:"set_obstacle"`。请求包含当前界面的 `enabled` 和 `threshold_mm`，以及从 `controls.obstacle` 读取的 `clear_delay_ms`。更新后读取 `obstacle_settings.settings`。

| 参数 | 默认值 | 可用范围 |
|---|---:|---|
| 启用（`enabled`） | 关闭 | 布尔值 |
| 避障距离（`threshold_mm`） | 500 mm | 整数 `100..2000`，界面步长 50 mm |

## 行人跟随

1. 打开视频及 `/objects`，完成视觉绑定。YOLOv5s-ReLU 640×384 的行人类别为 `class:0`。
2. 需要预定位时，向 `/control` 发 `{"type":"head_position","action":"start","position":2100}`。调节用 `update`。正式启动前发 `{"type":"head_position","action":"stop","position":null}`，等待 `head_position_result`。
3. 按[视觉绑定](#视觉绑定)中的行人跟随字段发送 `coordinated_tracking` 启动请求。`initial_pitch` 取当前 ID 31 设置值。

跟随距离通过识别框面积和面积死区计算。

打开 `/objects` 时可用查询参数 `confidence` 设置行人置信度阈值。连接期间发送 `{"type":"set_confidence","confidence":0.35}` 即时调整，服务返回 `confidence_result`，其中 `accepted` 表示是否接受，`confidence` 为生效值。

`frame.objects` 的检测项包含 `class`、`score` 和 `bounds:[left,top,right,bottom]`，边界为正向画面的像素坐标。可用 `frame.width` 和 `frame.height` 将框叠加到预览。

| 参数 | 默认值 | 可用范围 |
|---|---:|---|
| ID 31 俯仰（`initial_pitch`） | 2100 | 读取 `vision.person_pitch`，编码器整数 `1100..2300`。预定位时用 `position`，运行中用完整的 `update` 修改 |
| 行人检测置信度（`confidence`） | 0.50 | 读取 `vision.person_confidence`，范围 0.01～1.00，界面步长 0.01 |

## 目标跟踪

1. 打开视频和 `/colors`。在预览点击目标颜色，发送 `sample`。服务采样 10 帧，随后从 `frame.reference` 读取参考色。已有参考色时，使用 `configure`。
2. 完成视觉绑定并等到新识别帧，按[视觉绑定](#视觉绑定)中的目标跟踪字段发送 `coordinated_tracking` 启动请求。
3. 用 `frame.bounds` 在预览标出目标。坐标为原始图像像素 `[x,y,width,height]`，无目标时为 `null`。

```json
{"type":"sample","generation":1,"point":[0.5,0.5],"threshold":0.5}
{"type":"configure","generation":2,"reference":{"rgb":[255,0,0],"lab":[136,208,195]},"threshold":0.5}
```

| 参数 | 默认值 | 范围或来源 |
|---|---|---|
| `generation` | App 分配 | `u64`，每次重新采样或载入时递增，忽略旧编号结果 |
| `point` | 点击位置 | 原始画面的 `[u,v]`，各为 `[0,1)` |
| 色差阈值（`threshold`） | 0.50 | `0..1`，界面步长 0.01 |
| `reference` | 取色结果 | 整个 `frame.reference` 对象，`rgb` 为三个 0～255 的整数，`lab` 为三个 0～255 的有限数 |
| ID 31 初始俯仰（`initial_pitch`） | 本机 HOME | 读取 `vision.target_tracking_pitch`，空值时使用 `lease.head_home_pitch_raw`。更新报文可传 `null` 保持现有角度 |

取色时先去除预览留白。显示点 `(u,v)` 对应的原始坐标在旋转 0°、90°、180°、270° 时依次为 `(u,v)`、`(v,1-u)`、`(1-u,1-v)`、`(1-v,u)`。边界 1 对应最后一个有效像素。

修改色差阈值时，把当前参考色和新阈值通过 `configure` 发到 `/colors`。颜色预设从 `lease.color_presets` 读取，选择时把该预设的 `reference` 和 `threshold` 填入 `configure`。

保存或删除颜色时向 `/control` 发送下列报文，按 `request_id` 匹配 `settings_result`。名称去除两端空白后须非空，同名保存会覆盖原预设。

```json
{"type":"save_color_preset","request_id":1,"name":"红色","preset":{"reference":{"rgb":[255,0,0],"lab":[136,208,195]},"threshold":0.5}}
{"type":"delete_color_preset","request_id":2,"name":"红色"}
```

## 避障行走

1. 停止视觉功能并让摇杆回中，在 `/control` 发送 `type:"maze"`、`action:"start"` 及当前参数。
2. 等待 `maze_result.accepted=true`。机器人端按最近接受的参数维持运行。参数变化时发送同结构的 `update`。
3. 用户停止时发送同结构的 `stop`，停止更新。恢复手动控制时按[输入发送与恢复](#输入发送与恢复)发送中性 `input` 并等待就绪。

| 参数 | 默认值 | 可用范围 |
|---|---:|---|
| 距离阈值（`threshold_mm`） | 400 mm | 整数 `1..4294967295`，步长 1 mm |

每次发送时，`threshold_mm` 取当前页面的距离阈值，`linear_speed` 和 `angular_speed` 分别取 `controls.linear_speed` 和 `controls.turn_speed`。其余参数从 `lease.settings.maze` 原样取值，无保存值时读取 `lease.defaults.maze`。

当前 ToF 状态与距离读取 `status.tof_sensor_status` 和 `status.tof_distance_mm`。状态为 `valid` 且有距离时显示测距值。

## 输入发送与恢复

| 场景 | App 行为 |
|---|---|
| 前台操作或空闲 | 每 **40 ms** 发送一帧完整的当前输入，保持 `active:true`。发送定时器独立于触摸事件，按住且位置不变时仍持续发送。拖动和松手时立即尝试发送最新状态。 |
| 普通松手或触摸取消 | 将对应控件归零并继续发送 `active:true`。头部摇杆归零为 `head_stick:[0,0]`。用户启用的左右摇杆速度锁定只在正常松手时保留。 |
| 传输暂时积压 | 只保留最新一份待发送的摇杆状态。发送恢复后使用当前状态，丢弃积压的旧输入。 |
| 收到 `armed:false` | 清空手动输入，解除速度锁定，丢弃待发的旧帧。前台连接可用时立即发送 `active:true` 的全中性帧，随后每 40 ms 继续发送。等 `armed:true` 后，由用户重新操作摇杆。行人跟随或目标跟踪仍持有控制权时，保持运行状态和识别连接。 |
| 收到 `human_connected:false` 或 `control_owned` 从 `true` 变为 `false` | 清空手动输入和旧队列。如果自主功能正在运行，结束本次运行状态。避障行走停止发送 `update`。连接恢复后按接入流程等待就绪，由用户重新启动。 |
| 失焦或切到后台 | 清空手动输入并发送 `active:false` 的全中性帧。保持控制连接，并在跟踪时保持识别连接。回到前台后重新发送 `active:true` 的全中性帧。 |
| 主动停止或关闭 | 停止当前功能时发送相应的 `action:"stop"`。完全关闭操控时关闭控制 WebSocket 和识别连接。 |
| WebSocket 断线重连 | 清空输入和旧队列。新连接收到 `lease` 后，`seq` 可重新从 1 开始。按接入流程发送中性输入并等待就绪。 |

`armed:true` 表示本连接已发送有效的中性帧，可以发起下一次操作。用 `control_owned:true` 判断本连接已经持有控制权。控制端类型由 `control_owner` 给出，可为 `"app"`、`"web"`、`"gamepad"`、`"unknown"` 或 `null`。为兼容旧客户端，`human_owner` 仍将网页和 App 都表示为 `"web"`。

摇杆操作、执行动作、头部定位，以及启动行人跟随、目标跟踪或避障行走，都会使用同一控制权。中性帧、视频预览和视觉绑定可以在空闲或其他端操控期间继续使用。

机器人空闲时将控制权交给成功申请的一方。手动控件全部回中约 **250 ms** 后释放控制权，动作、跟踪或避障运行期间继续持有。若操作因占用被拒绝，先清空输入并持续发送中性帧，等占用解除后重新操作。摇杆保持期间继续发送当前值，服务收到授权后的新帧才开始运动。

手动输入超时为 **150 ms**。`active:false` 释放手动输入。自主运行期间保持控制 WebSocket 的 Ping/Pong，即可继续持有控制权。短暂丢失目标或视觉数据过期时暂停追踪动作，识别恢复后继续。`status.tracking_phase` 的 `waiting_target` 表示等待目标，`paused_vision` 表示等待新画面。

关闭控制 WebSocket、连接超时或主动停止会结束本次运行。重复或倒退的 `seq` 会被丢弃。

恢复期间，先前的非零帧可能触发 `type:"error"` 并返回「请等待连接并松开所有控制后重新操作」。界面以最新的 `controls` 状态判断是否就绪，就绪后清除等待提示。若仍频繁触发，联调时对照故障前后的 `seq`、`active` 和服务端接收间隔。App 的入队时间反映本地发送节奏。
