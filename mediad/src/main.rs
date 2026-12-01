//! Local WebRTC camera, frame streams and snapshots.

use std::path::PathBuf;
use std::process::ExitCode;

use clap::Parser;

#[derive(Parser, Debug)]
#[command(about = "Local WebRTC camera, frame streams and snapshots", version)]
struct Args {
    /// Where to bind the signalling server.
    #[arg(long, default_value = "0.0.0.0")]
    host: String,

    /// The signalling server's port. 8443 is what `webrtcsink`'s own signaller defaults to, so a
    /// client built against it needs no argument.
    #[arg(long, default_value_t = 8443)]
    port: u32,

    // Accepted by existing RK3566 and UNO Q camera launchers.
    #[arg(long, hide = true)]
    no_remote: bool,

    /// HTTP port for PNG snapshots at /frame.
    #[arg(long, default_value_t = 8080)]
    web_port: u16,

    /// Params file. Defaults to `/etc/robot/robotd.toml`, which may be absent — a board with no
    /// file streams its camera at the built-in defaults. A path given here must exist.
    ///
    /// **The same file `robotd` reads, and `[media]` is this daemon's section of it.** What the
    /// stream looks like — camera or test pattern, frame size, rate, bitrate — used to be flags
    /// on this unit's `ExecStart` line, which the release installer rewrites: changing one meant
    /// a systemd drop-in, and nobody reaches for a drop-in to answer "why is the video soft?".
    /// `robotctl configure` edits that file, so it now edits this.
    #[arg(long)]
    config: Option<PathBuf>,

    /// Which capture node. rkisp exposes several; `video0` is the main path.
    #[arg(long, default_value = "/dev/video0")]
    camera_device: String,

    /// Use a standard V4L2 camera with GStreamer format conversion.
    #[arg(long)]
    generic_camera: bool,

    /// Capture a CSI camera through libcamera.
    #[arg(long, conflicts_with = "generic_camera")]
    libcamera: bool,

    /// Load the supplied libcamera GStreamer plugin for Qualcomm CAMSS hardware ISP capture.
    #[arg(long, conflicts_with_all = ["libcamera", "generic_camera"], requires = "venus_h264")]
    libcamera_ope: Option<PathBuf>,

    /// Use Qualcomm Venus H.264 encoding for LAN previews.
    #[arg(long)]
    venus_h264: bool,

    /// Sensor exposure in lines (~19 µs each) and analogue gain, where 256 is 1x.
    ///
    /// The starting values only: with the driver's boot values the picture is black rather than
    /// merely dark, so something must write the sensor before the first frame. On a board where
    /// `scripts/setup-rkaiq.sh` installed the 3A engine, it converges exposure from here; on one
    /// where it did not, these are what the camera keeps. The defaults are the prototype's.
    #[arg(long, default_value_t = 600)]
    exposure: u32,

    #[arg(long, default_value_t = 1024)]
    analogue_gain: u32,

    /// How far the camera is mounted from upright, clockwise: 0, 90, 180 or 270.
    ///
    /// **90 by default, because the head camera is mounted a quarter turn off**, and this is the one
    /// place that fact is written down. It no longer means "rotate the pixels": it is told to
    /// whoever displays the video, and they rotate for free — the console with a CSS transform on
    /// the GPU. Rotating here cost 145% of a core and 22 fps; `pipeline::Rotation` has the numbers.
    ///
    /// True of a simulated camera too: the one in MuJoCo is rolled to match the mount, so a frame
    /// from a duck in the twin needs the same quarter turn as a frame from a duck on the desk.
    #[arg(long)]
    rotate: Option<u32>,

    /// Leave the exposure where `--exposure` and `--analogue-gain` put it, instead of metering.
    ///
    /// **The software loop is on by default because the board's 3A engine only does this once.**
    /// `rkaiq_3A_server` owns white balance, gamma and noise reduction, and its AE converges the
    /// sensor at stream start and then stops responding — and skips even that on a boot where it
    /// missed the stream-start event, which is the "3A stopped working" shape. `mediad::exposure`
    /// is the loop. Turn it off for a fixed exposure: a calibration capture, or a board whose
    /// engine really does keep converging.
    #[arg(long)]
    no_auto_exposure: bool,

