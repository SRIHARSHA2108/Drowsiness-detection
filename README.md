# DriverGuard AI

DriverGuard AI is a real-time computer-vision application that monitors a driver for signs of fatigue, distraction, and eye obstruction. It uses a Python/Flask backend for camera processing and a responsive HTML/Tailwind dashboard for live monitoring on phones, tablets, and desktop browsers.

> This is an educational safety-assistance project. It is not a certified automotive safety device and must not replace rest, attentive driving, or approved in-vehicle systems.

## Main features

- Face and 478-point landmark tracking with MediaPipe Face Mesh
- Eye-closure detection using Eye Aspect Ratio (EAR)
- Yawn detection using Mouth Aspect Ratio (MAR)
- Time-based drowsiness warnings that distinguish a blink from prolonged closure
- Approximate head-yaw detection for driver distraction
- MediaPipe hand tracking and index-fingertip proximity alerts near either eye
- Sudden face/eye obstruction detection
- Custom MP3 alarm in the browser and native macOS playback fallback
- Live OpenCV camera stream through Flask
- REST-style JSON endpoints for status, controls, events, and health checks
- SQLite event history with severity, score, message, and UTC timestamp
- Responsive Tailwind interface for mobile, tablet, laptop, and wide displays
- Configurable camera, detection thresholds, delays, and alert behavior

## How it works

```text
Webcam frame
    |
    +-- MediaPipe Face Mesh --> eye landmarks --> EAR --> eye-closure timer
    |                       \-> mouth landmarks -> MAR --> yawn timer
    |                       \-> face geometry ---------> head yaw
    |
    +-- MediaPipe Hands -----> index fingertip distance from the eyes
    |
    +-- Temporal state engine --> score/state --> event log + MP3 alarm
                                      |
                                      +----------> Flask API and dashboard
```

The backend reads the camera once in a background thread. Each frame is analyzed and encoded as JPEG for the dashboard's MJPEG stream. The status endpoint supplies lightweight metrics every 500 ms, so the live video and dashboard do not compete for camera access.

### Detection measurements

**Eye Aspect Ratio (EAR)** compares vertical eye opening with horizontal eye width. EAR falling below the configured threshold starts an eye-closure timer. A short closure is treated as a blink; a sustained closure becomes `WARNING` and then `DROWSY`.

**Mouth Aspect Ratio (MAR)** compares mouth height with mouth width. Remaining above its threshold for the configured duration is classified as a yawn.

**Head yaw** estimates how far the nose is displaced between the left and right facial edges. Large angles indicate that the driver may not be looking forward. This is an approximation, not full 3D pose estimation.

**Eye obstruction** compares MediaPipe index-fingertip landmark 8 with the center of each eye. The distance is normalized by face width, allowing it to work at different camera distances. Sudden loss of an already tracked face is also treated as possible obstruction.

## Driver states

| State | Meaning | Alarm |
|---|---|---|
| `STOPPED` | Monitoring is not running | No |
| `STARTING` | Camera initialization is in progress | No |
| `AWAKE` | Driver appears alert | No |
| `WARNING` | Eyes have remained closed longer than the warning delay | Visual warning |
| `DROWSY` | Eye closure passed the danger delay | Custom alert sound |
| `YAWNING` | Sustained mouth opening was detected | Visual warning |
| `DISTRACTED` | Estimated head yaw exceeded the configured angle | Visual warning |
| `INDEX_FINGER_ALERT` | Index fingertip is close to an eye | Custom alert sound |
| `EYE_OBSTRUCTION` | A previously tracked face/eye region suddenly disappeared | Custom alert sound |
| `NO_FACE` | No driver has been visible for the configured interval | Visual warning |
| `CAMERA_ERROR` | The camera stopped returning frames | Error state |

## Project structure

```text
.
├── app.py                         # Flask entry point
├── config.yaml                    # Runtime thresholds and camera settings
├── requirements.txt               # Pinned Python dependencies
├── drowsy_app/
│   ├── __init__.py                # Application factory
│   ├── routes.py                  # Dashboard, API, and stream routes
│   ├── settings.py                # Defaults and YAML configuration loader
│   ├── services/
│   │   ├── camera.py              # Camera thread, MJPEG, events, native alarm
│   │   ├── detector.py            # Face, eye, mouth, hand, and state analysis
│   │   └── events.py              # SQLite event storage
│   ├── static/
│   │   ├── app.js                 # Dashboard polling, controls, and browser audio
│   │   └── audio/alert.mp3        # Custom alert sound
│   └── templates/index.html       # Responsive Tailwind dashboard
├── instance/events.db             # Created automatically; ignored by Git
└── tests/test_app.py              # Flask endpoint tests
```

## Requirements

- Python 3.9 through 3.12
- A webcam
- macOS, Linux, or Windows for browser monitoring
- macOS for the current native `afplay` fallback
- Internet access when loading the dashboard because Tailwind is delivered by CDN

All vision processing happens locally. Camera frames are not uploaded by this application.

## Installation

From the project directory:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

On Windows PowerShell, activate the environment with:

```powershell
.venv\Scripts\Activate.ps1
```

## Running the application

```bash
source .venv/bin/activate
python app.py
```

Open <http://127.0.0.1:5050>, click **Start monitoring**, and grant camera permission to Terminal or your IDE when macOS requests it.

Port 5050 is used because macOS AirPlay Receiver often occupies port 5000. Select a different port when required:

```bash
PORT=8080 python app.py
```

## Viewing on another device

The server listens on `0.0.0.0`, so another phone, tablet, or computer on the same trusted Wi-Fi network can open the dashboard:

```text
http://YOUR-MAC-IP:5050
```

