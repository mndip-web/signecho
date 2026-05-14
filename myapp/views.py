from django.shortcuts import render,redirect,get_object_or_404
from functools import wraps
from django.contrib import messages
from django.http import JsonResponse
from django.core.mail import send_mail
import random
import json
from django.utils import timezone
from datetime import timedelta
from django.conf import settings
from django.views.decorators.csrf import csrf_exempt
from decouple import config, Csv
from googletrans import Translator
from .models import UserRegister1, Todo_2, SignDataset, TranslationHistory, TranslationSession
from .api.speech_api import speech_to_text
from .api.gesture_api import get_gesture_from_frame
import cv2
import numpy as np
from gtts import gTTS
import io
import base64
import pandas as pd
import os
import concurrent.futures
import threading
import requests
from PIL import Image

# ASL Logic helpers (still used for synthetic fallback)
from .asl_logic import get_ai_synthetic_gif

# Pixel Dataset Loading for AI Fallback
df = None
def load_dataset():
    global df
    data_path = os.path.join(os.path.dirname(__file__), '..', 'media', 'signs', 'data.csv')
    if os.path.exists(data_path):
        try:
            df = pd.read_csv(data_path)
            print("AI Training Dataset Loaded for Synthetic Fallback.")
        except Exception as e:
            print(f"Error loading dataset: {e}")

threading.Thread(target=load_dataset).start()

def get_letter_frames(letter, dataframe):
    if dataframe is None: return []
    label = ord(letter.upper()) - ord('A')
    if label == 9: label = 8   # J → I (no motion in MNIST)
    if label == 25: label = 24 # Z → Y (no motion in MNIST)
    sample_df = dataframe[dataframe['label'] == label]
    if sample_df.empty: return []
    sample = sample_df.iloc[0]
    pixels = sample.drop('label').values.astype(np.uint8).reshape(28, 28)
    pixels_large = cv2.resize(pixels, (350, 350), interpolation=cv2.INTER_CUBIC)
    norm_pixels = cv2.normalize(pixels_large, None, 0, 255, cv2.NORM_MINMAX)
    h, w = norm_pixels.shape
    colored = np.zeros((h, w, 3), dtype=np.uint8)
    colored[:, :, 0] = (norm_pixels * 0.2).astype(np.uint8)
    colored[:, :, 1] = (norm_pixels * 0.7).astype(np.uint8)
    colored[:, :, 2] = norm_pixels
    base_img = Image.fromarray(colored)
    frames = []
    for i in range(10):
        zoom = 1.0 + (i * 0.005)
        new_w, new_h = int(350 * zoom), int(350 * zoom)
        img_zoomed = base_img.resize((new_w, new_h), Image.Resampling.LANCZOS)
        left = (new_w - 350) / 2
        top = (new_h - 350) / 2
        img_cropped = img_zoomed.crop((left, top, left + 350, top + 350))
        frames.append(img_cropped)
    return frames

def get_letter_image_b64(letter, dataframe):
    """Returns a single base64-encoded PNG for one letter from data.csv dataset."""
    if dataframe is None: return None
    label = ord(letter.upper()) - ord('A')
    if label < 0 or label > 25: return None
    if label == 9: label = 8   # J → I
    if label == 25: label = 24 # Z → Y
    sample_df = dataframe[dataframe['label'] == label]
    if sample_df.empty: return None
    sample = sample_df.iloc[0]
    pixels = sample.drop('label').values.astype(np.uint8).reshape(28, 28)
    pixels_large = cv2.resize(pixels, (280, 280), interpolation=cv2.INTER_CUBIC)
    norm_pixels = cv2.normalize(pixels_large, None, 0, 255, cv2.NORM_MINMAX)
    h, w = norm_pixels.shape
    colored = np.zeros((h, w, 3), dtype=np.uint8)
    colored[:, :, 0] = (norm_pixels * 0.2).astype(np.uint8)
    colored[:, :, 1] = (norm_pixels * 0.8).astype(np.uint8)
    colored[:, :, 2] = norm_pixels
    img = Image.fromarray(colored)
    buf = io.BytesIO()
    img.save(buf, format='PNG')
    buf.seek(0)
    return "data:image/png;base64," + base64.b64encode(buf.read()).decode()

