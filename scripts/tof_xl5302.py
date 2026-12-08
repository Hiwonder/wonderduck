"""XL5302 single-zone ranging over the Linux I2C bus."""

import errno
from pathlib import Path
import struct
import time


ADDRESS = 0x6C
CHIP_ID = b"\x02\x53\x01"
CHIP_ID_REGISTER = 0x4C
COMMAND = 0x0A
SCRATCHPAD = 0x0C
INTERRUPT_STATUS = 0x03
FIRMWARE_STATUS = 0x08
START_CONTINUOUS = 0x0F
STOP_CONTINUOUS = 0x1F
INTEGRATION_COUNTS = 131072
RANGING_HZ = 30
FIRMWARE_PATH = Path(__file__).resolve().parent.parent / "assets/tof/xl5302.bin"
# VI5302_firmware_buff in the XL5302 development kit's Project.axf.
FIRMWARE_SIZE = 7930

# XL5302 SDK pile-up correction in millimetres at each normalized signal level.
PILEUP_SIGNAL = (0, 100, 222, 594, 835, 1089, 1277, 1403, 1544)
PILEUP_BIAS_MM = (0, 1, 15, 40, 55, 65, 80, 100, 110)


def has_confidence(distance, peak, noise, ma_sum, integrations):
    if peak < 2000 or distance > 12999:
        return False
    if distance > 8000 and noise * 131069 > 8000 * integrations:
        return False
    noise = max(noise, 1)
    threshold = 3.0
    if noise >= 8000:
        distance_bin = min(max(distance, 0) // 1000, 4)
        if distance >= 8000:
            return False
        if noise < 16000:
            thresholds = (1.5, 1.20, 1.10, 1.09, 1.08)
        else:
            thresholds = (1.5, 1.20, 1.09, 1.07, 1.054)
        threshold = thresholds[distance_bin]
    elif noise >= 1000:
        threshold = 1.8
    if distance < 500 and peak - (noise >> 3) * ma_sum < 100000:
        return False
    return peak * 8 > threshold * ma_sum * noise


def pileup_bias(peak, noise, ma_sum, integrations):
    normalized_noise = int(noise * ma_sum * 2 / integrations)
    noise_factor = max(0.7, 1.0 - 0.01 * normalized_noise) if normalized_noise <= 40 else 0.7
    signal = max(0, peak - (noise >> 3) * ma_sum) * 16 // integrations
    signal = int(signal / noise_factor)
    for index in range(1, len(PILEUP_SIGNAL) - 1):
        if signal < PILEUP_SIGNAL[index]:
            break
    else:
        index = len(PILEUP_SIGNAL) - 1
    low, high = PILEUP_SIGNAL[index - 1:index + 1]
    first, last = PILEUP_BIAS_MM[index - 1:index + 1]
    return first + (signal - low) * (last - first) // (high - low)


def corrected_distance(frame, ma_sum):
    integrations = int.from_bytes(frame[27:30], "little")
    if not integrations:
        return None
    background = int.from_bytes(frame[24:27], "little")
    candidates = []
    for offset, noise_offset in zip((0, 6, 12, 18), (45, 51, 54, 57)):
        distance, peak = struct.unpack_from("<hI", frame, offset)
        noise = max(background, int.from_bytes(frame[noise_offset:noise_offset + 3], "little"))
        if has_confidence(distance, peak, noise, ma_sum, integrations):
            candidates.append((distance, peak, noise))
    if not candidates:
        return None
    # As in the SDK, use the closest echo among those with sufficient confidence.
    distance, peak, noise = min(candidates, key=lambda echo: echo[0])
    return max(0, round(distance + pileup_bias(peak, noise, ma_sum, integrations) - 1.5))


class XL5302:
    def __init__(self, bus):
        self.bus = bus
        self.running = False

    def read(self, register, length=1):
        payload = bytearray(length)
        if not self.bus.try_lock():
            raise OSError("I2C bus busy")
        try:
            self.bus.writeto_then_readfrom(ADDRESS, register.to_bytes(2, "big"), payload)
        finally:
            self.bus.unlock()
        return bytes(payload)

    def write(self, register, data):
        if isinstance(data, int):
            data = bytes((data,))
        if not self.bus.try_lock():
            raise OSError("I2C bus busy")
        try:
            self.bus.writeto(ADDRESS, register.to_bytes(2, "big") + data)
        finally:
            self.bus.unlock()

    def detected(self):
        try:
            return self.read(CHIP_ID_REGISTER, 3) == CHIP_ID and self.read(0x06)[0] == ADDRESS << 1
        except OSError as error:
            if error.errno in (errno.ENXIO, errno.EREMOTEIO, errno.ENODEV, errno.EIO):
                return False
            raise

    def upload_firmware(self):
        firmware = FIRMWARE_PATH.read_bytes()
        if len(firmware) != FIRMWARE_SIZE:
            raise ValueError(f"unexpected XL5302 firmware size: {len(firmware)} bytes")
        self.write(0x07, 0x30)
        self.write(0x00, 0x36)
        self.write(0x01, self.read(0x01)[0] | 1)
        self.write(COMMAND, b"\x01\x02")
        self.write(SCRATCHPAD, b"\x00\x00")
        for offset in range(0, len(firmware), 64):
            page = firmware[offset:offset + 64]
            self.write(COMMAND, bytes((0x03, len(page))))
            self.write(SCRATCHPAD, page)
            if self.read(SCRATCHPAD, len(page)) != page:
                raise RuntimeError(f"XL5302 firmware readback failed at byte {offset}")
            time.sleep(0.001)
        for register, value in ((0x01, 0x0C), (0x54, 0xA0), (0x54, 0x80),
                                (FIRMWARE_STATUS, 0), (0x00, 0x16), (0x00, 0x17)):
            self.write(register, value)
        time.sleep(0.1)
        if self.read(FIRMWARE_STATUS)[0] != 0x66:
            raise RuntimeError("XL5302 firmware did not start")

    def system_data(self, offset, data):
        reading = isinstance(data, int)
        length = data if reading else len(data)
        self.write(SCRATCHPAD, bytes((0 if reading else 1, length, offset)))
        if not reading:
            self.write(SCRATCHPAD + 3, data)
        self.write(COMMAND, 0x09)
        time.sleep(0.005)
        if reading:
            return self.read(SCRATCHPAD + 3, length)
        return None

    def start(self):
        if self.read(FIRMWARE_STATUS)[0] == 0x66:
            self.stop()
        else:
            self.upload_firmware()
        weights = self.system_data(0x08, 8)
        self.ma_sum = sum((weight >> 4) + (weight & 0x0F) for weight in weights)
        if self.ma_sum == 0:
            raise RuntimeError("XL5302 histogram weights are empty")
        self.system_data(0x22, b"\x01")  # SDK default multipath setting.
        self.system_data(0x16, b"\xff")  # SDK default crosstalk position.
        self.system_data(0x17, b"\x01")  # Temperature compensation.
        self.system_data(0x10, INTEGRATION_COUNTS.to_bytes(3, "little"))
        # The SDK's 30 Hz profile keeps fresh frames ready for the host's 20 Hz poll.
        delay_ns = 1_000_000_000 // RANGING_HZ - INTEGRATION_COUNTS * 1463 // 10 - 3_040_000
        delay_counts = delay_ns // 100_000
        self.system_data(0x13, delay_counts.to_bytes(2, "little"))
        self.read(INTERRUPT_STATUS)
        self.write(COMMAND, START_CONTINUOUS)
        self.running = True

    @property
    def range(self):
        deadline = time.monotonic() + 0.25
        while not self.read(INTERRUPT_STATUS)[0] & 1:
            if time.monotonic() >= deadline:
                raise RuntimeError("XL5302 ranging timed out")
            time.sleep(0.003)
        for _ in range(2):
            frame = self.read(SCRATCHPAD, 64)
            if sum(frame) & 0xFF == 0:
                return corrected_distance(frame, self.ma_sum)
        return None

    def stop(self):
        self.write(COMMAND, STOP_CONTINUOUS)
        self.running = False
        time.sleep(0.005)
