#!/usr/bin/env python3
"""Read a VL53L8CX on an older UNO Q expansion board and serve an 8×8 depth view."""

import argparse
from contextlib import contextmanager
import ctypes
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import math
from pathlib import Path
import subprocess
import sys
import threading
import time

DIRECTORY = Path(__file__).resolve().parent
TRANSFER = ctypes.CFUNCTYPE(
    ctypes.c_int, ctypes.c_uint16, ctypes.POINTER(ctypes.c_uint8), ctypes.c_uint32, ctypes.c_int,
)
INT16_ARRAY = ctypes.c_int16 * 64
UINT8_ARRAY = ctypes.c_uint8 * 64

# When copied to the test board these packages are in the sibling python folder.
sys.path[:0] = [str(DIRECTORY / "python"), str(DIRECTORY.parent), str(DIRECTORY.parent / "python")]


class Sensor:
    def __init__(self, router, channel, library):
        from unoq_io import read_i2c_reply

        self.router = router
        self.channel = channel
        self.read_i2c_reply = read_i2c_reply
        self.error = None
        self.stopping = False
        self.api = ctypes.CDLL(str(library.resolve()))
        self.api.vl8_router_bind.argtypes = [TRANSFER]
        self.api.vl8_router_start.argtypes = [ctypes.c_uint8]
        self.api.vl8_router_frame.argtypes = [INT16_ARRAY, UINT8_ARRAY]
        self.callback = TRANSFER(self.transfer)
        self.api.vl8_router_bind(self.callback)
        self.distance = INT16_ARRAY()
        self.status = UINT8_ARRAY()

    def transfer(self, register, data, length, read):
        if self.stopping or self.error is not None:
            return -1
        try:
            request = register.to_bytes(2, "big")
            if not read:
                request += ctypes.string_at(data, length)
            expected = length if read else 0
            reply = self.router.call("tof_multizone", self.channel, request, expected)
            value = self.read_i2c_reply(reply, expected)
            if read:
                ctypes.memmove(data, value, length)
            return 0
        except KeyboardInterrupt:
            self.stopping = True
            return -1
        except (OSError, ValueError) as error:
            self.error = error
            return -1

    def checked(self, result, failed, description):
        if self.stopping:
            raise KeyboardInterrupt
        if failed:
            raise RuntimeError(f"{description}，{self.error or f'驱动状态 {result}'}")
        return result

    def probe(self):
        result = self.api.vl8_router_probe()
        return self.checked(result, result < 0, "读取器件 ID 失败")

    def start(self, hz):
        result = self.api.vl8_router_start(hz)
        self.checked(result, result != 0, "初始化或启动 VL53L8CX 失败")

    def frame(self):
        result = self.api.vl8_router_frame(self.distance, self.status)
        if not self.checked(result, result < 0, "读取距离矩阵失败"):
            return None
        return [mm if status in (5, 6, 9) and 0 < mm <= 4000 else None
                for mm, status in zip(self.distance, self.status)]


@contextmanager
def viewer(host, port, snapshot):
    page = (DIRECTORY / "vl53l8cx_view.html").read_bytes()

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path == "/":
                kind, content = "text/html; charset=utf-8", page
            elif self.path == "/frame":
                kind = "application/json; charset=utf-8"
                content = json.dumps(snapshot(), ensure_ascii=False).encode()
            else:
                self.send_error(404)
                return
            self.send_response(200)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(content)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(content)

        def log_message(self, *_):
            pass

    with ThreadingHTTPServer((host, port), Handler) as server:
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            yield
        finally:
            server.shutdown()
            worker.join()


def demo_frame(elapsed):
    distances = [round(620 + 38 * (col - 3.5) + 22 * row
                       + 85 * math.sin(elapsed * 1.4 + (row + col) * .45))
                 for row in range(8) for col in range(8)]
    distances[:3] = [None] * 3
    return distances


def collect(args, update):
    from unoq_io import Router

    if subprocess.run(["systemctl", "is-active", "--quiet", "wonderduck-tof-test.service"]).returncode == 0:
        raise RuntimeError("单点 ToF 正在采样，请先执行 sudo systemctl stop wonderduck-tof-test")
    with Router("/run/arduino-router.sock", timeout=1) as router:
        sensor = Sensor(router, args.channel, args.library)
        identity = sensor.probe()
        print(f"通道 {args.channel}，器件 ID 0x{identity:04x}", flush=True)
        if identity != 0xf00c:
            raise RuntimeError(f"该通道需要 VL53L8CX（0xf00c），实测为 0x{identity:04x}")
        if args.probe:
            return
        print("正在向 VL53L8CX 上传初始化固件，STM32 软件 I²C 需要一些时间。", flush=True)
        sensor.start(args.hz)
        try:
            last_frame = time.monotonic()
            while True:
                distances = sensor.frame()
                if distances is not None:
                    update(distances)
                    last_frame = time.monotonic()
                elif time.monotonic() - last_frame > 3:
                    raise RuntimeError("3 秒内没有收到新的距离帧")
                time.sleep(0.02)
        finally:
            sensor.api.vl8_router_stop()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--channel", type=int, choices=range(4), default=0)
    parser.add_argument("--hz", type=int, choices=range(1, 16), default=5)
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--port", type=int, default=8088)
    parser.add_argument("--library", type=Path, default=DIRECTORY / "libvl53l8cx_router.so")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--probe", action="store_true", help="只检查器件 ID")
    mode.add_argument("--demo", action="store_true", help="用明确标注的合成数据预览 3D 页面")
    args = parser.parse_args()

    started = time.monotonic()
    frame = dict(sequence=0, distances=[None] * 64, demo=args.demo)

    def update(distances):
        nonlocal frame
        sequence = frame["sequence"] + 1
        frame = dict(sequence=sequence, distances=distances, demo=args.demo)
        if sequence == 1 or sequence % args.hz == 0:
            valid = [value for value in distances if value is not None]
            center = distances[27]
            print(f"第 {sequence} 帧 | 有效 {len(valid)}/64 | 中央区域 {center if center is not None else '--'} mm", flush=True)

    try:
        if args.probe:
            collect(args, update)
        else:
            with viewer(args.host, args.port, lambda: frame):
                print(f"3D 页面端口 {args.port}，按 Ctrl+C 停止。", flush=True)
                if args.demo:
                    while True:
                        update(demo_frame(time.monotonic() - started))
                        time.sleep(1 / args.hz)
                else:
                    collect(args, update)
        return 0
    except KeyboardInterrupt:
        return 130
    except (ImportError, OSError, ValueError, RuntimeError) as error:
        print(f"VL53L8CX 测试失败：{error}", file=sys.stderr, flush=True)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