from bs4 import BeautifulSoup
import requests as _requests

# Server-side Cache: word -> video URL
SIGN_VIDEO_CACHE = {}

def fetch_signasl_video(word):
    """Fetch an ASL MP4 video URL dynamically from SignASL.org"""
    if word in SIGN_VIDEO_CACHE:
        return SIGN_VIDEO_CACHE[word]
    
    url = f"https://www.signasl.org/sign/{word}"
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    }
    try:
        r = _requests.get(url, timeout=4.0, headers=headers)
        if r.status_code == 200:
            soup = BeautifulSoup(r.text, 'html.parser')
            # Find the first valid video source
            for video in soup.find_all('video'):
                src = video.find('source')
                if src and src.get('src') and src.get('src').endswith('.mp4'):
                    vid_url = src.get('src')
                    SIGN_VIDEO_CACHE[word] = vid_url
                    return vid_url
    except Exception as e:
        pass
    
    SIGN_VIDEO_CACHE[word] = None
    return None

# Cache for performance
LIVE_URL_CACHE = {}
LETTER_IMAGE_CACHE = {}  # Cache per-letter base64 images

@csrf_exempt
def get_sign_sequence_api(request):
    text = request.GET.get('text', '').strip()
    if not text:
        try:
            data = json.loads(request.body)
            text = data.get('text', '').strip()
        except: pass
    
    if not text: return JsonResponse({'segments': []})

    # Cross-Lingual Sign Intelligence
    try:
        translator_nlp = Translator()
        detection = translator_nlp.detect(text)
        if detection.lang != 'en' and detection.lang != 'und':
            text = translator_nlp.translate(text, dest='en').text
    except: pass

    # NLP Optimizer
    # Only strip true fillers that have no dedicated ASL sign.
    # Removed 'a', 'and', 'to', 'it' because they DO have ASL signs in the dictionary.
    STOPWORDS_ASL = {'am', 'is', 'are', 'was', 'were', 'been', 'being', 'the', 'an', 'of', 'its'}
    words = [w for w in text.split() if w.lower() not in STOPWORDS_ASL]
    
    def process_single_word(word):
        clean_word = "".join(filter(str.isalnum, word)).lower()
        if not clean_word: return None
        # Single characters are fingerspelled, skip expensive video lookup
        if len(clean_word) == 1:
            if df is not None:
                img = LETTER_IMAGE_CACHE.get(clean_word)
                if img is None:
                    img = get_letter_image_b64(clean_word, df)
                    LETTER_IMAGE_CACHE[clean_word] = img
                if img:
                    return {'type': 'letters', 'images': [img], 'word': word}
            return None

        def get_letter_images(w):
            imgs = []
            for char in w:
                if char.isalpha():
                    if char not in LETTER_IMAGE_CACHE:
                        LETTER_IMAGE_CACHE[char] = get_letter_image_b64(char, df)
                    img = LETTER_IMAGE_CACHE.get(char)
                    if img:
                        imgs.append(img)
            return imgs

        # 1. First attempt: Concept Sign from SignASL (like sign.mt)
        vid_url = fetch_signasl_video(clean_word)
        if vid_url:
            letter_imgs = get_letter_images(clean_word) if df is not None else []
            return {'type': 'video', 'url': vid_url, 'word': word, 'letters': letter_imgs}

        # 2. Fallback: Letter-by-letter using the custom data.csv dataset model
        if df is not None:
            letter_imgs = get_letter_images(clean_word)
            if letter_imgs:
                return {'type': 'letters', 'images': letter_imgs, 'word': word}

        return None

    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as executor:
        results = list(executor.map(process_single_word, words))
    
    segments = [r for r in results if r is not None]
    return JsonResponse({'segments': segments})