The terminal prints the Mac's local address when Flask starts. The camera still belongs to the Mac running Flask; opening the dashboard on a phone does not switch detection to the phone camera. Do not expose the development server directly to the public internet.

## Using the dashboard

1. Click **Start monitoring** to open the configured camera and unlock browser audio.
2. Keep the face well lit, centered, and approximately arm's length from the camera.
3. Watch the state, fatigue score, EAR, MAR, closure time, yawns, head yaw, and processing FPS.
4. Click **Test buzzer** to play the custom alert through both the browser and macOS.
5. Use **Sound alert** to mute or enable browser playback.
6. Click **Stop** before closing the application.

The layout uses large touch targets, safe-area spacing, responsive metric columns, a flexible camera frame, and wrapping event rows for small screens.

## Configuration

Edit `config.yaml` and restart the server after changing a value:

```yaml
camera:
  index: 0
  width: 960
  height: 540
  target_fps: 24

detection:
  eye_aspect_ratio_threshold: 0.21
  mouth_aspect_ratio_threshold: 0.60
  eye_warning_seconds: 1.2
  eye_drowsy_seconds: 2.4
  yawn_min_seconds: 1.0
  no_face_warning_seconds: 3.0
  distraction_angle_degrees: 28.0
  hand_eye_proximity_ratio: 0.22
  obstruction_warning_seconds: 0.35
  smoothing_frames: 5

alerts:
  cooldown_seconds: 4.0
  system_sound: true
  repeat_seconds: 1.2
  macos_sound: drowsy_app/static/audio/alert.mp3
```

Important tuning notes:

- Raise `eye_aspect_ratio_threshold` if closed eyes are not detected; lower it if normal eyes cause false alerts.
- Raise `mouth_aspect_ratio_threshold` if talking is classified as yawning.
- Raise `eye_drowsy_seconds` to require a longer closure before sounding the alarm.
- Raise `hand_eye_proximity_ratio` to trigger when the fingertip is farther from an eye; lower it to require closer proximity.
- Increase `smoothing_frames` for steadier measurements at the cost of slightly slower response.
- Change `camera.index` to `1` or another number when using an external webcam.

## HTTP API

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/` | Dashboard HTML |
| `GET` | `/video-feed` | Multipart MJPEG stream |
| `GET` | `/api/health` | Application health response |
| `GET` | `/api/status` | Current detection state and metrics |
| `GET` | `/api/events?limit=12` | Most recent 1–100 safety events |
| `POST` | `/api/monitoring/start` | Start camera monitoring |
| `POST` | `/api/monitoring/stop` | Stop camera monitoring |
| `POST` | `/api/alert/test` | Play five seconds of the native macOS alert |

Example:

```bash
curl http://127.0.0.1:5050/api/status
curl -X POST http://127.0.0.1:5050/api/monitoring/start
```

Example status response:

```json
{
  "running": true,
  "camera_ready": true,
  "face_detected": true,
  "state": "AWAKE",
  "severity": "safe",
  "message": "Driver appears alert",
  "score": 0.0,
  "ear": 0.286,
  "mar": 0.18,
  "eye_closed_seconds": 0.0,
  "yawning": false,
  "yawn_count": 0,
  "head_yaw": 2.4,
  "fps": 22.8
}
```

## Testing

```bash
source .venv/bin/activate
python -m pytest -q
```

The automated tests verify dashboard rendering, health reporting, and the initial monitoring state. Camera and alarm behavior should also be tested manually because they depend on hardware and OS permissions.

## Troubleshooting

### `ModuleNotFoundError: No module named 'cv2'`

The system Python was used instead of the project environment:

```bash
source .venv/bin/activate
python app.py
```

### Port already in use

Use the default port 5050 or choose another one:

```bash
PORT=8080 python app.py
```

### Camera does not open

- Allow camera access under **System Settings → Privacy & Security → Camera**.
- Close applications already using the webcam.
- Try another `camera.index` in `config.yaml`.
- Restart Flask after changing permissions or configuration.

### Alert sound is silent

- Click **Test buzzer**; this tests browser playback and native macOS playback.
- Confirm **Sound alert** is checked.
- Increase macOS output volume and select the correct device under **System Settings → Sound → Output**.
- Ensure the browser tab/site is not muted.
- Hard-refresh with `Command + Shift + R` after frontend changes.
- Confirm that `drowsy_app/static/audio/alert.mp3` exists.

### Tailwind styles are missing

The current dashboard uses the Tailwind CDN. Connect to the internet and refresh the page. A production build should compile Tailwind locally instead.

### Detection is inaccurate

Use even front lighting, avoid strong backlight, place the camera close to eye level, and tune the thresholds in `config.yaml`. Glasses, reflections, extreme head rotation, partial faces, and poor lighting can reduce landmark accuracy.

## Privacy, safety, and limitations

- Processing and event storage are local to the machine running Flask.
- The SQLite log contains event metadata but no saved camera images.
- The application does not identify people or perform face recognition.
- Landmark thresholds vary between individuals and should be calibrated before demonstrations.
- Head yaw is an approximate 2D measurement.
- Sudden face loss may be classified as obstruction even when the driver simply leaves the frame.
- A Flask development server is not suitable for an exposed production deployment.
- No software can guarantee prevention of fatigue-related incidents. Stop driving and rest whenever tired.

## Possible next improvements

- Guided per-driver EAR/MAR calibration
- PERCLOS calculation over a rolling time window
- Proper 3D head-pose estimation with `solvePnP`
- Low-light preprocessing
- Local Tailwind production build with no CDN dependency
- Authentication and HTTPS for remote dashboards
- Platform-independent native alarm support
- Recorded-video evaluation and accuracy reports
- Optional ONNX temporal classifier trained on a drowsiness dataset
