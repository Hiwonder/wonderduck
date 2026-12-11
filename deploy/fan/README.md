# WonderDuck fan control

`scripts/fan_control.py` is the shared controller for both boards.  The thermal
policy, hysteresis, settings file and fail-safe behaviour are identical; only
the output backend changes:

| Board | Backend | Output |
| --- | --- | --- |
| RK3566 EXP V1.1 | `gpio` | `GPIO2_C3` / Linux GPIO 83 / `gpiochip2` line 19, active high |
| RK3566 EXP V1.1 with pin-16 rework | `gpio` | `GPIO0_C2` / Linux GPIO 18 / `gpiochip0` line 18, active high |
| UNO Q EXP B | `unoq` | RouterBridge RPC `wonderduck/fan`, STM32 PC9, active high |

Both boards switch the fan low side through a MOSFET.  The fan connector is
two-pin, and neither schematic has a tachometer, current-sense or fan-present
signal.  Software can therefore report the commanded GPIO/MCU state, but it
cannot detect whether a fan is fitted, spinning, or stalled.

The policy is stored in `/etc/robot/studio-data/fan.json`:

```json
{"always_on": false, "threshold_c": 75}
```

The fan starts above `threshold_c` and stops 10 °C below it.  Invalid settings
or an unreadable thermal zone keep the fan on.

## RK3566 EXP V1.0 safety

V1.0 ties physical 40-pin header pin 16 (`GPIO2_C3`) directly to ground.  V1.1
repurposes that pin as `FAN_CTRL`.  There is no board-revision ID, so software
cannot safely auto-detect the difference. RK3566 fan control requires a
`1.x.1` hardware version in `/etc/robot/device-version.json` and an explicit
configuration matching the board wiring.

## Installation

```sh
sudo /home/wonderduck/wonderduck/deploy/fan/install-fan-control.sh rk3566-exp-v1.1
sudo /home/wonderduck/wonderduck/deploy/fan/install-fan-control.sh rk3566-exp-v1.1-pin12
sudo /home/wonderduck/wonderduck/deploy/fan/install-fan-control.sh unoq-exp-b
```

`rk3566-exp-v1.1-pin12` is only for boards where physical pin 16 has been
disconnected from `FAN_CTRL` and a wire now feeds the MOSFET gate network from
physical pin 12.  Do not use it on an unmodified board.  Physical pin 12 is
`GPIO0_C2`; the `pwm3-ir` overlay must remain disabled.

Inspect the resolved backend, thermal reading and settings without driving the
fan:

```sh
python3 /home/wonderduck/wonderduck/scripts/fan_control.py --check
```