# --- Original Admin & Authentication Logic ---

ADMIN_CREDENTIALS_FILE = os.path.join(os.path.dirname(__file__), 'admin_creds.json')

def get_admin_creds():
    if os.path.exists(ADMIN_CREDENTIALS_FILE):
        with open(ADMIN_CREDENTIALS_FILE, 'r') as f:
            return json.load(f)
    return {
        'username': config('ADMIN_USERNAME', default='admin'),
        'password': config('ADMIN_PASSWORD', default='admin123'),
        'email': config('ADMIN_EMAIL', default='mndipkaur88@gmail.com')
    }

def set_admin_password(new_password):
    creds = get_admin_creds()
    creds['password'] = new_password
    with open(ADMIN_CREDENTIALS_FILE, 'w') as f:
        json.dump(creds, f)

ADMIN_RECOVERY_QUESTIONS = [
    "What is your mother's maiden name?",
    "What was the name of your first pet?",
    "What city were you born in?",
    "What is your favorite fruit?",
    "What is your name?"
]
ADMIN_RECOVERY_ANSWERS = config('ADMIN_RECOVERY_ANSWERS', default='mann,swiggy,kalanaur,pinapple,mandeep', cast=Csv())

def admin_login_required(view_func):
    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        if not request.session.get('is_admin'):
            messages.error(request, 'Admin access required')
            return redirect('login')
        return view_func(request, *args, **kwargs)
    return wrapper

@admin_login_required
def admin_dashboard(request):
    total_users = UserRegister1.objects.count()
    recent_users = UserRegister1.objects.order_by('-id')[:10]
    signs = SignDataset.objects.all().order_by('-id')
    return render(request, 'admin_dashboard.html', {
        'total_users': total_users,
        'recent_users': recent_users,
        'signs': signs,
    })

@admin_login_required
def delete_user_view(request, uid):
    if request.method == 'POST':
        user = get_object_or_404(UserRegister1, id=uid)
        user.delete()
        messages.success(request, f'User {user.username} deleted successfully.')
    return redirect('admin_dashboard')

@admin_login_required
def add_sign_view(request):
    if request.method == 'POST':
        sign_name = request.POST.get('sign_name')
        video_file = request.FILES.get('video_file')
        if sign_name and video_file:
            SignDataset.objects.create(sign_name=sign_name, video_file=video_file)
            messages.success(request, f'Sign "{sign_name}" added successfully.')
    return redirect('admin_dashboard')

@admin_login_required
def update_sign_view(request, sign_id):
    if request.method == 'POST':
        sign = get_object_or_404(SignDataset, id=sign_id)
        new_name = request.POST.get('sign_name')
        if new_name:
            sign.sign_name = new_name
            sign.save()
            messages.success(request, f'Sign updated to "{new_name}".')
    return redirect('admin_dashboard')

@admin_login_required
def delete_sign_view(request, sign_id):
    if request.method == 'POST':
        sign = get_object_or_404(SignDataset, id=sign_id)
        sign.delete()
        messages.success(request, 'Sign deleted successfully.')
    return redirect('admin_dashboard')

def my_login_required(view_func):
    @wraps(view_func)
    def wrapper(request,*args,**kwargs):
        if not request.session.get("user_id"):
            messages.error(request,"you must be logged in to view that page")
            return redirect('login')
        return view_func(request,*args,**kwargs)
    return wrapper

def home(request):
    return render(request,'home.html')

def about(request):
    return render(request,'about.html')

def translator(request):
    uid = request.session.get('user_id')
    user = UserRegister1.objects.filter(id=uid).first() if uid else None
    return render(request, 'translator.html', {'user': user})