    /// Take frames from a duck in MuJoCo at `host:port` instead of a camera.
    ///
    /// The geometry has to match the simulator's camera — set `[media] quality` (the rung `mediad`
    /// streams; `mediad` has no `--width`/`--height` of its own) to the resolution and rate the body
    /// renders at — because the frames arrive raw and length-prefixed with no handshake, and a
    /// mismatch is a picture nobody can read rather than an error the pipeline can recover from.
    /// `mediad` says so and refuses the frame if the sizes disagree.
    /// Takes precedence over `[media] source`, which is a fact about a robot and not about this.
    #[arg(long)]
    sim_camera: Option<String>,

    /// Rotate in the pipeline as well, so the *encoded stream* comes out upright.
    ///
    /// **Off by default because it is expensive in a way that does not look like rotation.** It
    /// breaks `mpph264enc`'s zero-copy path to the SoC's 2D engine, so MPP converts every frame in
    /// software: measured at 97 °C, the CPU throttled to 408 MHz and 8 fps out of a 30 fps camera.
    /// Worth it only for a consumer that cannot rotate for itself.
    #[arg(long)]
    flip_in_pipeline: bool,

    /// Where the daemons listen, when not at `proto::socket`'s paths.
    ///
    /// On a robot the defaults are right and none of these is ever typed. They exist for the twin
    /// (`scripts/duck-sim`), where every duck's `robotd` and `tofd` listen under a per-duck state
    /// directory — without them a peer's `control` channel reaches a `mediad` whose routes all end
    /// at `/run/*.sock`, and every call but `media.video` answers "not answering".
    #[arg(long)]
    robot_socket: Option<std::path::PathBuf>,
    #[arg(long)]
    tof_socket: Option<std::path::PathBuf>,
    // Compatibility with earlier camera launchers.
    #[arg(long, hide = true)]
    config_socket: Option<std::path::PathBuf>,
    #[arg(long)]
    pad_socket: Option<std::path::PathBuf>,
    // Compatibility with earlier camera launchers.
    #[arg(long, hide = true)]
    updater_socket: Option<std::path::PathBuf>,
    /// Local raw camera snapshot endpoint (not the control datachannel).
    #[arg(long, default_value = duck_ipc_proto::socket::MEDIA)]
    frame_socket: std::path::PathBuf,
}

// Gated with the `main` that calls it: without a pipeline there is nothing to point at a socket and
// `-D warnings` would call this dead.
#[cfg(any(target_os = "linux", feature = "gstreamer"))]
impl Args {
    fn sockets(&self) -> mediad::upstream::Sockets {
        let mut s = mediad::upstream::Sockets::default();
        if let Some(p) = &self.robot_socket {
            s.robot = p.clone();
        }
        if let Some(p) = &self.tof_socket {
            s.tof = p.clone();
        }
        if let Some(p) = &self.pad_socket {
            s.pad = p.clone();
        }
        s
    }
}

