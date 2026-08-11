import threading
import time
import subprocess
from pathlib import Path

import cv2

from .detector import DrowsinessDetector


class CameraService:
    def __init__(self, settings, event_store):
        self.settings = settings
        self.event_store = event_store
        self.detector = None
        self.capture = None
        self.thread = None
        self.running = False
        self.frame = None
        self.lock = threading.Lock()
        self.last_event_at = 0.0
        self.last_event_state = None
        self.last_alarm_at = 0.0
        self.alarm_process = None
        self.status = {
            "running": False, "camera_ready": False, "state": "STOPPED",
            "severity": "info", "message": "Monitoring is stopped", "score": 0,
            "ear": 0, "mar": 0, "eye_closed_seconds": 0, "yawning": False,
            "yawn_count": 0, "head_yaw": 0, "fps": 0, "face_detected": False,
        }

    def start(self):
        if self.running:
            return True, "Monitoring is already running"
        camera = self.settings["camera"]
        self.capture = cv2.VideoCapture(int(camera["index"]))
        self.capture.set(cv2.CAP_PROP_FRAME_WIDTH, int(camera["width"]))
        self.capture.set(cv2.CAP_PROP_FRAME_HEIGHT, int(camera["height"]))
        if not self.capture.isOpened():
            self.capture.release()
            self.capture = None
            return False, "Unable to open camera. Check camera permissions and index."
        self.detector = DrowsinessDetector(self.settings)
        self.running = True
        self.status.update(running=True, camera_ready=True, state="STARTING", message="Starting camera")
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()
        return True, "Monitoring started"

    def stop(self):
        self.running = False
        if self.thread and self.thread.is_alive():
            self.thread.join(timeout=2)
        if self.capture:
            self.capture.release()
        self._stop_system_alarm()
        self.capture = None
        with self.lock:
            self.frame = None
            self.status.update(running=False, camera_ready=False, state="STOPPED", message="Monitoring is stopped")

    def _run(self):
        frames = 0
        fps_started = time.monotonic()
        while self.running and self.capture:
            success, frame = self.capture.read()
            if not success:
                self.status.update(camera_ready=False, state="CAMERA_ERROR", severity="danger", message="Camera frame unavailable")
                time.sleep(0.2)
                continue
            frame = cv2.flip(frame, 1)
            frame, metrics = self.detector.process(frame)
            frames += 1
            elapsed = time.monotonic() - fps_started
            fps = frames / elapsed if elapsed else 0
            metrics.update(running=True, camera_ready=True, fps=round(fps, 1))
            self._record_event(metrics)
            self._handle_system_alarm(metrics)
            cv2.putText(frame, metrics["state"], (20, 38), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (34, 211, 238), 2)
            encoded, buffer = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 82])
            if encoded:
                with self.lock:
                    self.frame = buffer.tobytes()
                    self.status = metrics
        self.running = False

    def _handle_system_alarm(self, metrics):
        """Play a repeating native alarm in addition to the browser alarm."""
        alert_config = self.settings["alerts"]
        alarm_states = {"DROWSY", "EYE_OBSTRUCTION", "INDEX_FINGER_ALERT"}
        if not alert_config.get("system_sound", True) or metrics["state"] not in alarm_states:
            self._stop_system_alarm()
            return

        now = time.monotonic()
        repeat_seconds = float(alert_config.get("repeat_seconds", 1.2))
        process_finished = self.alarm_process is None or self.alarm_process.poll() is not None
        if process_finished and now - self.last_alarm_at >= repeat_seconds:
            sound_path = self._sound_path()
            if sound_path.exists():
                self.alarm_process = subprocess.Popen(
                    ["afplay", "-v", "2", str(sound_path)],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
                self.last_alarm_at = now

    def _sound_path(self):
        configured = self.settings["alerts"].get(
            "macos_sound", "drowsy_app/static/audio/alert.mp3"
        )
        sound_path = Path(configured)
        if not sound_path.is_absolute():
            sound_path = Path(__file__).resolve().parents[2] / sound_path
        return sound_path

    def test_system_alarm(self):
        """Play five seconds through macOS, bypassing browser audio restrictions."""
        sound_path = self._sound_path()
        if not sound_path.exists():
            return False, "Alert audio file was not found"
        self._stop_system_alarm()
        try:
            self.alarm_process = subprocess.Popen(
                ["afplay", "-v", "2", str(sound_path)],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            stop_timer = threading.Timer(5.0, self._stop_system_alarm)
            stop_timer.daemon = True
            stop_timer.start()
            return True, "Playing alert through macOS"
        except (OSError, subprocess.SubprocessError) as error:
            return False, f"Unable to play alert: {error}"

    def _stop_system_alarm(self):
        if self.alarm_process and self.alarm_process.poll() is None:
            self.alarm_process.terminate()
        self.alarm_process = None

    def _record_event(self, metrics):
        if metrics["severity"] not in ("warning", "danger"):
            self.last_event_state = None
            return
        now = time.monotonic()
        cooldown = float(self.settings["alerts"]["cooldown_seconds"])
        if metrics["state"] != self.last_event_state or now - self.last_event_at >= cooldown:
            self.event_store.add(metrics["state"], metrics["severity"], metrics["message"], metrics["score"])
            self.last_event_at = now
            self.last_event_state = metrics["state"]

    def get_frame(self):
        with self.lock:
            return self.frame

    def get_status(self):
        with self.lock:
            return dict(self.status)

    def frames(self):
        while self.running:
            frame = self.get_frame()
            if frame:
                yield b"--frame\r\nContent-Type: image/jpeg\r\n\r\n" + frame + b"\r\n"
            time.sleep(0.04)