@csrf_exempt
def speech_recognition_api(request):
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            lang_code = data.get('lang_code', 'en-US')
            text = speech_to_text(lang_code)
            if text and not text.startswith("Error:"):
                return JsonResponse({'text': text})
            else:
                return JsonResponse({'error': text or "No speech detected. Please speak clearly and try again."})
        except Exception as e:
            return JsonResponse({'error': str(e)}, status=500)
    return JsonResponse({'error': 'Invalid request method'}, status=405)

@csrf_exempt
def gesture_recognition_api(request):
    """
    Accepts two payload types:
      1) { "landmarks": [x,y,z * 21] } - 63 floats from MediaPipe browser SDK
      2) { "image": "data:image/jpeg;base64,..." } - JPEG frame fallback
    """
    if request.method == 'POST':
        try:
            request_data = json.loads(request.body)

            # -- Path 1: landmark vector from browser MediaPipe --
            landmarks = request_data.get('landmarks')
            motion_vector = request_data.get('motion_vector')  # [dx, dy] wave detection
            if landmarks and len(landmarks) == 63:
                from .api.gesture_api import _recognizer_instance
                recognizer = _recognizer_instance
                gesture_text = None
                if recognizer.custom_clf is not None:
                    try:
                        probs = recognizer.custom_clf.predict_proba([landmarks])[0]
                        idx = int(np.argmax(probs))
                        conf = float(probs[idx])
                        if conf > 0.50:
                            gesture_text = str(recognizer.custom_clf.classes_[idx])
                    except Exception as e:
                        print(f"Landmark prediction error: {e}")
                if gesture_text is None:
                    gesture_text = _heuristic_gesture(landmarks, motion_vector)
                if gesture_text:
                    return JsonResponse({'text': gesture_text})
                return JsonResponse({'status': 'no_gesture_detected'})

            # -- Path 2: raw JPEG frame (server-side OpenCV) --
            img_data = request_data.get('image')
            if img_data:
                if ';base64,' not in img_data:
                    return JsonResponse({'error': 'Invalid image format'}, status=400)
                _, imgstr = img_data.split(';base64,', 1)
                decoded_data = base64.b64decode(imgstr)
                nparr = np.frombuffer(decoded_data, np.uint8)
                frame = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
                if frame is None:
                    return JsonResponse({'error': 'Failed to decode image'}, status=400)
                gesture_text = get_gesture_from_frame(frame)
                if gesture_text:
                    return JsonResponse({'text': gesture_text})

            return JsonResponse({'status': 'no_hand_detected'})
        except Exception as e:
            print(f"Gesture API error: {e}")
            return JsonResponse({'error': str(e)}, status=500)
    return JsonResponse({'error': 'Invalid request method'}, status=405)


