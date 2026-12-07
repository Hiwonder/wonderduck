//! Optional servo diagnostics must not create shared-bus traffic during control.

use super::*;
use crate::servo_diagnostics::{self as runtime, Capture};

impl HxIo {
    pub fn set_servo_diagnostics_ids(&mut self, ids: Vec<u8>) -> Result<()> {
        runtime::validate_ids(&ids)?;
        self.servo_diagnostics_ids = ids;
        if !self.servo_diagnostics_ids.is_empty() {
            tracing::warn!("additional servo diagnostics unavailable during control; primary feedback remains recorded");
        }
        Ok(())
    }

    pub(super) fn capture_servo_diagnostics(&mut self, budget: Duration) -> Option<Capture> {
        if self.servo_diagnostics_ids.is_empty() { return None; }
        let mut capture = Capture::pending(budget);
        capture.status = "unavailable";
        capture.ids = self.servo_diagnostics_ids.clone();
        capture.error = Some("additional servo diagnostics unavailable during active shared-bus control".into());
        Some(capture)
    }
}
