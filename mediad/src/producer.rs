//! Metadata advertised by the local WebRTC producer and frame stream.
use duck_ipc_proto as proto;

fn identity(path: &str) -> Option<String> {
    let raw = std::fs::read_to_string(path).ok()?;
    let value = raw.split('\0').next()?.trim();
    (!value.is_empty() && !value.chars().any(char::is_control)).then(|| value.to_owned())
}

/// What a peer learns about this robot from the producer list.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Producer {
    pub name: Option<String>,
    pub serial: Option<String>,
    /// The release this process was installed as, or the build it was compiled from.
    pub release: String,
    pub api_version: u32,
    /// The active capture source is the simulator.
    pub simulated: bool,
}

impl Producer {
    /// Use the installed release directory when available, falling back to the build identity.
    pub fn local(build: proto::BuildInfo) -> Self {
        let release = std::env::current_exe()
            .ok()
            .and_then(|exe| proto::release_from_path(&exe.display().to_string()))
            .map(|version| version.to_string())
            .unwrap_or_else(|| build.to_string());

        Self {
            name: identity("/etc/hostname"),
            serial: identity("/proc/device-tree/serial-number"),
            simulated: false,
            release,
            api_version: proto::API_VERSION,
        }
    }

    pub fn fields(&self) -> Vec<(&'static str, String)> {
        let mut fields = Vec::new();
        if let Some(name) = &self.name {
            fields.push(("name", name.clone()));
        }
        if let Some(serial) = &self.serial {
            fields.push(("serial", serial.clone()));
        }
        if self.simulated {
            // Only when true, for the reason the fields above are only present when known: a
            // client reading `simulated: "false"` off every real robot learns nothing, and the key
            // is worth noticing exactly where it appears.
            fields.push(("simulated", "true".to_owned()));
        }
        fields.push(("release", self.release.clone()));
        fields.push(("api_version", self.api_version.to_string()));
        fields
    }
}