def _heuristic_gesture(lm, motion_vector=None):
    """
    Improved heuristic from 63 landmark floats [x,y,z x21].
    Now distinguishes Hi vs Hello, and uses optional motion_vector for wave detection.

    Landmark indices (MediaPipe Hand):
      0=WRIST, 1-4=THUMB, 5-8=INDEX, 9-12=MIDDLE, 13-16=RING, 17-20=PINKY
      Each landmark = (x, y, z) — y increases downward in image coords.
    """
    try:
        def pt(idx):
            """Return (x, y, z) for landmark idx."""
            return lm[idx*3], lm[idx*3+1], lm[idx*3+2]

        wrist = pt(0)

        def finger_extended(tip_idx, pip_idx, mcp_idx):
            """Finger is extended if tip is higher (smaller y) than both PIP and MCP."""
            tip_y = lm[tip_idx*3+1]
            pip_y = lm[pip_idx*3+1]
            mcp_y = lm[mcp_idx*3+1]
            return tip_y < pip_y and tip_y < mcp_y

        def finger_curled(tip_idx, mcp_idx):
            """Finger is curled if tip y > mcp y (tip lower than knuckle)."""
            return lm[tip_idx*3+1] > lm[mcp_idx*3+1]

        # Thumb: special — compare tip x vs IP x (horizontal spread)
        thumb_tip = pt(4)
        thumb_ip  = pt(3)
        thumb_mcp = pt(2)
        # Thumb "up" = tip clearly above IP joint
        thumb_up   = thumb_tip[1] < thumb_ip[1] - 0.02
        thumb_down = thumb_tip[1] > thumb_ip[1] + 0.02
        # Thumb extended sideways (abducted) — used for open palm detection
        thumb_abducted = abs(thumb_tip[0] - pt(5)[0]) > 0.08

        index_up  = finger_extended(8, 7, 5)
        middle_up = finger_extended(12, 11, 9)
        ring_up   = finger_extended(16, 15, 13)
        pinky_up  = finger_extended(20, 19, 17)

        index_curled  = finger_curled(8, 5)
        middle_curled = finger_curled(12, 9)
        ring_curled   = finger_curled(16, 13)
        pinky_curled  = finger_curled(20, 17)

        n_up = sum([index_up, middle_up, ring_up, pinky_up])
        n_curled = sum([index_curled, middle_curled, ring_curled, pinky_curled])
        all_fingers_up = n_up == 4
        all_fingers_curled = n_curled == 4

        # --- Wrist orientation helpers ---
        # Palm facing: compare z of MCP knuckles to wrist
        # If palm faces camera, MCP z values are roughly equal or near 0
        index_mcp = pt(5)
        pinky_mcp = pt(17)

        # Hand width (horizontal spread of knuckles)
        hand_width = abs(index_mcp[0] - pinky_mcp[0])
        # Hand height (vertical spread wrist to middle MCP)
        middle_mcp = pt(9)
        hand_height = abs(wrist[1] - middle_mcp[1])

        # Upright hand = fingers pointing up (MCP above wrist)
        fingers_pointing_up = middle_mcp[1] < wrist[1] - 0.05

        # ── HELLO: Open palm, ALL 5 fingers extended, palm facing camera ──
        # Distinguished from Hi by: no motion required, palm clearly facing forward
        # Key: thumb abducted + all 4 fingers up + wrist upright or slight angle
        if all_fingers_up and thumb_abducted and fingers_pointing_up:
            # Hello = static open palm raised, facing camera
            # Hi = same shape but WITH lateral wrist motion (wave)
            # If motion_vector provided, waving side-to-side = "Hi"
            if motion_vector is not None:
                dx, dy = motion_vector
                # Lateral (x) motion exceeds vertical (y) by factor of 2 = wave
                if abs(dx) > abs(dy) * 1.5 and abs(dx) > 0.015:
                    return 'Hi'
            # Static open palm facing = Hello
            return 'Hello'

        # ── STOP: Open palm, all fingers up, palm facing OUT (pushed forward) ──
        # Differentiated from Hello by z-depth spread & wrist not raised high
        if all_fingers_up and not thumb_abducted:
            return 'Stop'

        # ── YES / THUMBS UP ──
        if thumb_up and all_fingers_curled:
            return 'Yes'

        # ── NO / THUMBS DOWN ──
        if thumb_down and all_fingers_curled:
            return 'No'

        # ── WAIT / CLOSED FIST ──
        if all_fingers_curled and not thumb_up and not thumb_down:
            return 'Wait'

        # ── PEACE / VICTORY ──
        if index_up and middle_up and not ring_up and not pinky_up:
            # Check thumb not sticking out
            return 'Peace'

        # ── LOOK / POINTING ──
        if index_up and not middle_up and not ring_up and not pinky_up:
            return 'Look'

        # ── LOVE / ILY ──
        if thumb_abducted and index_up and not middle_up and not ring_up and pinky_up:
            return 'Love'

        # ── CALL ME (phone gesture) ──
        if thumb_abducted and not index_up and not middle_up and not ring_up and pinky_up:
            return 'Call'

        # ── OK ──
        if not index_up and middle_up and ring_up and pinky_up:
            # Index and thumb forming circle
            idx_tip = pt(8)
            thumb_tip2 = pt(4)
            dist = ((idx_tip[0]-thumb_tip2[0])**2 + (idx_tip[1]-thumb_tip2[1])**2)**0.5
            if dist < 0.08:
                return 'OK'

    except Exception:
        pass
    return None

