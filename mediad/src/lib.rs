//! Local camera capture, frame distribution and WebRTC control.

pub mod camera;
pub mod config;
pub mod producer;
pub mod route;
pub mod session;
mod snapshot;
pub mod stream;
pub mod upstream;
pub mod web;

/// The GStreamer pipeline and the datachannel.
///
/// Assumed on Linux, which is the robot's OS. Elsewhere it is `--features gstreamer` and a
/// GStreamer install — the crate manifest says what that buys and what it costs. The capture half
/// inside is Linux either way; the rest is portable GStreamer.
#[cfg(any(target_os = "linux", feature = "gstreamer"))]
pub mod pipeline;

#[cfg(any(target_os = "linux", feature = "gstreamer"))]
mod preview_filter;

/// Auto-exposure, in software, because the board's 3A engine does not do it.
///
/// **Linux only, and unlike [`pipeline`] that is not a packaging decision**: this writes V4L2
/// controls to a camera through `ioctl`. Nothing off a robot wants it — there is no sensor behind a
/// simulated source or a test pattern to meter, and `main` arms it for a real camera and nothing
/// else.
#[cfg(target_os = "linux")]
pub mod exposure;

/// The local, on-demand raw-frame endpoint. Gated with the pipeline, because it reads the frame
/// rendezvous that lives there; the WebRTC control channel deliberately does not carry
/// camera-sized replies. `npu-bringup.md` §"media.frame".
#[cfg(any(target_os = "linux", feature = "gstreamer"))]
pub mod frame;

fn hello_result() -> duck_ipc_proto::HelloResult {
    duck_ipc_proto::HelloResult {
        api_version: duck_ipc_proto::API_VERSION,
        daemon_version: duck_ipc_proto::semver::Version::parse(env!("CARGO_PKG_VERSION")).ok(),
        revision: duck_ipc_proto::build_info!().revision.map(str::to_owned),
    }
}
