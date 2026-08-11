from copy import deepcopy
from pathlib import Path

import yaml


DEFAULTS = {
    "camera": {"index": 0, "width": 960, "height": 540, "target_fps": 24},
    "detection": {
        "eye_aspect_ratio_threshold": 0.21,
        "mouth_aspect_ratio_threshold": 0.60,
        "eye_warning_seconds": 1.2,
        "eye_drowsy_seconds": 2.4,
        "yawn_min_seconds": 1.0,
        "no_face_warning_seconds": 3.0,
        "distraction_angle_degrees": 28.0,
        "hand_eye_proximity_ratio": 0.22,
        "obstruction_warning_seconds": 0.35,
        "smoothing_frames": 5,
    },
    "alerts": {
        "cooldown_seconds": 4.0,
        "system_sound": True,
        "repeat_seconds": 1.2,
        "macos_sound": "drowsy_app/static/audio/alert.mp3",
    },
}


def load_settings(path: Path):
    settings = deepcopy(DEFAULTS)
    if path.exists():
        with path.open("r", encoding="utf-8") as file:
            supplied = yaml.safe_load(file) or {}
        for section, values in supplied.items():
            if isinstance(values, dict) and section in settings:
                settings[section].update(values)
            else:
                settings[section] = values
    return settings