@csrf_exempt
def get_sign_api(request):
    if request.method == 'GET':
        text = request.GET.get('text', '').lower().strip()
        if not text:
            return JsonResponse({'error': 'No text provided'}, status=400)
        sign = SignDataset.objects.filter(sign_name__iexact=text).first()
        if not sign:
            words = text.split()
            for word in words:
                sign = SignDataset.objects.filter(sign_name__iexact=word).first()
                if sign: break
        if sign:
            return JsonResponse({
                'found': True,
                'sign_name': sign.sign_name,
                'video_url': sign.video_file.url
            })
        return JsonResponse({'found': False})
    return JsonResponse({'error': 'Invalid request method'}, status=405)

@my_login_required
def change_password_view(request):
    if request.method=='POST':
        current_password=request.POST.get('current_password')
        new_password=request.POST.get('new_password')
        confirm_password=request.POST.get('confirm_password')
        user=UserRegister1.objects.get(id=request.session['user_id'])
        if not user.check_password(current_password):
            messages.error(request,'current password is incorrect')
            return redirect('profile')
        if new_password!=confirm_password:
            messages.error(request,'new passwords do not match')
            return redirect('profile')
        user.set_password(new_password)
        user.save()
        messages.success(request,'password changed successfully')
        return redirect('profile')
    return redirect('profile')

def register_view(request):
    if request.method=='POST':
         username=request.POST.get('username')
         email=request.POST.get('email')
         password=request.POST.get('password')
         if UserRegister1.objects.filter(username=username).exists():
             return render(request,'register.html',{'warning':'Username already taken'})
         if UserRegister1.objects.filter(email=email).exists():
             return render(request,'register.html',{'warning':'Email already registered'})
         user=UserRegister1(username=username,email=email)
         user.set_password(password)
         user.save()
         return redirect('login')
    return render(request,'register.html')

def login_view(request):
    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')
        admin_creds = get_admin_creds()
        if username == admin_creds['username'] and password == admin_creds['password']:
            request.session['is_admin'] = True
            return redirect('admin_dashboard')
        try:
            user = UserRegister1.objects.get(username=username)
        except UserRegister1.DoesNotExist:
            user = None
        if user and user.check_password(password):
            otp = str(random.randint(100000, 999999))
            user.otp_code = otp
            user.otp_expiry = timezone.now() + timedelta(minutes=5)
            user.save()
            send_mail('SignEcho Verification', f'Your code is: {otp}', settings.EMAIL_HOST_USER, [user.email], fail_silently=True)
            request.session['temp_user_id'] = user.id
            return redirect('verify')
        return render(request, 'login.html', {'error': 'Invalid Credentials'})
    return render(request, 'login.html')

def verify_2fa_view(request):
    temp_id=request.session.get('temp_user_id')
    if not temp_id: return redirect('login')
    if request.method=="POST":
        code=request.POST.get('code')
        user=get_object_or_404(UserRegister1,id=temp_id)
        if user.otp_code == code and user.otp_expiry and user.otp_expiry > timezone.now():
            request.session['user_id']=user.id
            user.otp_code = None
            user.save()
            return redirect('dashboard')
        return render(request,'verify.html',{'error':'Incorrect or expired code'})
    return render(request,'verify.html')

def logout_view(request):
    request.session.flush()
    return redirect('login')

@my_login_required
def dashboard_view(request):
    uid = request.session.get('user_id')
    user = UserRegister1.objects.get(id=uid)
    recent_translations = TranslationHistory.objects.filter(user=user).order_by('-created_at')[:5]
    total_words = TranslationHistory.objects.filter(user=user).count() * 7 # Estimated
    total_sessions = TranslationSession.objects.filter(user=user).count()
    return render(request, 'dashboard.html', {
        'user': user, 
        'recent_translations': recent_translations,
        'total_words': total_words,
        'total_sessions': total_sessions
    })

