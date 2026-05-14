# SignEcho — AI Sign Language Translator

A full-stack Django web app that translates sign language gestures to text/speech and vice versa, using MediaPipe for real-time hand landmark detection.

---

## ✅ What's Fixed

| Issue | Fix Applied |
|---|---|
| MySQL database required | Switched to SQLite — works out of the box |
| Sign gestures not appearing | Added MediaPipe JS SDK in browser for real-time hand landmark overlay + gesture detection |
| Landmark canvas overlay | New `<canvas id="landmarkCanvas">` renders coloured dots + skeleton on your hand live |
| Gesture detection dual path | Path 1: browser landmarks → server ML / heuristic; Path 2: JPEG fallback |
| Font not loading | Outfit + Inter from Google Fonts in base.html |
| Responsiveness | Proper mobile CSS, flexible header, sidebar hides on mobile |
| ALLOWED_HOSTS | Set to `['*']` for local dev |
| Static files | `STATICFILES_DIRS` properly configured |
| Email (OTP) | Switched to console backend for dev — no SMTP needed |

---

## 🚀 How to Run

### 1. Install Python 3.10+

Download from https://python.org

### 2. Create virtual environment

```bash
cd signecho
python -m venv venv

# Windows:
venv\Scripts\activate

# Mac/Linux:
source venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

> **Note on MediaPipe**: If `mediapipe` fails to install (e.g. older Python), the app still works — browser-based detection via CDN handles gestures.

> **Note on PyAudio**: If it fails, install it separately:
> - Windows: `pip install pipwin && pipwin install pyaudio`
> - Mac: `brew install portaudio && pip install pyaudio`
> - Linux: `sudo apt-get install portaudio19-dev && pip install pyaudio`

### 4. Apply database migrations

```bash
python manage.py migrate
```

### 5. Create an admin user (optional)

```bash
python manage.py createsuperuser
```

### 6. Run the server

```bash
python manage.py runserver
```

### 7. Open in browser

```
http://127.0.0.1:8000/
```

---

## 🖐 Using Gesture Recognition

1. Go to **Translator** page
2. Click **"Start Recognition"** in the sidebar
3. Allow camera access when prompted
4. **Hold your hand in front of the camera** — coloured dots will appear on your hand joints
5. Supported gestures:

| Gesture | Meaning |
|---|---|
| 👍 Thumb Up | Yes |
| 👎 Thumb Down | No |
| ✋ Open Palm | Stop |
| ✊ Closed Fist | Wait |
| ✌️ Two Fingers | Peace |
| ☝️ Index Finger | Look |
| 🤟 ILY Sign | Love |

6. Gesture appears at bottom of camera feed, auto-sends after 2.5s of holding it

---

## 📁 Project Structure

```
signecho/
├── manage.py
├── requirements.txt
├── README.md
├── db.sqlite3            ← auto-created on migrate
├── myapp/
│   ├── views.py          ← all views + gesture API
│   ├── models.py
│   ├── urls.py
│   ├── api/
│   │   ├── gesture_api.py     ← MediaPipe + RandomForest backend
│   │   ├── asl_dict.json
│   │   └── models/
│   │       └── gesture_recognizer.task
│   ├── templates/
│   │   ├── base.html          ← navbar, fonts, bootstrap
│   │   ├── translator.html    ← main AI translator UI
│   │   ├── home.html
│   │   └── ...
│   └── static/
│       └── myapp/
│           ├── css/bootstrap.min.css
│           └── js/bootstrap.bundle.min.js
└── signecho/
    ├── settings.py
    └── urls.py
```

---

## 🔧 Training a Custom Gesture Model (optional)

If you have sign language training data, run:

```bash
python train_ml_model.py
```

This creates `myapp/api/models/custom_gesture_model.pkl` which the gesture API will use automatically.

---

## 💬 Features

- **Real-time hand landmark overlay** — see exactly which joints are tracked
- **Dual recognition**: browser ML (fast) + server ML (accurate)
- **ASL sign display** — shows animated GIFs from lifeprint.com for translated words
- **Fingerspelling fallback** — shows individual letter images for unknown words
- **Text-to-speech** — reads out translations
- **Speech recognition** — speak into mic and it translates
- **Multi-language support** — 30+ languages
- **Session history** — logged-in users can review past conversations
- **Mobile responsive** — works on phones too