#[cfg(any(target_os = "linux", feature = "gstreamer"))]
fn main() -> ExitCode {
    let args = Args::parse();
    tracing_subscriber::fmt()
        .with_env_filter(
            tracing_subscriber::EnvFilter::try_from_default_env()
                .unwrap_or_else(|_| tracing_subscriber::EnvFilter::new("info")),
        )
        .with_writer(std::io::stderr)
        .init();

    // Before anything that can fail, so a journal that reports a startup failure also reports
    // which build failed. Every other daemon does this for the same reason.
    duck_ipc_proto::log_startup_identity!("mediad");

    let runtime = match tokio::runtime::Runtime::new() {
        Ok(runtime) => runtime,
        Err(e) => {
            tracing::error!(error = %e, "no tokio runtime");
            return ExitCode::FAILURE;
        }
    };

    // Refused before anything starts: a bad angle is a typo on a command line, and the daemon
    // should say so rather than opening a camera first.
    // Validated even when the pipeline will not use it, because it is still what every consumer is
    // told about the mount — a typo should not reach the console as a rotation nobody can apply.
    // 90 whatever the source. The head camera is mounted a quarter turn off and every consumer is
    // told so — and the *simulated* camera is rolled the same way on purpose, so that a frame from a
    // duck in MuJoCo needs the same turn as a frame from a duck on the desk. Overridable, because a
    // scene could mount it differently, but there is one default and it is the robot's.
    let rotate = args.rotate.unwrap_or(90);
    let mount = match mediad::pipeline::Rotation::from_degrees(rotate) {
        Ok(rotation) => rotation,
        Err(e) => {
            tracing::error!(error = %e, "mediad cannot start");
            return ExitCode::FAILURE;
        }
    };
    let explicit = args.config.is_some();
    let config = args
        .config
        .clone()
        .unwrap_or_else(mediad::config::default_path);
    let params = mediad::config::load(&config, explicit);
    let media = params.media;

    // **What will actually run, not what is configured.** `[media] quality` is the rung a camera
    // streams at; a test pattern ignores it and runs at `TEST_PATTERN_GEOMETRY`, so a log line
    // reporting the rung on a board with no camera named a resolution nothing was producing.
    //
    // `--sim-camera` wins over `[media] source`, exactly as the source selection further down
    // does: a simulated camera is a camera, and it renders the configured rung.
    let (width, height, fps) = if args.sim_camera.is_some() {
        (
            media.quality.width(),
            media.quality.height(),
            media.quality.fps(),
        )
    } else {
        media.geometry()
    };
    tracing::info!(
        source = media.source.label(),
        quality = media.quality.label(),
        width,
        height,
        fps,
        bitrate = media.bitrate_resolved(),
        congestion_control = media.congestion_control.nick(),
        "streaming"
    );
    // The JPEG encoder applies the camera mount rotation during resampling.
    let turn = match uyvy::Turn::from_degrees(rotate) {
        Some(turn) => turn,
        None => {
            tracing::error!(degrees = rotate, "mediad cannot start");
            return ExitCode::FAILURE;
        }
    };

    let rotation = if args.flip_in_pipeline {
        tracing::warn!(
            degrees = rotate,
            "--flip-in-pipeline: rotating in the pipeline costs the encoder its zero-copy path"
        );
        mount
    } else {
        mediad::pipeline::Rotation::None
    };

    runtime.block_on(async move {
        let (web_host, web_port) = (args.host.clone(), args.web_port);
        let web_frame_socket = args.frame_socket.clone();
        tokio::spawn(async move {
            if let Err(e) = mediad::web::serve(&web_host, web_port, web_frame_socket).await {
                tracing::error!(
                    error = %format!("{e:#}"),
                    "snapshot HTTP listener stopped"
                );
            }
        });

        let sockets = args.sockets();
        let mut producer = mediad::producer::Producer::local(duck_ipc_proto::build_info!());
        producer.simulated = args.sim_camera.is_some();
        tracing::info!(
            name = producer.name.as_deref().unwrap_or("unknown"),
            release = %producer.release,
            api_version = producer.api_version,
            simulated = producer.simulated,
            "producing as"
        );

        // Matched rather than tested, so a source added to `MediaSource` fails the build here
        // instead of quietly arriving as a test pattern.
        let source = match args.sim_camera.clone() {
            Some(addr) => mediad::pipeline::Source::Sim(addr),
            None => match media.source {
                robotd_params::MediaSource::Camera => {
                    mediad::pipeline::Source::Camera(mediad::pipeline::Camera {
                        device: args.camera_device.clone(),
                        exposure: args.exposure,
                        analogue_gain: args.analogue_gain,
                        backend: if let Some(plugin) = &args.libcamera_ope {
                            mediad::pipeline::CameraBackend::LibcameraOpe(plugin.clone())
                        } else if args.libcamera {
                            mediad::pipeline::CameraBackend::Libcamera
                        } else if args.generic_camera {
                            mediad::pipeline::CameraBackend::V4l2
                        } else {
                            mediad::pipeline::CameraBackend::Rockchip
                        },
                    })
                }
                robotd_params::MediaSource::Test => mediad::pipeline::Source::Test,
            },
        };

        // Frame size and rate are still pinned rather than negotiated — both branches of the tee
        // depend on the answer, so a consumer that had to guess would get it wrong the first time
        // the source changed. What changed is only where the numbers come from: one named quality
        // in the config file rather than three flags nobody could set. `robotd_params::Quality`
        // says why the three move together.
        let settings = mediad::pipeline::Settings {
            host: args.host.clone(),
            port: args.port,
            bitrate: media.bitrate_resolved(),
            congestion_control: media.congestion_control,
            venus_h264: args.venus_h264,
            width,
            height,
            fps,
            rotation,
        };

        // `frames` is the raw tap off the tee: the auto-exposure loop meters it, and the
        // `get_frame` surface serves other consumers. The branch
        // runs from the start rather than being added later, because a tee inserted into a live
        // pipeline is a different and much harder problem than a tee that was always there.
        let (_pipeline, mut channels, frames, stream_branch) = match mediad::pipeline::start(
            source.clone(),
            &producer,
            &settings,
        ) {
            Ok(started) => started,
            Err(e) => {
                // The message names which step failed and what usually causes it — a missing
                // plugin, a missing library, or a device node nobody can open. Those look
                // identical from a log line that only says "failed".
                tracing::error!(error = %format!("{e:#}"), "mediad cannot start");
                return ExitCode::FAILURE;
            }
        };

        // A recorder or perception process asks the local Unix socket for one raw frame. It is
        // deliberately not the datachannel: a snapshot is camera-sized, and control has to stay
        // prompt even while a slow local reader is being served. `npu-bringup.md` names this.
        let (frame_lock, frame_listener) = match mediad::frame::bind(&args.frame_socket).await {
            Ok(bound) => bound,
            Err(error) => {
                tracing::error!(error = %error, "cannot bind media.frame; refusing a partial start");
                return ExitCode::FAILURE;
            }
        };
        // After the pipeline, because it meters the pipeline's own frames — and only with a real
        // camera, since a test pattern has no sensor to write and the loop would spend the daemon's
        // life reporting that it cannot.
        //
        // `_exposure` is the handle that stops the thread; it lives as long as this scope, which is
        // as long as the daemon.
        // V4L2 controls through `ioctl`, so it exists only where a real camera can. Nothing else
        // in this function cares: the other two sources have no sensor to meter.
        #[cfg(target_os = "linux")]
        let _exposure = match (
            &source,
            args.no_auto_exposure || args.generic_camera || args.libcamera || args.libcamera_ope.is_some(),
        ) {
            (mediad::pipeline::Source::Camera(camera), false) => Some(mediad::exposure::spawn(
                camera.device.clone(),
                frames.clone(),
                camera.exposure,
                camera.analogue_gain,
            )),
            (mediad::pipeline::Source::Camera(_), true) => {
                tracing::info!(
                    exposure = args.exposure,
                    analogue_gain = args.analogue_gain,
                    "--no-auto-exposure: the picture stays at the starting exposure"
                );
                None
            }
            (mediad::pipeline::Source::Test, _) => None,
            // A simulated camera has no sensor to write, and its brightness is the renderer's.
            (mediad::pipeline::Source::Sim(_), _) => None,
        };

        // What every peer is told about the picture. The geometry is the *encoded* frame — the
        // pipeline does not rotate, so it is the capture geometry — and the rotation is the mount.
        // The camera's geometry, for a consumer that has to turn pixels into directions. Read
        // *after* the pipeline is up, because which sensor mode is in force is only known once
        // something tried to set it — and a mode nobody knows the field of view of publishes
        // nothing rather than a plausible wrong number. `mediad::camera` has the arithmetic.
        let intrinsics = if args.sim_camera.is_some() {
            // The MuJoCo twin renders a known field of view, so publish its exact geometry — twin
            // recordings then self-describe (no `--calib` needed on the duckslam side).
            mediad::camera::Intrinsics::sim(width, height)
        } else {
            mediad::camera::Intrinsics::published(
                media.intrinsics.as_ref(),
                mediad::pipeline::sensor_mode(),
                width,
                height,
            )
        };
        match &intrinsics {
            Some(geometry) => tracing::info!(
                fx = geometry.fx,
                fy = geometry.fy,
                cx = geometry.cx,
                cy = geometry.cy,
                calibrated = geometry.calibrated,
                "camera geometry"
            ),
            None => tracing::info!(
                "no camera geometry to publish: the sensor is not in a mode whose field of view \
                 is known, so a consumer is told nothing rather than something wrong"
            ),
        }

        let video = mediad::session::Video {
            width,
            height,
            rotate,
            intrinsics,
        };

        let video = if args.flip_in_pipeline {
            video.with_pipeline_flip()
        } else {
            video
        };
        let frame_source = frames.clone();
        let frame_video = video.clone();
        tokio::spawn(async move {
            let _lock = frame_lock;
            if let Err(error) = mediad::frame::serve(frame_listener, frame_source, frame_video).await {
                tracing::error!(error = %format!("{error:#}"), "media.frame endpoint stopped");
            }
        });

        // The WebSocket stream starts on demand.
        let streamer = std::sync::Arc::new(mediad::stream::Streamer::new(
            mediad::stream::Encoders {
                // The pipeline may already have rotated the raw pixels.
                jpeg: mediad::stream::jpeg_encoder(
                    frames.clone(),
                    if args.flip_in_pipeline {
                        uyvy::Turn::None
                    } else {
                        turn
                    },
                ),
                // The H.264 branch turns nothing: it is downstream of the same tee, so the flip —
                // or its absence — is already in the pixels it encodes.
                h264: stream_branch.as_ref().map(|branch| {
                    (mediad::stream::h264_encoder(branch.clone()), branch.output)
                }),
                gate: stream_branch.clone().map(|branch| {
                    std::sync::Arc::new(move |open: bool| {
                        if open {
                            branch.open();
                        } else {
                            branch.close();
                        }
                    }) as std::sync::Arc<dyn Fn(bool) + Send + Sync>
                }),
            },
            producer,
            // The resolved mount angle, not the flag: `--rotate` is an `Option` now and the
            // default lives in one place at the top of `main`.
            rotate,
            video.rotate,
        ));

        let media = mediad::session::Media {
            video: video.clone(),
            streamer,
        };

        // One session per peer, each with its own connections to the services it talks to. Per
        // peer so subscriptions and replies are delivered to the requesting peer.
        while let Some(channel) = channels.recv().await {
            let (replies_tx, mut replies_rx) = tokio::sync::mpsc::channel::<String>(256);
            let pool = mediad::upstream::Pool::new(sockets.clone(), replies_tx);

            let to_peer = channel.outbound.clone();
            tokio::spawn(async move {
                while let Some(line) = replies_rx.recv().await {
                    if to_peer.send(line).await.is_err() {
                        break;
                    }
                }
            });
            // Pushed as a courtesy for a client that only listens — and it may well arrive before
            // the peer's datachannel is open, in which case it is dropped. The console *asks*
            // (`media.video`), which is why that path exists and this one is best-effort.
            {
                let to_peer = channel.outbound.clone();
                let line = mediad::session::video_notification(&video);
                tokio::spawn(async move {
                    let _ = to_peer.send(line).await;
                });
            }

            tokio::spawn(mediad::session::run(
                channel.inbound,
                channel.outbound,
                pool,
                media.clone(),
            ));
        }

        // The pipeline outlived its consumers, which means `webrtcsink` stopped producing them.
        tracing::warn!("no longer accepting peers");
        ExitCode::FAILURE
    })
}

