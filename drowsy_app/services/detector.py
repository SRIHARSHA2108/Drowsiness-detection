import math
import time
from collections import deque

import cv2
import mediapipe as mp
import numpy as np


LEFT_EYE = (33, 160, 158, 133, 153, 144)
RIGHT_EYE = (362, 385, 387, 263, 373, 380)
MOUTH = (78, 13, 308, 14)


def _distance(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


def eye_aspect_ratio(points):
    horizontal = 2.0 * _distance(points[0], points[3])
    if horizontal == 0:
        return 0.0
    return (_distance(points[1], points[5]) + _distance(points[2], points[4])) / horizontal


def mouth_aspect_ratio(points):
    horizontal = _distance(points[0], points[2])
    return _distance(points[1], points[3]) / horizontal if horizontal else 0.0


class DrowsinessDetector:
    def __init__(self, settings):
        self.config = settings["detection"]
        self.face_mesh = mp.solutions.face_mesh.FaceMesh(
            max_num_faces=1,
            refine_landmarks=True,
            min_detection_confidence=0.55,
            min_tracking_confidence=0.55,
        )
        self.hand_tracker = mp.solutions.hands.Hands(
            static_image_mode=False,
            max_num_hands=2,
            min_detection_confidence=0.5,
            min_tracking_confidence=0.5,
        )
        self.ear_history = deque(maxlen=int(self.config["smoothing_frames"]))
        self.closed_since = None
        self.yawn_since = None
        self.no_face_since = None
        self.yawn_latched = False
        self.yawn_count = 0
        self.face_was_visible = False

    def process(self, frame):
        now = time.monotonic()
        height, width = frame.shape[:2]
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        result = self.face_mesh.process(rgb)
        hand_result = self.hand_tracker.process(rgb)
        metrics = {
            "face_detected": False, "ear": 0.0, "mar": 0.0,
            "eye_closed_seconds": 0.0, "yawning": False, "yawn_count": self.yawn_count,
            "head_yaw": 0.0, "state": "NO_FACE", "score": 0.0,
            "message": "Position your face in the camera", "severity": "info",
            "eye_obstruction": False,
        }
        if not result.multi_face_landmarks:
            self.no_face_since = self.no_face_since or now
            missing_seconds = now - self.no_face_since
            if self.face_was_visible and missing_seconds >= self.config["obstruction_warning_seconds"]:
                metrics.update(
                    state="EYE_OBSTRUCTION", severity="danger", score=100.0,
                    eye_obstruction=True, message="The driver's eyes or face are suddenly obstructed",
                )
            elif missing_seconds >= self.config["no_face_warning_seconds"]:
                metrics.update(state="NO_FACE", severity="warning", message="Driver face is not visible")
            self.closed_since = None
            self.yawn_since = None
            return frame, metrics

        self.no_face_since = None
        self.face_was_visible = True
        metrics["face_detected"] = True
        landmarks = result.multi_face_landmarks[0].landmark

        def points(indices):
            return [(landmarks[i].x * width, landmarks[i].y * height) for i in indices]

        left = points(LEFT_EYE)
        right = points(RIGHT_EYE)
        mouth = points(MOUTH)
        ear = (eye_aspect_ratio(left) + eye_aspect_ratio(right)) / 2.0
        mar = mouth_aspect_ratio(mouth)
        self.ear_history.append(ear)
        smooth_ear = float(np.mean(self.ear_history))

        if smooth_ear < self.config["eye_aspect_ratio_threshold"]:
            self.closed_since = self.closed_since or now
        else:
            self.closed_since = None
        closed_seconds = now - self.closed_since if self.closed_since else 0.0

        if mar > self.config["mouth_aspect_ratio_threshold"]:
            self.yawn_since = self.yawn_since or now
            if now - self.yawn_since >= self.config["yawn_min_seconds"] and not self.yawn_latched:
                self.yawn_count += 1
                self.yawn_latched = True
        else:
            self.yawn_since = None
            self.yawn_latched = False

        # Approximate yaw from nose position relative to the two face edges.
        left_edge, right_edge, nose = landmarks[234], landmarks[454], landmarks[1]
        face_width = max(right_edge.x - left_edge.x, 0.001)
        normalized_nose = ((nose.x - left_edge.x) / face_width) - 0.5
        head_yaw = normalized_nose * 90.0

        # Compare every detected hand landmark with both eye centers. Distances
        # are normalized by face width so detection works at different ranges.
        eye_centers = (
            np.mean(np.asarray(left), axis=0),
            np.mean(np.asarray(right), axis=0),
        )
        face_width_pixels = max((right_edge.x - left_edge.x) * width, 1.0)
        index_finger_near_eyes = False
        if hand_result.multi_hand_landmarks:
            limit = float(self.config["hand_eye_proximity_ratio"])
            for hand in hand_result.multi_hand_landmarks:
                for landmark in hand.landmark:
                    hand_point = np.asarray((landmark.x * width, landmark.y * height))
                    cv2.circle(frame, tuple(hand_point.astype(int)), 2, (0, 165, 255), -1)
                index_tip = hand.landmark[8]
                index_point = np.asarray((index_tip.x * width, index_tip.y * height))
                this_index_is_near = any(
                    np.linalg.norm(index_point - center) / face_width_pixels < limit
                    for center in eye_centers
                )
                index_finger_near_eyes = index_finger_near_eyes or this_index_is_near
                color = (0, 0, 255) if this_index_is_near else (0, 255, 255)
                cv2.circle(frame, tuple(index_point.astype(int)), 10, color, 3)

        eye_score = min(70.0, closed_seconds / self.config["eye_drowsy_seconds"] * 70.0)
        yawn_score = 20.0 if self.yawn_since else 0.0
        pose_score = 15.0 if abs(head_yaw) > self.config["distraction_angle_degrees"] else 0.0
        score = min(100.0, eye_score + yawn_score + pose_score)
        state, severity, message = "AWAKE", "safe", "Driver appears alert"
        if index_finger_near_eyes:
            state, severity, message = "INDEX_FINGER_ALERT", "danger", "Index finger is too close to the eyes"
            score = 100.0
        elif closed_seconds >= self.config["eye_drowsy_seconds"]:
            state, severity, message = "DROWSY", "danger", "Drowsiness detected — wake up!"
        elif closed_seconds >= self.config["eye_warning_seconds"]:
            state, severity, message = "WARNING", "warning", "Eyes closed for too long"
        elif self.yawn_since and now - self.yawn_since >= self.config["yawn_min_seconds"]:
            state, severity, message = "YAWNING", "warning", "Yawning detected"
        elif abs(head_yaw) > self.config["distraction_angle_degrees"]:
            state, severity, message = "DISTRACTED", "warning", "Please look at the road"

        metrics.update(
            ear=round(smooth_ear, 3), mar=round(mar, 3),
            eye_closed_seconds=round(closed_seconds, 2), yawning=bool(self.yawn_since),
            yawn_count=self.yawn_count, head_yaw=round(head_yaw, 1),
            state=state, severity=severity, message=message, score=round(score, 1),
            eye_obstruction=index_finger_near_eyes,
        )
        for point in left + right:
            cv2.circle(frame, (int(point[0]), int(point[1])), 2, (34, 211, 238), -1)
        for point in mouth:
            cv2.circle(frame, (int(point[0]), int(point[1])), 2, (244, 114, 182), -1)
        return frame, metrics
