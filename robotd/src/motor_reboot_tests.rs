use super::*;

#[tokio::test]
async fn reboot_is_admitted_by_the_active_motor_backend_before_changing_control() {
    for physical_bus in [Some(BusProtocol::Hx), Some(BusProtocol::Dynamixel), None] {
        let mut params = Params::default();
        // Fake and simulator backends may run with an HX configuration.
        params.bus.protocol = physical_bus.unwrap_or(BusProtocol::Hx);
        let intents = Arc::new(Intents::new());
        let state = Arc::new(RobotState::new(
            &params, Path::new("/test/robotd.toml"), intents.clone(), physical_bus,
        ));
        let mut session = human_control::Session::new();
        {
            let mut guard = state.human_control.lock();
            let source = proto::HumanControlSource::Web;
            assert!(guard.register(&mut session, source).accepted);
            assert!(guard.acquire(&session, source).accepted);
        }
        let (server, client) = UnixStream::pair().unwrap();
        let serve = handle_session(state.clone(), intents.clone(), server, false, &mut session);
        let exercise = async {
            let (read, mut write) = client.into_split();
            let mut lines = BufReader::new(read).lines();
            let supported = physical_bus != Some(BusProtocol::Hx);
            for ids in [vec![10], vec![]] {
                intents.set_enabled(true);
                let call = proto::Call::RobotRebootMotors(proto::RebootMotorsParams { ids: ids.clone() });
                write_line(&mut write, &proto::Request::call(proto::Id::Number(1), &call)).await.unwrap();
                let line = lines.next_line().await.unwrap().unwrap();
                let response: proto::Response = serde_json::from_str(&line).unwrap();
                let result: proto::IntentResult = response.result_as().unwrap();
                assert_eq!(result.accepted, supported);
                if !supported {
                    assert_eq!(result.reason.as_deref(), Some("HX 舵机不支持重启"));
                    assert!(!state.human_control.lock().action_pending());
                }
                assert_eq!(intents.enabled(), !supported);
                assert_eq!(intents.take_reboot_motors(), supported.then_some(ids));
            }
        };
        let (result, ()) = tokio::join!(serve, exercise);
        result.unwrap();
    }
}

#[test]
fn simultaneous_reboots_preserve_all_requested_targets() {
    let intents = Intents::new();
    intents.request_reboot_motors(vec![10, 11]);
    intents.request_reboot_motors(vec![11, 12]);
    assert_eq!(intents.take_reboot_motors(), Some(vec![10, 11, 12]));
    for requests in [[vec![], vec![10]], [vec![10], vec![]]] {
        for ids in requests { intents.request_reboot_motors(ids); }
        assert_eq!(intents.take_reboot_motors(), Some(vec![]));
    }
}
