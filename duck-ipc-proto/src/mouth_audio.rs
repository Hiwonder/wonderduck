use std::fs;
use std::io;
use std::path::{Path, PathBuf};

use serde::{Deserialize, Serialize};

pub const SETTINGS: &str = "target/mouth-audio.json";
pub const CUSTOM: &str = "target/mouth-clips";
const BUILTIN: &str = "target/prompt-sounds";
const BUNDLED: &str = "assets/prompt-sounds";

#[derive(Debug, Clone, PartialEq, Eq, Deserialize, Serialize)]
#[serde(default, deny_unknown_fields)]
pub struct Settings {
    pub random: bool,
    pub selected: String,
}

impl Default for Settings {
    fn default() -> Self {
        Self { random: true, selected: "builtin/duck1".into() }
    }
}

impl Settings {
    pub fn load() -> io::Result<Self> {
        match fs::read(SETTINGS) {
            Ok(bytes) => Ok(serde_json::from_slice(&bytes)?),
            Err(error) if error.kind() == io::ErrorKind::NotFound => Ok(Self::default()),
            Err(error) => Err(error),
        }
    }
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct Track {
    pub id: String,
    pub name: String,
    #[serde(skip)]
    pub path: PathBuf,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct Playlist {
    pub settings: Settings,
    pub tracks: Vec<Track>,
}

impl Playlist {
    pub fn load() -> io::Result<Self> {
        let tracks = tracks();
        let mut settings = Settings::load()?;
        if !tracks.iter().any(|track| track.id == settings.selected) {
            settings.selected = tracks.first().map_or_else(String::new, |track| track.id.clone());
        }
        Ok(Self { settings, tracks })
    }
}

pub fn tracks() -> Vec<Track> {
    let mut tracks: Vec<_> = (1..=16).filter_map(|index| {
        let name = format!("duck{index}");
        let file = format!("{name}.wav");
        let path = [BUILTIN, BUNDLED].into_iter()
            .map(|directory| Path::new(directory).join(&file))
            .find(|path| path.is_file())?;
        Some(Track { id: format!("builtin/{name}"), name, path })
    }).collect();
    let mut custom: Vec<_> = fs::read_dir(CUSTOM).into_iter().flatten().filter_map(|entry| {
        let entry = entry.ok()?;
        let path = entry.path();
        if !entry.file_type().ok()?.is_file() || path.extension()?.to_str()? != "wav" {
            return None;
        }
        let name = path.file_stem()?.to_str()?.to_owned();
        Some(Track { id: format!("custom/{name}"), name, path })
    }).collect();
    custom.sort_by(|left, right| left.name.cmp(&right.name));
    tracks.extend(custom);
    tracks
}