/// Built without a pipeline: the rest of the crate is portable and its tests run anywhere, which is
/// why this is a stub rather than a `cfg` on the whole crate.
///
/// The message names the way out, because the shape of this failure is somebody following the
/// simulator's instructions and getting a daemon that exits with no picture and no reason.
#[cfg(not(any(target_os = "linux", feature = "gstreamer")))]
fn main() -> ExitCode {
    let _ = Args::parse();
    eprintln!(
        "Camera support requires GStreamer. Install it with `brew install gstreamer`, then run \
         `cargo build -p mediad --features gstreamer`."
    );
    ExitCode::FAILURE
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn installed_camera_launchers_keep_their_arguments() {
        let rk = Args::try_parse_from([
            "mediad",
            "--no-remote",
            "--config",
            "/etc/robot/robotd.toml",
            "--frame-socket",
            "/run/webpadd-media.sock",
            "--robot-socket",
            "/dev/null/robot.sock",
            "--tof-socket",
            "/dev/null/tof.sock",
            "--config-socket",
            "/dev/null/config.sock",
            "--pad-socket",
            "/dev/null/pad.sock",
            "--updater-socket",
            "/dev/null/updater.sock",
        ])
        .unwrap();
        assert_eq!(rk.frame_socket, PathBuf::from("/run/webpadd-media.sock"));
        let uno = Args::try_parse_from([
            "mediad",
            "--venus-h264",
            "--no-remote",
            "--rotate",
            "180",
            "--config",
            "/etc/robot/robotd.toml",
            "--frame-socket",
            "/run/webpadd-media.sock",
            "--libcamera-ope",
            "/opt/media/libgstlibcamerawope.so",
        ])
        .unwrap();
        assert!(uno.venus_h264);
        assert_eq!(uno.rotate, Some(180));
    }
}
