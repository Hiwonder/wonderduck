import importlib.util
from pathlib import Path
import queue
import sys
import tempfile
import threading
import unittest
from unittest.mock import Mock, patch


SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))
import network_announcement

spec = importlib.util.spec_from_file_location("prompt_sounds", SCRIPTS / "prompt-sounds.py")
prompt_sounds = importlib.util.module_from_spec(spec)
spec.loader.exec_module(prompt_sounds)


class FastQueue(queue.Queue):
    def get(self, block=True, timeout=None):
        return super().get(block, min(timeout, .01) if timeout is not None else None)


class NetworkAnnouncementTests(unittest.TestCase):
    def test_announcements_follow_current_language_and_restore_default_after_reboot(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            language, boot_id = root / "language.json", root / "boot-id"
            service = network_announcement.NetworkAnnouncements(language=language)
            boot_id.write_text("boot-one", encoding="ascii")
            with patch.object(network_announcement, "BOOT_ID_PATH", boot_id):
                language.write_text('{"language":"en"}', encoding="utf-8")
                self.assertEqual(service.studio_language(), "en")
                language.write_text('{"language":"zh","default_language":"en","boot_id":"boot-one"}', encoding="utf-8")
                self.assertEqual(service.studio_language(), "zh")
                boot_id.write_text("boot-two", encoding="ascii")
                self.assertEqual(service.studio_language(), "en")

    def test_service_restart_requests_a_fresh_network_announcement(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            marker, settings = root / "played", root / "settings.json"
            marker.touch()
            settings.write_text('{"enabled": true}', encoding="utf-8")
            service = network_announcement.NetworkAnnouncements(
                marker=marker, settings=settings, language=root / "language.json")
            service.requests = FastQueue()
            worker = threading.Thread(target=service._work)
            with patch.object(network_announcement, "active_network", return_value=("ip", "192.168.1.10")), \
                    patch.object(network_announcement, "render", return_value=b"audio"):
                worker.start()
                try:
                    self.assertTrue(service.queue_current())
                    audio, automatic, generation = service.ready.get(timeout=2)[:3]
                    self.assertEqual((audio, automatic, generation), (b"audio", True, service.current_generation()))
                finally:
                    service.stopping.set()
                    worker.join(timeout=2)
            settings.write_text('{"enabled": false}', encoding="utf-8")
            self.assertFalse(service.queue_current())

    def test_restart_announcement_waits_for_network_switch(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            marker = root / "played"
            marker.touch()
            service = network_announcement.NetworkAnnouncements(
                marker=marker, settings=root / "settings.json", language=root / "language.json")
            service.requests = FastQueue()
            service.queue_switch("station", "new-network")
            service.queue_current()
            observations = [("ip", "192.168.1.10", "old-network"),
                            ("ip", "192.168.2.20", "new-network"),
                            ("ip", "192.168.2.20", "new-network")]
            worker = threading.Thread(target=service._work)
            with patch.object(network_announcement, "active_network_state", side_effect=observations), \
                    patch.object(network_announcement, "active_network") as old_network, \
                    patch.object(network_announcement, "render", return_value=b"audio") as render:
                worker.start()
                try:
                    self.assertEqual(service.ready.get(timeout=2)[0], b"audio")
                finally:
                    service.stopping.set()
                    worker.join(timeout=2)
            old_network.assert_not_called()
            self.assertEqual(render.call_args.args[:2], ("ip", "192.168.2.20"))

    def test_no_automatic_announcement_before_robot_is_ready(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            service = network_announcement.NetworkAnnouncements(marker=root / "played", settings=root / "settings")
            service.requests = FastQueue()
            worker = threading.Thread(target=service._work)
            with patch.object(network_announcement, "active_network") as current:
                worker.start()
                try:
                    with self.assertRaises(queue.Empty):
                        service.ready.get(timeout=.1)
                finally:
                    service.stopping.set()
                    worker.join(timeout=2)
                current.assert_not_called()

    def test_full_request_queue_keeps_accepted_switch_valid(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            settings = root / "settings"
            service = network_announcement.NetworkAnnouncements(settings=settings)
            service.requests = queue.Queue(maxsize=1)
            self.assertTrue(service.queue_switch("station", "network"))
            self.assertEqual(service.current_generation(), 1)
            with self.assertRaises(queue.Full):
                service.queue_current()
            with self.assertRaises(queue.Full):
                service.queue_switch("ap")
            self.assertEqual(service.current_generation(), 1)
            settings.write_text('{"enabled": false}', encoding="utf-8")
            self.assertFalse(service.queue_current())
            self.assertEqual(service.current_generation(), 2)

    def test_current_robot_instance_is_announced_only_once(self):
        service = prompt_sounds.PromptService.__new__(prompt_sounds.PromptService)
        service.audio_enabled = True
        service.socket_path = Path("/robot.sock")
        service.startup_instance = None
        service.startup_played = None
        service.network = object()
        service.network_played = "first"
        service.network_startup_pending = False
        service.network_startup_generation = None
        with patch.object(prompt_sounds, "robot_instance", return_value="first"), \
                patch.object(prompt_sounds, "robot_result", return_value={"healthy": True}):
            service.check_startup(1)
        # A failed startup sound does not replay an already completed network
        # announcement when the prompt service itself restarts.
        self.assertTrue(service.startup_pending)
        self.assertFalse(service.network_startup_pending)
        with patch.object(prompt_sounds, "robot_instance", return_value="second"), \
                patch.object(prompt_sounds, "robot_result", return_value={"healthy": True}):
            service.check_startup(2)
        self.assertTrue(service.network_startup_pending)

    def test_legacy_marker_and_already_played_startup_still_announce_network(self):
        service = prompt_sounds.PromptService.__new__(prompt_sounds.PromptService)
        service.audio_enabled = True
        service.socket_path = Path("/robot.sock")
        service.startup_instance = None
        service.startup_played = "first"
        service.network = object()
        service.network_played = None
        service.network_startup_pending = False
        service.network_startup_generation = None
        with patch.object(prompt_sounds, "robot_instance", return_value="first"), \
                patch.object(prompt_sounds, "robot_result", return_value={"healthy": True}):
            service.check_startup(1)
        self.assertFalse(service.startup_pending)
        self.assertTrue(service.network_startup_pending)

    def test_successful_automatic_playback_records_its_robot_instance(self):
        with tempfile.TemporaryDirectory() as directory:
            service = prompt_sounds.PromptService.__new__(prompt_sounds.PromptService)
            service.network = Mock(marker=Path(directory) / "played")
            service.pending_network = (b"audio", True, 1, "ip", "192.168.1.10", "zh")
            service.child_network_instance = "first"
            service.startup_instance = "first"
            service.network_startup_pending = True
            service.network_startup_generation = 1
            service.child = Mock()
            service.child.poll.return_value = 0
            service.child_kind = "network"
            service.child_started = 1
            service.child_timeout = 5
            service.finish_child(2)
            self.assertEqual(service.network.marker.read_text(), "first\n")
            self.assertFalse(service.network_startup_pending)
            self.assertIsNone(service.network_startup_generation)

    def test_playback_uses_language_current_at_playback_time(self):
        service = network_announcement.NetworkAnnouncements()
        item = (b"old", True, 1, "ip", "192.168.1.10", "zh")
        with patch.object(service, "studio_language", return_value="en"), \
                patch.object(network_announcement, "render", return_value=b"english") as render:
            self.assertEqual(service.refresh_language(item), (b"english", True, 1, "ip", "192.168.1.10", "en"))
        render.assert_called_once_with("ip", "192.168.1.10", service.clips, "en")
