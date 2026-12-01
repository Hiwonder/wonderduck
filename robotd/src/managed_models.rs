//! Transaction state and durable paths for online policy changes.

use std::collections::{BTreeMap, HashMap};
use std::io::Write;
use std::path::{Path, PathBuf};
use std::sync::{Arc, Mutex};
use std::sync::atomic::{AtomicBool, AtomicU64, Ordering};

use arc_swap::{ArcSwap, ArcSwapOption};
use duck_ipc_proto as proto;

pub struct Operation {
    pub id: String,
    pub result: ArcSwap<proto::ModelUpdateResult>,
}

pub struct Request {
    pub operation: Arc<Operation>,
    pub model: String,
    pub path: PathBuf,
    pub expected_sha256: String,
    pub candidate_sha256: String,
}

pub struct Shared {
    pub models: ArcSwap<Vec<proto::ManagedModel>>,
    pub active: ArcSwapOption<String>,
    pub busy: AtomicBool,
    uncertain: AtomicBool,
    pub gate: Mutex<()>,
    request: ArcSwapOption<Request>,
    operations: Mutex<HashMap<String, Arc<Operation>>>,
    counter: AtomicU64,
}

impl Default for Shared {
    fn default() -> Self {
        Self {
            models: ArcSwap::from_pointee(Vec::new()),
            active: ArcSwapOption::empty(),
            busy: AtomicBool::new(false),
            uncertain: AtomicBool::new(false),
            gate: Mutex::new(()),
            request: ArcSwapOption::empty(),
            operations: Mutex::new(HashMap::new()),
            counter: AtomicU64::new(0),
        }
    }
}

impl Shared {
    pub fn matches_current(&self, id: &str, expected: &str) -> bool {
        match self.models.load().iter().find(|model| model.id == id) {
            Some(model) => model.sha256 == expected,
            None => proto::is_custom_model_id(id) && expected.is_empty(),
        }
    }

    pub fn unresolved(&self) -> bool {
        self.busy.load(Ordering::Acquire) || self.uncertain.load(Ordering::Acquire)
    }

    pub fn submit(&self, params: &proto::ApplyModelParams) -> proto::ApplyModelResult {
        let refuse = |reason: String| proto::ApplyModelResult {
            accepted: false, operation_id: None, reason: Some(reason),
        };
        if self.uncertain.load(Ordering::Acquire) {
            return refuse("上次模型更新状态未知，请重启服务后再操作".into());
        }
        let clear_slot = params.path == "none" && params.candidate_sha256.is_empty()
            && (params.id == "velstand"
                || (proto::is_custom_model_id(&params.id) && !params.expected_sha256.is_empty()));
        if !clear_slot && !Path::new(&params.path).is_absolute() {
            return refuse("模型路径必须是绝对路径".into());
        }
        if !self.matches_current(&params.id, &params.expected_sha256) {
            return refuse("模型已变化或未加载，请刷新后重试".into());
        }
        if self.busy.compare_exchange(false, true, Ordering::AcqRel, Ordering::Acquire).is_err() {
            return refuse("另一项模型更新正在进行".into());
        }
        let count = self.counter.fetch_add(1, Ordering::Relaxed);
        let epoch = std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH)
            .expect("system clock before Unix epoch").as_nanos();
        let id = format!("{}-{epoch}-{count}", std::process::id());
        let operation = Arc::new(Operation {
            id: id.clone(),
            result: ArcSwap::from_pointee(proto::ModelUpdateResult {
                operation_id: id.clone(), state: "pending".into(), error: None,
            }),
        });
        self.operations.lock().expect("operation mutex").insert(id.clone(), Arc::clone(&operation));
        self.request.store(Some(Arc::new(Request {
            operation, model: params.id.clone(), path: PathBuf::from(&params.path),
            expected_sha256: params.expected_sha256.clone(),
            candidate_sha256: params.candidate_sha256.clone(),
        })));
        proto::ApplyModelResult { accepted: true, operation_id: Some(id), reason: None }
    }

    pub fn take(&self) -> Option<Arc<Request>> { self.request.swap(None) }

    pub fn finish(&self, operation: &Operation, status: &str, error: Option<String>) {
        operation.result.store(Arc::new(proto::ModelUpdateResult {
            operation_id: operation.id.clone(), state: status.into(), error,
        }));
        if status == "uncertain" { self.uncertain.store(true, Ordering::Release); }
        self.busy.store(false, Ordering::Release);
    }

    pub fn status(&self, id: &str) -> Option<proto::ModelUpdateResult> {
        self.operations.lock().expect("operation mutex").get(id)
            .map(|operation| operation.result.load().as_ref().clone())
    }
}

