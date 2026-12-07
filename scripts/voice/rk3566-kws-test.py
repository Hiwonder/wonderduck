#!/usr/bin/env python3
"""Test Mandarin wake-word detection with the RK3566 microphone."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack, closing
from datetime import datetime
import math
import os
from pathlib import Path
from select import select
import sys
from tempfile import NamedTemporaryFile
import time
import wave

from rk3566_voice import (
    ROBOT_ROOT, SAMPLE_RATE, VOICE_DIR, add_microphone_arguments, detect_keyword, emit, emit_done,
    emit_ready, finish_spotting, load_config, load_sherpa, load_spotter, np, open_microphone,
    run_speech_test, test_parser,
)


# 配置 / Settings
# 默认模型路径相对于语音资源目录，自定义配置中的路径相对于该 JSON 所在目录。
# Bundled model paths use the voice asset directory. Custom configs use their own directory.
SOURCE = None  # PulseAudio source, overridable with --source
MODEL_OVERRIDES = {
    "provider": None,  # rknn or cpu
    "encoder": None,
    "decoder": None,
    "joiner": None,
    "tokens": None,
    "keywords_file": None,
    "threshold": None,  # Default 0.25
    "score": None,  # Default 1.0
    "trailing_blanks": None,  # Default 1
    "threads": None,  # CPU only, default 1
}
# Set a Sherpa-ONNX entry per line to use inline keywords in place of keywords_file.
# 示例 / Example: KEYWORDS = "x iǎo y ā x iǎo y ā @小鸭小鸭"
KEYWORDS = None
RECORD_DIR = ROBOT_ROOT / "records/kws"


def main():
    parser = test_parser(__doc__)
    add_microphone_arguments(parser, source=SOURCE)
    parser.add_argument("--denoise", action="store_true", help="Run GTCRN on CPU before wake-word detection")
    parser.add_argument("--denoise-model", type=Path, default=VOICE_DIR / "kws-vad/gtcrn_simple.onnx",
                        help="Path to the GTCRN ONNX model")
    parser.add_argument("--record-dir", type=Path,
                        help=f"Save WAV segments here when Enter is pressed (terminal default: {RECORD_DIR})")
    parser.epilog = "Press Enter to save the audio since the previous Enter. Press Ctrl+C to stop."
    args = parser.parse_args()

    root, config = load_config(args.config, section="kws", overrides=MODEL_OVERRIDES)
    started = time.perf_counter()
    denoiser = load_denoiser(root, args.denoise_model) if args.denoise else None
    spotter = load_spotter(root, config["kws"], keywords=KEYWORDS)
    stream = spotter.create_stream()
    samples_read = 0
    hits = 0
    try:
        with ExitStack() as stack:
            source, frames = stack.enter_context(open_microphone(args, config))
            recorder = None
            if args.record_dir is not None or sys.stdin.isatty():
                recorder = stack.enter_context(closing(
                    RecordingSegments(args.record_dir or RECORD_DIR, sys.stdin.fileno())))
                frames = recorder.capture(frames)
                emit("recording_ready", directory=str(recorder.directory), save_key="Enter")
            cutoff = config.get("microphone_highpass_hz")
            if cutoff and source == config.get("microphone"):
                frames = highpass_frames(frames, cutoff)
                emit("microphone_highpass", cutoff_hz=cutoff)
            if denoiser is not None:
                worker = stack.enter_context(ThreadPoolExecutor(max_workers=1))
                frames = denoise_frames(denoiser, frames, worker)
            emit_ready(started, source=source, denoise=args.denoise)
            for samples in frames:
                samples_read += len(samples)
                stream.accept_waveform(SAMPLE_RATE, samples)
                keyword = detect_keyword(spotter, stream)
                if keyword:
                    if recorder is not None:
                        recorder.mark_wake()
                    hits += 1
                    emit("wake", keyword=keyword, detected_at_s=round(samples_read / SAMPLE_RATE, 3))
                    spotter.reset_stream(stream)
    except KeyboardInterrupt:
        if samples_read:
            keyword = finish_spotting(spotter, stream)
            if keyword:
                hits += 1
                emit("wake", keyword=keyword, detected_at_s=round(samples_read / SAMPLE_RATE, 3))

    emit_done("stopped", hits=hits, audio_s=round(samples_read / SAMPLE_RATE, 3))


def highpass_frames(frames, cutoff_hz):
    if not 0 < cutoff_hz < SAMPLE_RATE / 2:
        raise ValueError(f"Invalid microphone high-pass cutoff: {cutoff_hz} Hz")
    feedback = math.exp(-2 * math.pi * cutoff_hz / SAMPLE_RATE)
    gain = (1 + feedback) / 2
    previous_sample = None
    previous_output = 0.0
    for samples in frames:
        if not len(samples):
            continue
        if previous_sample is None:
            previous_sample = float(samples[0])
        filtered = np.empty_like(samples)
        for index, sample in enumerate(samples):
            sample = float(sample)
            previous_output = feedback * previous_output + gain * (sample - previous_sample)
            filtered[index] = previous_output
            previous_sample = sample
        yield filtered


class RecordingSegments:
    def __init__(self, directory, input_fd):
        self.directory = directory.resolve()
        self.directory.mkdir(parents=True, exist_ok=True)
        self.input_fd = input_fd
        self.file = None
        self.wav = None
        self.hits = 0

    def capture(self, frames):
        for samples in frames:
            self.check_enter()
            if self.input_fd is not None:
                if self.wav is None:
                    self.file = NamedTemporaryFile(dir=self.directory, prefix=".kws-",
                                                   suffix=".part", delete=False)
                    self.wav = wave.open(self.file, "wb")
                    self.wav.setparams((1, 2, SAMPLE_RATE, 0, "NONE", "not compressed"))
                pcm = np.clip(np.rint(samples * 32768), -32768, 32767).astype("<i2")
                self.wav.writeframesraw(pcm.tobytes())
            yield samples

    def mark_wake(self):
        self.check_enter()
        self.hits += 1

    def check_enter(self):
        if self.input_fd is None or not select([self.input_fd], [], [], 0)[0]:
            return
        keys = os.read(self.input_fd, 4096)
        if not keys:
            self.input_fd = None
            self.close()
        elif b"\n" in keys and self.wav is not None:
            self.save()

    def save(self):
        duration = self.wav.getnframes() / SAMPLE_RATE
        label = "wake" if self.hits else "no_wake"
        timestamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
        pending = Path(self.file.name)
        identifier = pending.stem[len(".kws-"):]
        output = self.directory / f"{label}_{timestamp}_{identifier}.wav"
        self.wav.close()
        self.file.close()
        pending.replace(output)
        emit("recording_saved", path=str(output), hits=self.hits, audio_s=round(duration, 3))
        self.wav = self.file = None
        self.hits = 0

    def close(self):
        if self.file is not None:
            try:
                if self.wav is not None:
                    self.wav.close()
            finally:
                self.file.close()
                Path(self.file.name).unlink(missing_ok=True)
            self.wav = self.file = None


def load_denoiser(root, model):
    if not model.is_file():
        raise FileNotFoundError(f"GTCRN model is missing: {model}")
    sherpa = load_sherpa(root, use_rknn=False)
    network = sherpa.OfflineSpeechDenoiserModelConfig(
        gtcrn=sherpa.OfflineSpeechDenoiserGtcrnModelConfig(model=str(model)),
        provider="cpu", num_threads=1,
    )
    settings = sherpa.OnlineSpeechDenoiserConfig(model=network)
    if not settings.validate():
        raise ValueError(f"Invalid GTCRN model configuration: {model}")
    denoiser = sherpa.OnlineSpeechDenoiser(settings)
    if denoiser.sample_rate != SAMPLE_RATE:
        raise ValueError(f"GTCRN requires {denoiser.sample_rate} Hz audio, expected {SAMPLE_RATE} Hz")
    emit("denoise_backend", model="gtcrn", provider="cpu", threads=1)
    return denoiser


def denoise_frames(denoiser, frames, worker):
    # Keep one frame in flight so denoising overlaps with keyword decoding.
    frames = iter(frames)
    first = next(frames, None)
    if first is None:
        return
    pending = worker.submit(denoiser.run, first, SAMPLE_RATE)
    for frame in frames:
        output = pending.result().samples
        pending = worker.submit(denoiser.run, frame, SAMPLE_RATE)
        if len(output):
            yield output
    output = pending.result().samples
    if len(output):
        yield output
    tail = denoiser.flush().samples
    if len(tail):
        yield tail


if __name__ == "__main__":
    run_speech_test(main)
