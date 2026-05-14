import cv2
import numpy as np
import os
import pickle

# MediaPipe 0.10+ uses the Tasks API only — solutions.hands is gone.
try:
    import mediapipe as mp
    from mediapipe.tasks import python as mp_python
    from mediapipe.tasks.python import vision as mp_vision
    _MP_OK = True
except Exception:
    mp = None
    mp_python = None
    mp_vision = None
    _MP_OK = False

_DIR = os.path.dirname(__file__)
MODEL_PATH = os.path.join(_DIR, 'models', 'gesture_recognizer.task')
CUSTOM_MODEL_PATH = os.path.join(_DIR, 'models', 'custom_gesture_model.pkl')
_LANDMARK_FEATURE_DIM = 21 * 3  # 63


class GestureRecognizer:
    def __init__(self):
        self.custom_clf = None
        self.mp_task_recognizer = None
        self.prediction_buffer = []
        self.buffer_size = 5
        self._no_hand_streak = 0
        self._init()

    def _init(self):
        # 1. Custom RandomForest (pkl)
        try:
            if os.path.exists(CUSTOM_MODEL_PATH):
                with open(CUSTOM_MODEL_PATH, 'rb') as f:
                    self.custom_clf = pickle.load(f)
                expected = getattr(self.custom_clf, 'n_features_in_', _LANDMARK_FEATURE_DIM)
                if expected != _LANDMARK_FEATURE_DIM:
                    print(f"WARNING: custom model expects {expected} features, skipping.")
                    self.custom_clf = None
                else:
                    print(f"[OK] Custom model loaded — {len(self.custom_clf.classes_)} classes.")
        except Exception as e:
            print(f"[ERR] Custom model: {e}")

        # 2. MediaPipe Tasks GestureRecognizer (.task file)
        if _MP_OK and mp_vision and os.path.exists(MODEL_PATH):
            try:
                base_opts = mp_python.BaseOptions(model_asset_path=MODEL_PATH)
                opts = mp_vision.GestureRecognizerOptions(base_options=base_opts)
                self.mp_task_recognizer = mp_vision.GestureRecognizer.create_from_options(opts)
                print("[OK] MediaPipe Tasks GestureRecognizer loaded.")
            except Exception as e:
                print(f"[ERR] MediaPipe Tasks: {e}")

    def recognize_gesture(self, frame):
        """Takes a BGR OpenCV frame, returns a gesture label string or None."""
        raw = None

        # Try MediaPipe Tasks recognizer
        if self.mp_task_recognizer is not None and _MP_OK:
            try:
                rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
                result = self.mp_task_recognizer.recognize(mp_image)
                if result.gestures:
                    top = result.gestures[0][0]
                    if top.category_name not in ('None', ''):
                        _map = {
                            'Thumb_Up':    'Yes',
                            'Thumb_Down':  'No',
                            'Victory':     'Peace',
                            'Pointing_Up': 'Look',
                            'Open_Palm':   'Hello',   # static open palm = Hello
                            'Closed_Fist': 'Wait',
                            'ILoveYou':    'Love',
                        }
                        raw = _map.get(top.category_name, top.category_name)
            except Exception as e:
                print(f"MediaPipe Tasks error: {e}")

        # Temporal smoothing
        if raw:
            self._no_hand_streak = 0
            self.prediction_buffer.append(raw)
            if len(self.prediction_buffer) > self.buffer_size:
                self.prediction_buffer.pop(0)
            most_common = max(set(self.prediction_buffer), key=self.prediction_buffer.count)
            if self.prediction_buffer.count(most_common) >= 3:
                return most_common
        else:
            self._no_hand_streak += 1
            if self._no_hand_streak >= 2:
                self.prediction_buffer.clear()
                self._no_hand_streak = 0
        return None


_recognizer_instance = GestureRecognizer()


def get_gesture_from_frame(frame):
    """Public API — takes BGR OpenCV frame, returns label string or None."""
    return _recognizer_instance.recognize_gesture(frame)