#[derive(Debug, Clone, PartialEq, Eq, serde::Serialize, serde::Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Entry {
    pub path: PathBuf,
    pub sha256: String,
}

pub type Paths = BTreeMap<String, Entry>;

fn config_path(params_path: &Path) -> PathBuf { params_path.with_extension("models.json") }

pub fn load(params_path: &Path) -> Result<Paths, String> {
    let path = config_path(params_path);
    match std::fs::read(&path) {
        Ok(bytes) => serde_json::from_slice(&bytes).map_err(|e| format!("{}: {e}", path.display())),
        Err(error) if error.kind() == std::io::ErrorKind::NotFound => Ok(Paths::new()),
        Err(error) => Err(format!("{}: {error}", path.display())),
    }
}

/// Prepare a replacement configuration without changing what a restart would load.
pub fn stage(params_path: &Path, id: &str, model: &str, path: &Path, sha256: &str) -> Result<StagedConfig, String> {
    let mut paths = load(params_path)?;
    if proto::is_custom_model_id(model) && crate::params::is_none_sentinel(path) {
        if paths.remove(model).is_none() {
            return Err("该自定义模型未登记在模型管理中".into());
        }
    } else {
        paths.insert(model.to_owned(), Entry { path: path.to_owned(), sha256: sha256.to_owned() });
    }
    stage_paths(params_path, id, &paths)
}

fn stage_paths(params_path: &Path, id: &str, paths: &Paths) -> Result<StagedConfig, String> {
    let final_path = config_path(params_path);
    let staged = final_path.with_extension(format!("models.{id}.tmp"));
    let data = serde_json::to_vec_pretty(paths).map_err(|e| e.to_string())?;
    let mut file = std::fs::OpenOptions::new().write(true).create_new(true).open(&staged)
        .map_err(|e| format!("{}: {e}", staged.display()))?;
    // Own the name only after create_new succeeds. A write error must not remove an
    // earlier operation's file if the exclusive open itself failed.
    let config = StagedConfig { temporary: staged, destination: final_path, renamed: false };
    file.write_all(&data).and_then(|()| file.sync_all())
        .map_err(|e| format!("{}: {e}", config.temporary.display()))?;
    Ok(config)
}

/// Keep the established slot API and managed paths consistent on later restarts.
pub fn record_legacy(params_path: &Path, slots: &[crate::params::Slot], path: Option<&Path>) -> Result<(), String> {
    let mut paths = load(params_path)?;
    let before = paths.clone();
    for slot in slots {
        match path {
            Some(path) if !crate::params::is_none_sentinel(path) => {
                use sha2::{Digest, Sha256};
                let bytes = std::fs::read(path).map_err(|e| format!("{}: {e}", path.display()))?;
                let sha256 = Sha256::digest(&bytes).iter().map(|b| format!("{b:02x}")).collect();
                paths.insert(slot.as_str().to_owned(), Entry { path: path.to_owned(), sha256 });
            }
            _ => { paths.remove(slot.as_str()); }
        }
    }
    if paths == before { return Ok(()); }
    let nonce = std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH)
        .map_err(|e| e.to_string())?.as_nanos();
    let id = format!("legacy-{}-{nonce}", std::process::id());
    stage_paths(params_path, &id, &paths)?.commit().map_err(|error| match error {
        CommitError::NotApplied(error) | CommitError::Uncertain(error) => error,
    })
}

pub enum CommitError { NotApplied(String), Uncertain(String) }

/// Dropping an unpublished configuration, including one left in a worker channel,
/// removes only the unique temporary file this operation created.
pub struct StagedConfig {
    temporary: PathBuf,
    destination: PathBuf,
    renamed: bool,
}

impl Drop for StagedConfig {
    fn drop(&mut self) {
        if !self.renamed && let Err(error) = std::fs::remove_file(&self.temporary)
            && error.kind() != std::io::ErrorKind::NotFound
        {
            tracing::warn!(%error, path = %self.temporary.display(), "cannot remove staged model configuration");
        }
    }
}

