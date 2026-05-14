"""
train_ml_model.py
─────────────────
Trains a RandomForest gesture classifier on hand-landmark features extracted
from admin-uploaded sign videos. The model is saved to:
    myapp/api/models/custom_gesture_model.pkl

Feature vector: 63 floats  (21 MediaPipe hand landmarks × x, y, z)
This MUST match the extraction in gesture_api.py  _extract_landmarks().

Usage:
    cd signecho/
    python train_ml_model.py
"""

import os
import sys
import django
import cv2
import numpy as np
import pickle
from collections import Counter

# ── 1. Django setup ───────────────────────────────────────────────────────────
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'signecho.settings')
django.setup()

from myapp.models import SignDataset  # noqa: E402 (must come after setup)

# ── 2. MediaPipe setup ────────────────────────────────────────────────────────
try:
    import mediapipe as mp
    # Use the solutions.hands API — same as gesture_api.py _extract_landmarks()
    _mp_hands = mp.solutions.hands
    hands = _mp_hands.Hands(
        static_image_mode=True,
        max_num_hands=1,
        min_detection_confidence=0.5,
    )
    print("[OK] MediaPipe Hands ready.")
except (ImportError, AttributeError) as exc:
    print(f"[ERR] MediaPipe not available: {exc}")
    print("Install it:  pip install mediapipe")
    sys.exit(1)

# ── 3. Feature extraction ─────────────────────────────────────────────────────
_LANDMARK_FEATURE_DIM = 21 * 3  # = 63


def extract_landmarks(image_bgr):
    """
    Return a list of 63 floats from the first hand in image_bgr, or None.
    Identical to GestureRecognizer._extract_landmarks() in gesture_api.py.
    """
    rgb = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2RGB)
    results = hands.process(rgb)
    if results.multi_hand_landmarks:
        lm_list = []
        for lm in results.multi_hand_landmarks[0].landmark:
            lm_list.extend([lm.x, lm.y, lm.z])
        return lm_list
    return None


# ── 4. Training pipeline ──────────────────────────────────────────────────────
def train_model():
    from sklearn.ensemble import RandomForestClassifier
    from sklearn.model_selection import train_test_split
    from sklearn.metrics import accuracy_score, classification_report

    print("Fetching signs from database …")
    signs = list(SignDataset.objects.all())

    if not signs:
        print(
            "[ERR] No signs in SignDataset. Upload sign videos via the admin "
            "dashboard first, then re-run this script."
        )
        return

    X, y = [], []
    label_counts: Counter = Counter()

    print(f"Processing {len(signs)} sign(s) …")
    for sign in signs:
        video_path = sign.video_file.path
        if not os.path.exists(video_path):
            print(f"  [SKIP] File not found: {video_path}")
            continue

        cap = cv2.VideoCapture(video_path)
        frame_idx = 0
        extracted = 0

        while cap.isOpened():
            ret, frame = cap.read()
            if not ret:
                break
            # Sample every 5th frame for speed + diversity
            if frame_idx % 5 == 0:
                lm = extract_landmarks(frame)
                if lm is not None:
                    assert len(lm) == _LANDMARK_FEATURE_DIM, \
                        f"Expected {_LANDMARK_FEATURE_DIM} features, got {len(lm)}"
                    X.append(lm)
                    # FIX: label is the sign_name string, NOT an integer index.
                    # gesture_api.py reads classes_ directly, so keep as string.
                    y.append(sign.sign_name.strip().lower())
                    extracted += 1
            frame_idx += 1

        cap.release()
        label_counts[sign.sign_name] += extracted
        print(f"  ✓ '{sign.sign_name}' — {extracted} landmark samples extracted")

    if len(X) < 10:
        print(
            f"[ERR] Only {len(X)} data points collected. "
            "Add more videos or longer videos and re-run."
        )
        return

    # ── Class balance report ──────────────────────────────────────────────────
    print("\nClass distribution:")
    for label, count in sorted(label_counts.items()):
        print(f"  {label:20s}: {count:4d} samples")

    X_arr = np.array(X, dtype=np.float32)
    y_arr = np.array(y)

    # Need at least 2 samples per class for stratified split
    unique, counts = np.unique(y_arr, return_counts=True)
    min_count = counts.min()
    test_size = 0.2 if min_count >= 5 else 0.0  # skip split if very small dataset

    if test_size > 0:
        X_train, X_test, y_train, y_test = train_test_split(
            X_arr, y_arr, test_size=test_size, random_state=42, stratify=y_arr
        )
    else:
        X_train, X_test, y_train, y_test = X_arr, X_arr, y_arr, y_arr
        print("Dataset too small for hold-out split — evaluating on training set.")

    # ── Train ─────────────────────────────────────────────────────────────────
    print(f"\nTraining RandomForest on {len(X_train)} samples …")
    clf = RandomForestClassifier(
        n_estimators=200,
        max_depth=None,
        min_samples_leaf=2,
        n_jobs=-1,
        random_state=42,
    )
    clf.fit(X_train, y_train)

    # ── Evaluate ──────────────────────────────────────────────────────────────
    y_pred = clf.predict(X_test)
    acc = accuracy_score(y_test, y_pred)
    print(f"\nTest accuracy: {acc * 100:.2f}%")
    print("\nClassification report:")
    print(classification_report(y_test, y_pred))

    # ── Save ──────────────────────────────────────────────────────────────────
    model_dir = os.path.join('myapp', 'api', 'models')
    os.makedirs(model_dir, exist_ok=True)
    model_path = os.path.join(model_dir, 'custom_gesture_model.pkl')

    with open(model_path, 'wb') as f:
        pickle.dump(clf, f)

    print(f"\n[SAVED] Model saved to: {model_path}")
    print(f"        Classes ({len(clf.classes_)}): {list(clf.classes_)}")
    print("        n_features_in_:", clf.n_features_in_)
    print("\nThe gesture recognition system will use this model on next server start.")


if __name__ == "__main__":
    train_model()
