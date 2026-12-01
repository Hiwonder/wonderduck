//! RPCs accepted by the local WebRTC control channel.
use duck_ipc_proto as proto;

pub(crate) fn route_for(call: &proto::Call) -> Option<(proto::Service, proto::Lane)> {
    use proto::Call::*;
    match call {
        RobotMove(_)
        | RobotPrecisionMove(_)
        | RobotHead(_)
        | RobotLook(_)
        | RobotPose(_)
        | RobotMouth(_)
        | RobotDo(_)
        | RobotSound(_)
        | RobotSoundClip(_)
        | RobotHealth
        | RobotMode
        | RobotSubscribe(_)
        | RobotEnable(_)
        | RobotInit
        | RobotRelax
        | RobotRebootMotors(_)
        | RobotRest
        | RobotStop
        | RobotShutdown
        | RobotLoadPolicy(_)
        | RobotManagedModels
        | RobotModelUpdateStatus(_)
        | PadBindings
        | PadBind(_)
        | RobotSkills
        | RobotSetSkill(_)
        | RobotRemoveSkill(_)
        | RobotPolicies
        | RobotModel
        | RobotReloadPolicies
        | PadInput
        | TofStream
        | HeadImuStream => Some(call.destination()),
        _ => None,
    }
}

/// The refusal a peer gets, naming the method so a client can report which call was declined.
pub(crate) fn refusal(call: &proto::Call) -> proto::Error {
    proto::Error::new(
        proto::code::METHOD_NOT_FOUND,
        format!("{} is not available over WebRTC", call.method()),
    )
}

#[cfg(test)]
mod tests {
    use super::*;
    use proto::{Call, Lane, Service};

    #[test]
    fn local_mode_and_observation_routes_keep_their_destinations() {
        assert_eq!(
            route_for(&Call::RobotMode),
            Some((Service::Robot, Lane::Prompt))
        );
        assert_eq!(
            route_for(&Call::PadBindings),
            Some((Service::Robot, Lane::Prompt))
        );
        assert_eq!(
            route_for(&Call::PadInput),
            Some((Service::Pad, Lane::Stream))
        );
        for call in [Call::TofStream, Call::HeadImuStream] {
            assert_eq!(route_for(&call), Some((Service::Tof, Lane::Stream)));
        }
        assert_eq!(route_for(&Call::RobotSafeToRestart), None);
    }
}
