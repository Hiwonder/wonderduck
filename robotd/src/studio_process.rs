//! Start the installed Studio alongside the existing web and media services.

use std::io;
use std::path::{Path, PathBuf};
use std::process::Stdio;
use std::time::Duration;
use tokio::process::{Child, Command};

pub struct StudioProcess { child: Child }

pub(crate) fn script_path(executable: &Path) -> Option<PathBuf> {
    let environment = executable.parent()?.parent()?.parent()?;
    Some(environment.join("extensions/wonderduck_studio/console/server.py"))
}

#[cfg(unix)]
fn studio_uid(name: &str) -> io::Result<u32> {
    let entry = nix::unistd::User::from_name(name).map_err(|error| {
        io::Error::new(io::Error::from(error).kind(), format!("cannot look up Studio account {name:?}: {error}"))
    })?;
    let user = entry.ok_or_else(|| {
        io::Error::new(io::ErrorKind::NotFound, format!("Studio account {name:?} does not exist"))
    })?;
    if user.uid.is_root() {
        return Err(io::Error::new(io::ErrorKind::PermissionDenied, "Studio requires a non-root account"));
    }
    Ok(user.uid.as_raw())
}

impl StudioProcess {
    pub fn start(socket: &Path, port: &str, studio_user: Option<&str>) -> io::Result<Option<Self>> {
        let executable = std::env::current_exe()?;
        let root = executable.parent().and_then(Path::parent).and_then(Path::parent)
            .ok_or_else(|| io::Error::other("cannot locate robot runtime directory"))?;
        let script = script_path(&executable).ok_or_else(|| io::Error::other("cannot locate Studio directory"))?;
        if !script.is_file() { return Ok(None); }
        #[cfg(unix)]
        let mut command = {
            if nix::unistd::Uid::effective().is_root() {
                // Older service units identify the UNO Q by its bridge port.
                let default_user = if port == "/run/wonderduck-unoq/bus" { "arduino" } else { "wonderduck" };
                let uid = studio_uid(studio_user.unwrap_or(default_user))?;
                std::os::unix::fs::chown(socket, Some(uid), None)?;
                let mut command = Command::new("/usr/bin/sudo");
                command.args(["-n", "-H", "-u", &format!("#{uid}"), "--", "/usr/bin/python3"]);
                command
            } else {
                Command::new("python3")
            }
        };
        #[cfg(not(unix))]
        let mut command = Command::new("python3");
        command.arg(&script).args(["--studio", "--port", "8090", "--hz", "20", "--serial"])
            .arg(port).arg("--imu-source").arg("id200").arg("--robotd-socket").arg(socket)
            .arg("--robot-root").arg(root)
            .stdin(Stdio::null());
        #[cfg(target_os = "linux")]
        {
            let parent = unsafe { libc::getpid() };
            command.process_group(0);
            // SAFETY: this child setup only uses async-signal-safe libc calls.
            unsafe {
                command.pre_exec(move || {
                    if libc::prctl(libc::PR_SET_PDEATHSIG, libc::SIGTERM) != 0 {
                        return Err(io::Error::last_os_error());
                    }
                    if libc::getppid() != parent { return Err(io::Error::from_raw_os_error(libc::ESRCH)); }
                    Ok(())
                });
            }
        }
        let child = command.spawn()?;
        tracing::info!(pid = ?child.id(), path = %script.display(), "Studio started");
        Ok(Some(Self { child }))
    }

    pub async fn stop(mut self) {
        let Some(pid) = self.child.id() else { return; };
        #[cfg(unix)]
        if unsafe { libc::kill(pid as libc::pid_t, libc::SIGTERM) } != 0 {
            tracing::warn!(error = %io::Error::last_os_error(), "cannot signal Studio shutdown");
            return;
        }
        match tokio::time::timeout(Duration::from_secs(15), self.child.wait()).await {
            Ok(Ok(status)) => tracing::info!(%status, "Studio stopped"),
            Ok(Err(error)) => tracing::warn!(%error, "cannot wait for Studio shutdown"),
            Err(_) => tracing::error!("Studio is still closing its maintenance session"),
        }
    }
}

pub async fn wait_for_exit(client: &mut Option<StudioProcess>) -> io::Result<std::process::ExitStatus> {
    let Some(client) = client else {
        return std::future::pending().await;
    };
    client.child.wait().await
}

#[cfg(all(test, unix))]
mod tests {
    use super::*;

    #[test]
    fn studio_rejects_root_and_unknown_accounts() {
        assert_eq!(studio_uid("root").unwrap_err().kind(), io::ErrorKind::PermissionDenied);
        let missing = "wonderduck-test-missing-account";
        assert!(studio_uid(missing).unwrap_err().to_string().contains(missing));
    }
}