@my_login_required
def history_view(request):
    uid = request.session.get('user_id')
    user = UserRegister1.objects.get(id=uid)
    sessions = TranslationSession.objects.filter(user=user).prefetch_related('messages').order_by('-created_at')
    return render(request, 'history.html', {'user': user, 'sessions': sessions})

@my_login_required
def profile(request):
    uid = request.session.get('user_id')
    user = UserRegister1.objects.get(id=uid)
    if request.method == 'POST':
        lang = request.POST.get('preferred_language')
        if lang:
            user.preferred_language = lang
            user.save()
            messages.success(request, 'Profile updated successfully.')
        return redirect('profile')
    return render(request, 'profile.html', {'user': user})

@my_login_required
def add_todo_view(request):
    if request.method == "POST":
        title = request.POST.get('title')
        if title:
            uid = request.session.get('user_id')
            user = UserRegister1.objects.get(id=uid)
            Todo_2.objects.create(user=user, title=title, description='')
    return redirect('dashboard')

@my_login_required
def delete_todo_view(request, todo_id):
    uid = request.session.get('user_id')
    todo = get_object_or_404(Todo_2, id=todo_id, user_id=uid)
    todo.delete()
    return redirect('dashboard')

def forgot_password_view(request):
    if request.method == "POST":
        email = request.POST.get('email')
        admin_creds = get_admin_creds()
        if email == admin_creds['email']:
            return render(request, 'admin_recovery_questions.html', {'email': email, 'questions': enumerate(ADMIN_RECOVERY_QUESTIONS)})
        try:
            user = UserRegister1.objects.get(email=email)
            code = str(random.randint(100000, 999999))
            user.reset_code = code
            user.save()
            send_mail('Reset Code', f'Your code: {code}', settings.EMAIL_HOST_USER, [email], fail_silently=True)
            request.session['reset_email'] = email
            return redirect('reset_password')
        except:
            messages.error(request, 'Email not found')
    return render(request, 'forgot_password.html')

def admin_recovery_verify_view(request):
    if request.method == "POST":
        email = request.POST.get('email')
        answers = [request.POST.get(f'q{i}', '').lower().strip() for i in range(5)]
        if answers == ADMIN_RECOVERY_ANSWERS:
            code = str(random.randint(100000, 999999))
            request.session['admin_reset_code'] = code
            request.session['reset_email'] = email
            send_mail('Admin Reset', f'Your code: {code}', settings.EMAIL_HOST_USER, [email], fail_silently=True)
            return redirect('reset_password')
    return redirect('forgot_password')

def reset_password_view(request):
    email = request.session.get('reset_email')
    if not email: return redirect('forgot_password')
    if request.method == "POST":
        code = request.POST.get('code')
        pwd = request.POST.get('new_password')
        if code == request.session.get('admin_reset_code'):
            set_admin_password(pwd)
            return redirect('login')
        user = get_object_or_404(UserRegister1, email=email, reset_code=code)
        user.set_password(pwd)
        user.save()
        return redirect('login')
    return render(request, 'reset_password.html')

@csrf_exempt
def get_sessions_api(request):
    uid = request.session.get('user_id')
    if not uid:
        return JsonResponse({'sessions': []})  # Return empty list for guests
    sessions = TranslationSession.objects.filter(user_id=uid).order_by('-created_at')
    data = [{'id': s.id, 'title': s.session_title, 'group': 'History'} for s in sessions]
    return JsonResponse({'sessions': data})

