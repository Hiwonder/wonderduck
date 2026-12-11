use std::time::Duration;

use super::{ACCESSORY_SERVO_IDS, ACCELERATION, HX_BUS_JOINT_IDS, HxIo, IoError, ReadFailureReason, Result, ServoRelease, drain_status_port};

const SERVO_ID_REGISTER: u8 = 5;
const TEMPERATURE_LIMIT: u8 = 13;
const POSITION_PID: u8 = 21;
const MINIMUM_START_TORQUE: u8 = 24;
const NVS_WRITE_PROTECTION: u8 = 55;
const POSITION_PID_EXPECTED: [u8; 3] = [15, 0, 0];
const TEMPERATURE_LIMIT_EXPECTED: u8 = 120;
const CONFIG_READ_ATTEMPTS: usize = 3;
// Includes both persistent configuration and the motion registers at 41..48.
const STARTUP_BLOCK_LENGTH: u8 = 48;

struct Change {
    address: u8,
    actual: Vec<u8>,
    expected: Vec<u8>,
}

pub(super) fn servo_failure(id: u8, error: &IoError) -> String {
    let detail = match error {
        IoError::ReadFailure(failure) => {
            let mut text = String::new();
            let _ = failure.write_reason(&mut text);
            text
        }
        _ => error.to_string().chars().take(240).collect(),
    };
    format!("ID {id}: {detail}")
}

pub(super) fn startup_check_result(fixed: usize, failed: Vec<String>) -> Result<usize> {
    if failed.is_empty() {
        Ok(fixed)
    } else {
        Err(IoError::Bus(format!("HX startup servo checks failed: {}", failed.join("; "))))
    }
}

impl HxIo {
    /// Verify the optional wing servos independently during startup.
    pub fn detect_startup_wing_servos(&mut self) -> [bool; 2] {
        ACCESSORY_SERVO_IDS.map(|id| {
            self.read_register_block(id, SERVO_ID_REGISTER, 1)
                .is_ok_and(|data| data.as_slice() == [id])
        })
    }

    /// Verify a detected wing's position P and correct it only when safe to write.
    pub fn check_startup_wing_position_gain(&mut self, id: u8, minimum_voltage: f64) -> Result<bool> {
        let expected = [POSITION_PID_EXPECTED[0]];
        let actual = self.read_configuration(id, POSITION_PID, 1)?;
        if actual == expected {
            return Ok(false);
        }
        match self.read_released_servo(id, minimum_voltage)? {
            ServoRelease::Verified => self.with_configuration_unlocked(id, |io| {
                io.write_configuration_verified(id, POSITION_PID, &expected)
            })?,
            ServoRelease::TorqueEnabled => {
                return Err(IoError::Bus(format!("ID {id} 写入位置 P 前需要卸力")));
            }
            ServoRelease::Unverified(reason) => return Err(IoError::Bus(reason)),
            ServoRelease::NoReply => return Err(IoError::Bus(format!("ID {id} 舵机无回复"))),
        }
        tracing::info!("ID {id} startup position P corrected from {} to {}", actual[0], expected[0]);
        Ok(true)
    }

    /// Confirm live settings without changing torque or the current position.
    /// Correct registers only after verified release and within the write budget.
    pub fn check_servo_at_startup(&mut self, id: u8, minimum_voltage: f64, remaining: &mut u8) -> Result<usize> {
        let (count, block) = match self.read_released_servo(id, minimum_voltage)? {
            ServoRelease::Verified if *remaining > 0 => {
                *remaining -= 1;
                self.check_one_servo_startup(id)?
            }
            ServoRelease::Verified => (0, self.read_verified_startup_configuration(id)?),
            ServoRelease::TorqueEnabled => {
                let block = self.read_verified_startup_configuration(id)
                    .map_err(|error| IoError::Bus(format!("ID {id} 带扭矩时启动参数检查失败，写入参数前需要卸力：{error}")))?;
                (0, block)
            }
            ServoRelease::Unverified(reason) => return Err(IoError::Bus(reason)),
            ServoRelease::NoReply => return Err(IoError::Bus(format!("ID {id} 舵机无回复"))),
        };
        self.cache_startup_configuration(id, &block);
        Ok(count)
    }

    fn read_verified_startup_configuration(&mut self, id: u8) -> Result<Vec<u8>> {
        let block = self.read_configuration(id, 0, STARTUP_BLOCK_LENGTH)?;
        Self::verify_servo_motion_register_block(id, &block[usize::from(ACCELERATION)..])?;
        if let Some(change) = servo_configuration_changes(id, &block).first() {
            return Err(IoError::Bus(format!(
                "ID {id} 寄存器 {} 读回 {:?}，预期 {:?}", change.address, change.actual, change.expected
            )));
        }
        Ok(block)
    }

    pub(super) fn check_servo_startup_configuration(&mut self) -> Result<usize> {
        self.invalidate_observation_configuration();
        let mut fixed = 0;
        let mut failed = Vec::new();
        for id in HX_BUS_JOINT_IDS {
            match self.check_one_servo_startup(id) {
                Ok((count, block)) => {
                    fixed += count;
                    self.cache_startup_configuration(id, &block);
                }
                Err(error) => {
                    tracing::debug!(id, %error, "HX startup servo check failed");
                    failed.push(servo_failure(id, &error));
                    // A bus whose late replies cannot be drained must not receive
                    // additional configuration writes, even for other servos.
                    if self.status_unconfirmed { break; }
                }
            }
        }
        if failed.is_empty() {
            tracing::info!(servos = HX_BUS_JOINT_IDS.len(), corrected = fixed,
                "HX startup configuration verified");
        }
        startup_check_result(fixed, failed)
    }

