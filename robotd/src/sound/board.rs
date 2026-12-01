//! Play a board's mouth clip in its own process so ALSA never blocks robotd's loop.

use std::ffi::OsString;
use std::fs::File;
use std::io::{self, Write};
use std::os::fd::AsRawFd;
use std::path::Path;
use std::process::{Command, ExitCode, Stdio};
use std::sync::atomic::{AtomicBool, Ordering};
use std::time::{Duration, Instant};

use gpiocdev::{Request, line::Value};

pub(crate) const PLAYER_FLAG: &str = "--play-board-mouth";
const LOCK: &str = "/run/lock/audio-output.lock";
const UNOQ_CARD: &str = "ArduinoImolaHPH";
const UNOQ_ROUTE: [(&str, &str); 6] = [
    ("RX_CODEC_DMA_RX_0 Audio Mixer MultiMedia2", "1"),
    ("RX_MACRO RX0 MUX", "1"),
    ("RX INT0_1 MIX1 INP0", "RX0"),
    ("RX INT0 DEM MUX", "1"),
    ("LO_RDAC Switch", "1"),
    ("HPHL Switch", "1"),
];
static STOP: AtomicBool = AtomicBool::new(false);

#[derive(Clone, Copy)]
enum Speaker {
    UnoQ,
    Rk3566,
}

impl Speaker {
    fn for_device(device: &str) -> Option<Self> {
        match device {
            "plughw:ArduinoImolaHPH,1" | "hw:ArduinoImolaHPH,1" => Some(Self::UnoQ),
            "plughw:aic3104" | "hw:aic3104" | "plughw:aic3104,0" | "hw:aic3104,0" => {
                Some(Self::Rk3566)
            }
            _ => None,
        }
    }

    fn amplifier_line(self) -> u32 {
        match self {
            Self::UnoQ => 82,
            Self::Rk3566 => 9,
        }
    }
}

pub(crate) fn speaker_device(device: &str) -> bool {
    Speaker::for_device(device).is_some()
}

extern "C" fn stop(_: libc::c_int) {
    STOP.store(true, Ordering::Relaxed);
}

pub(crate) fn run(mut args: impl Iterator<Item = OsString>) -> ExitCode {
    let (Some(device), Some(wav), None) = (args.next(), args.next(), args.next()) else {
        return ExitCode::from(2);
    };
    let Some(device) = device.to_str() else {
        return ExitCode::from(2);
    };
    let Some(speaker) = Speaker::for_device(device) else {
        return ExitCode::from(2);
    };
    // The parent terminates the playback group. Keep this process alive long
    // enough to drive the amplifier enable low before the lock is released.
    unsafe { libc::signal(libc::SIGTERM, stop as *const () as libc::sighandler_t) };
    match play(speaker, device, Path::new(&wav)) {
        Ok(()) => ExitCode::SUCCESS,
        Err(error) if error.kind() == io::ErrorKind::WouldBlock => ExitCode::from(75),
        Err(error) => {
            eprintln!("mouth audio ({device}): {error}");
            ExitCode::FAILURE
        }
    }
}

fn play(speaker: Speaker, device: &str, wav: &Path) -> io::Result<()> {
    // Share the same flock as the prompt and recording services.
    let lock = match File::open(LOCK) {
        Err(error) if error.kind() == io::ErrorKind::NotFound => {
            match File::options().write(true).create_new(true).open(LOCK) {
                Err(error) if error.kind() == io::ErrorKind::AlreadyExists => File::open(LOCK),
                result => result,
            }
        }
        result => result,
    }?;
    let deadline = Instant::now() + Duration::from_millis(120);
    loop {
        if STOP.load(Ordering::Relaxed) {
            return Ok(());
        }
        if unsafe { libc::flock(lock.as_raw_fd(), libc::LOCK_EX | libc::LOCK_NB) } == 0 {
            break;
        }
        let error = io::Error::last_os_error();
        if error.kind() != io::ErrorKind::WouldBlock || Instant::now() >= deadline {
            return Err(error);
        }
        std::thread::sleep(Duration::from_millis(5));
    }
    if matches!(speaker, Speaker::UnoQ) {
        configure_unoq_route()?;
    }
    if STOP.load(Ordering::Relaxed) {
        return Ok(());
    }
    let amplifier = Request::builder()
        .on_chip("/dev/gpiochip1")
        .with_line(speaker.amplifier_line())
        .with_consumer("speaker-enable")
        .as_output(Value::Active)
        .request()
        .map_err(io::Error::other)?;
    let result = play_pcm(device, wav);
    let disabled = amplifier
        .set_lone_value(Value::Inactive)
        .map_err(io::Error::other);
    result.and(disabled)
}

fn configure_unoq_route() -> io::Result<()> {
    let mut mixer = Command::new("amixer")
        .args(["-c", UNOQ_CARD, "--stdin"])
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .spawn()?;
    let mut input = mixer.stdin.take().expect("piped amixer stdin");
    let result = UNOQ_ROUTE
        .iter()
        .try_for_each(|(name, value)| writeln!(input, "cset name='{name}' {value}"));
    drop(input);
    let output = mixer.wait_with_output()?;
    if STOP.load(Ordering::Relaxed) {
        return Ok(());
    }
    result?;
    let response = String::from_utf8_lossy(&output.stdout);
    if !output.status.success()
        || UNOQ_ROUTE
            .iter()
            .any(|(name, _)| !response.contains(&format!("name='{name}'")))
    {
        return Err(io::Error::other("cannot configure the speaker route"));
    }
    Ok(())
}

fn play_pcm(device: &str, wav: &Path) -> io::Result<()> {
    if STOP.load(Ordering::Relaxed) {
        return Ok(());
    }
    let stream = wav == Path::new("-");
    let mut command = Command::new("aplay");
    command.args(["-q", "-D", device]).args(super::MOUTH_PCM_ARGS);
    if stream {
        command.args(super::MOUTH_RAW_ARGS);
    }
    let mut player = command.arg(wav)
        .stdin(if stream { Stdio::inherit() } else { Stdio::null() })
        .stdout(Stdio::null()).spawn()?;
    loop {
        if STOP.load(Ordering::Relaxed) {
            let _ = player.kill();
            player.wait()?;
            return Ok(());
        }
        if let Some(status) = player.try_wait()? {
            return if status.success() {
                Ok(())
            } else {
                Err(io::Error::other(format!("aplay exited with {status}")))
            };
        }
        std::thread::sleep(Duration::from_millis(5));
    }
}