@csrf_exempt
def get_session_messages_api(request, session_id):
    uid = request.session.get('user_id')
    if not uid:
        return JsonResponse({'error': 'Not authenticated'}, status=401)
    session = get_object_or_404(TranslationSession, id=session_id, user_id=uid)
    msgs = session.messages.all().order_by('created_at')
    data = [
        {
            'input_text': m.input_text, 
            'translated_text': m.translated_text,
            'msg_type': m.msg_type,
            'source_lang': m.source_lang,
            'target_lang': m.target_lang
        } for m in msgs
    ]
    return JsonResponse({'messages': data, 'session_title': session.session_title})

@csrf_exempt
def create_session_api(request):
    uid = request.session.get('user_id')
    if not uid:
        return JsonResponse({'error': 'Not authenticated'}, status=401)
    if request.method == 'POST':
        user = UserRegister1.objects.get(id=uid)
        session = TranslationSession.objects.create(user=user, session_title='New Translation')
        return JsonResponse({'id': session.id})
    return JsonResponse({'error': 'Invalid'}, status=405)

@csrf_exempt
def delete_session_api(request, session_id):
    uid = request.session.get('user_id')
    if not uid:
        return JsonResponse({'error': 'Not authenticated'}, status=401)
    session = get_object_or_404(TranslationSession, id=session_id, user_id=uid)
    session.delete()
    return JsonResponse({'status': 'deleted'})

@csrf_exempt
def rename_session_api(request, session_id):
    uid = request.session.get('user_id')
    if not uid:
        return JsonResponse({'error': 'Not authenticated'}, status=401)
    session = get_object_or_404(TranslationSession, id=session_id, user_id=uid)
    data = json.loads(request.body)
    session.session_title = data.get('title')
    session.save()
    return JsonResponse({'status': 'renamed'})

@csrf_exempt
def translate_api(request):
    try:
        data = json.loads(request.body)
        text = data.get('text')
        source_lang = data.get('source_lang', 'en-US')
        target_lang = data.get('target_lang', 'en-US')
        session_id = data.get('session_id')
        msg_type = data.get('type', 'sign') # 'sign' (deaf) or 'speech' (hearing)

        if not text:
            return JsonResponse({'error': 'No text provided'}, status=400)

        # 1. Perform Translation
        dest_short = target_lang.split('-')[0]
        translator_nlp = Translator()
        trans = translator_nlp.translate(text, dest=dest_short)
        
        # 2. Generate TTS Audio
        audio_base64 = None
        try:
            tts = gTTS(text=trans.text, lang=dest_short)
            buf = io.BytesIO()
            tts.write_to_fp(buf)
            buf.seek(0)
            audio_base64 = base64.b64encode(buf.read()).decode()
        except Exception as e:
            print(f"TTS Error: {e}")

        # 3. Save to History
        uid = request.session.get('user_id')
        if uid:
            user = UserRegister1.objects.filter(id=uid).first()
            if user:
                if not session_id or str(session_id).lower() == 'null':
                    # Create a fallback session if none provided
                    session = TranslationSession.objects.create(user=user, session_title=f"Chat {text[:15]}")
                    session_id = session.id
                else:
                    session = TranslationSession.objects.filter(id=session_id, user=user).first()
                    if not session:
                        session = TranslationSession.objects.create(user=user, session_title=f"Chat {text[:15]}")
                        session_id = session.id

                try:
                    TranslationHistory.objects.create(
                        user=user,
                        session=session,
                        input_text=text,
                        translated_text=trans.text,
                        msg_type=msg_type,
                        source_lang=source_lang,
                        target_lang=target_lang
                    )
                except Exception as history_err:
                    print(f"History Save Error: {history_err}")

        return JsonResponse({
            'original': text,
            'translated': trans.text,
            'audio_base64': audio_base64,
            'session_id': session_id
        })
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)

@csrf_exempt
def tts_api(request):
    data = json.loads(request.body)
    tts = gTTS(text=data.get('text'), lang=data.get('lang', 'en').split('-')[0])
    buf = io.BytesIO()
    tts.write_to_fp(buf)
    buf.seek(0)
    return JsonResponse({'audio_base64': base64.b64encode(buf.read()).decode()})