    fn check_one_servo_startup(&mut self, id: u8) -> Result<(usize, Vec<u8>)> {
        // One addressed read supplies both sets of parameters. If this servo
        // times out, the next request targets another ID; it cannot accept a
        // delayed reply from this servo as its own.
        let mut block = self.read_register_block(id, 0, STARTUP_BLOCK_LENGTH)?;
        let mut fixed = self.check_servo_motion_registers_of(id, &block[usize::from(ACCELERATION)..])?;
        fixed += self.correct_servo_configuration(id, &mut block)?;
        Ok((fixed, block))
    }

    fn correct_servo_configuration(&mut self, id: u8, block: &mut [u8]) -> Result<usize> {
        let changes = servo_configuration_changes(id, block);
        if changes.is_empty() { return Ok(0); }

        self.with_configuration_unlocked(id, |io| {
            for change in &changes {
                tracing::warn!(id, address = change.address, actual = ?change.actual,
                    expected = ?change.expected, "correcting HX startup configuration");
                io.write_configuration_verified(id, change.address, &change.expected)?;
                let start = usize::from(change.address);
                block[start..start + change.expected.len()].copy_from_slice(&change.expected);
            }
            Ok(changes.len())
        })
    }

    fn with_configuration_unlocked<T>(
        &mut self, id: u8, operation: impl FnOnce(&mut Self) -> Result<T>,
    ) -> Result<T> {
        let lock = self.read_configuration(id, NVS_WRITE_PROTECTION, 1)?;
        let was_locked = match lock.as_slice() {
            [0] => false,
            [1] => true,
            _ => return Err(IoError::Bus(format!(
                "HX startup configuration: ID {id} has invalid write protection {lock:?}"
            ))),
        };
        let result = (|| {
            if was_locked {
                self.write_configuration_verified(id, NVS_WRITE_PROTECTION, &[0])?;
            }
            operation(self)
        })();
        let restore = if was_locked {
            self.write_configuration_verified(id, NVS_WRITE_PROTECTION, &[1])
        } else {
            Ok(())
        };
        match (result, restore) {
            (Ok(value), Ok(())) => Ok(value),
            (Err(error), Ok(())) => Err(error),
            (Ok(_), Err(error)) => Err(IoError::Bus(format!(
                "HX startup configuration: ID {id} write protection restoration failed: {error}"
            ))),
            (Err(error), Err(restore_error)) => Err(IoError::Bus(format!(
                "HX startup configuration: ID {id} failed: {error}; write protection restoration failed: {restore_error}"
            ))),
        }
    }

    fn write_configuration_verified(&mut self, id: u8, address: u8, expected: &[u8]) -> Result<()> {
        self.sync_write_ids(address, expected.len() as u8, &[id], &[expected.to_vec()])?;
        let actual = self.read_configuration(id, address, expected.len() as u8)?;
        if actual != expected {
            return Err(IoError::Bus(format!(
                "HX startup configuration: ID {id} register {address} expected {expected:?}, got {actual:?}"
            )));
        }
        Ok(())
    }

    fn read_configuration(&mut self, id: u8, address: u8, length: u8) -> Result<Vec<u8>> {
        for attempt in 1..=CONFIG_READ_ATTEMPTS {
            match self.read_register_block(id, address, length) {
                Ok(data) => return Ok(data),
                Err(error) if matches!(&error,
                    IoError::ReadFailure(failure) if matches!(&failure.reason, ReadFailureReason::Timeout)) =>
                {
                    // A retry or lock restoration addresses the same servo; wait
                    // for late replies so a reply to another register cannot be
                    // mistaken for the new request's confirmation.
                    if let Err(drain_error) = self.port_mut().and_then(drain_status_port) {
                        self.status_unconfirmed = true;
                        return Err(IoError::Bus(format!(
                            "HX startup configuration ID {id}: cannot settle serial bus: {drain_error}"
                        )));
                    }
                    if attempt == CONFIG_READ_ATTEMPTS { return Err(error); }
                    tracing::debug!(id, address, attempt, "retrying HX configuration read after timeout");
                    std::thread::sleep(Duration::from_millis(10));
                }
                Err(error) => return Err(error),
            }
        }
        unreachable!("configuration read loop always returns")
    }
}

fn servo_configuration_changes(id: u8, block: &[u8]) -> Vec<Change> {
    let mut changes = Vec::new();
    let mut require = |address: u8, expected: &[u8]| {
        let start = usize::from(address);
        let actual = &block[start..start + expected.len()];
        if actual != expected {
            changes.push(Change { address, actual: actual.to_vec(), expected: expected.to_vec() });
        }
    };
    for (offset, expected) in POSITION_PID_EXPECTED.iter().copied().enumerate() {
        require(POSITION_PID + offset as u8, &[expected]);
    }
    if id != 34 {
        require(TEMPERATURE_LIMIT, &[TEMPERATURE_LIMIT_EXPECTED]);
        require(MINIMUM_START_TORQUE, &[0, 0]);
    }
    changes
}