impl StagedConfig {
    fn commit(mut self) -> Result<(), CommitError> {
        std::fs::rename(&self.temporary, &self.destination)
            .map_err(|e| CommitError::NotApplied(format!("{}: {e}", self.destination.display())))?;
        self.renamed = true;
        let directory = self.destination.parent().unwrap_or_else(|| Path::new("."));
        std::fs::File::open(directory).and_then(|directory| directory.sync_all())
            .map_err(|e| CommitError::Uncertain(format!("配置已替换，但无法同步目录 {}: {e}", directory.display())))
    }

    pub fn commit_checked(self, candidate: &Path, expected: &str) -> Result<(), CommitError> {
        if !crate::params::is_none_sentinel(candidate) {
            use sha2::{Digest, Sha256};
            let bytes = std::fs::read(candidate)
                .map_err(|error| CommitError::NotApplied(format!("{}: {error}", candidate.display())))?;
            let digest = Sha256::digest(&bytes).iter().map(|b| format!("{b:02x}")).collect::<String>();
            if digest != expected {
                return Err(CommitError::NotApplied("模型文件在校验期间发生变化".into()));
            }
        }
        self.commit()
    }
}

pub fn apply_paths(policy: &mut crate::params::PolicyParams, paths: &Paths) {
    for (id, entry) in paths {
        if let Some(slot) = crate::params::Slot::parse(id) {
            let resolved = policy.resolved();
            if slot == crate::params::Slot::Velstand && resolved.velstand_available {
                let path = (!crate::params::is_none_sentinel(&entry.path)).then(|| entry.path.clone());
                policy.set_slot(slot, path);
            } else if resolved.slot(slot).is_some() {
                policy.set_slot(slot, Some(entry.path.clone()));
            }
        } else if let Some(skill) = policy.skills.iter_mut().find(|skill| skill.name == *id) {
            skill.path = Some(entry.path.clone());
        } else if let Some(mut skill) = policy.resolved_skills().into_iter().find(|skill| skill.name == *id) {
            skill.path = Some(entry.path.clone());
            policy.skills.push(skill);
        } else if proto::is_custom_model_id(id) {
            policy.skills.push(custom_skill(id, &entry.path));
        }
    }
}

pub fn custom_skill(id: &str, path: &Path) -> robotd_params::SkillDef {
    robotd_params::SkillDef {
        name: id.to_owned(),
        path: Some(path.to_owned()),
        duration: 3.0,
        ..Default::default()
    }
}

pub fn verify_loaded(models: &[proto::ManagedModel], paths: &Paths) -> Result<(), String> {
    for model in models {
        if let Some(entry) = paths.get(&model.id)
            && !(model.id == "velstand" && model.path.is_empty()
                && crate::params::is_none_sentinel(&entry.path) && entry.sha256.is_empty())
            && (model.path != entry.path.display().to_string() || model.sha256 != entry.sha256)
        {
            return Err(format!("{} 内容与已保存的模型摘要不一致", model.id));
        }
    }
    Ok(())
}

#[cfg(test)]
mod stage_tests {
    use super::*;

    #[test]
    fn failed_and_abandoned_stages_preserve_the_last_published_configuration() {
        let directory = std::env::temp_dir().join(format!("robotd-model-stage-{}", std::process::id()));
        std::fs::create_dir(&directory).unwrap();
        let params = directory.join("robotd.toml");
        let live = config_path(&params);
        std::fs::write(&live, "{}").unwrap();
        let candidate = directory.join("model");
        std::fs::write(&candidate, "changed model").unwrap();
        let make_stage = || stage(&params, "check", "walk", &candidate, "expected").unwrap();

        let queued = make_stage();
        let temporary = queued.temporary.clone();
        // A create_new collision cannot unlink the first owner's file.
        assert!(stage(&params, "check", "walk", &candidate, "expected").is_err());
        assert!(temporary.is_file());
        let (send, receive) = std::sync::mpsc::sync_channel(1);
        assert!(send.send(queued).is_ok());
        drop(receive);
        assert!(!temporary.exists());
        assert_eq!(std::fs::read_to_string(&live).unwrap(), "{}");

        assert!(matches!(make_stage().commit_checked(&candidate, "expected"), Err(CommitError::NotApplied(_))));
        assert!(!temporary.exists());
        assert_eq!(std::fs::read_to_string(&live).unwrap(), "{}");
        assert!(make_stage().commit().is_ok());
        assert!(!temporary.exists());
        assert_eq!(load(&params).unwrap()["walk"].path, candidate);
        std::fs::remove_dir_all(directory).unwrap();
    }
}
