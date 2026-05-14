"""
asl_logic.py — ASL dictionary and AI synthetic fingerspell fallback.

Changes vs. original:
  • CORE_ASL_DICTIONARY cleaned: removed duplicate 'color' key.
  • get_ai_synthetic_gif: guards against empty/None df to avoid silent failure.
  • get_lifeprint_url: always returns a URL (frontend onerror handles 404s).
  • Removed get_giphy_url (was already disabled; cleaned up for clarity).
"""

import io
import base64
import requests

# ── LifePrint base URL ──────────────────────────────────────────────────────
LP = "https://www.lifeprint.com/asl101/gifs"

# ── Core dictionary ─────────────────────────────────────────────────────────
# FIX: removed duplicate 'color' key (was defined twice).
CORE_ASL_DICTIONARY = {
    # Numbers
    "0": LP+"/0/0.gif",   "1": LP+"/1/1.gif",   "2": LP+"/2/2.gif",
    "3": LP+"/3/3.gif",   "4": LP+"/4/4.gif",   "5": LP+"/5/5.gif",
    "6": LP+"/6/6.gif",   "7": LP+"/7/7.gif",   "8": LP+"/8/8.gif",
    "9": LP+"/9/9.gif",   "10": LP+"/1/10.gif",
    # A
    "all": LP+"/a/all.gif",      "and": LP+"/a/and.gif",
    "apple": LP+"/a/apple.gif",  "ask": LP+"/a/ask.gif",
    "again": LP+"/a/again.gif",  "age": LP+"/a/age.gif",
    "afternoon": LP+"/a/afternoon.gif", "already": LP+"/a/already.gif",
    "always": LP+"/a/always.gif","anger": LP+"/a/anger.gif",
    "angry": LP+"/a/angry.gif",  "animal": LP+"/a/animal.gif",
    "answer": LP+"/a/answer.gif","any": LP+"/a/any.gif",
    "anyway": LP+"/a/anyway.gif","arrive": LP+"/a/arrive.gif",
    # B
    "baby": LP+"/b/baby.gif",   "ball": LP+"/b/ball.gif",
    "bath": LP+"/b/bath.gif",   "beautiful": LP+"/b/beautiful.gif",
    "bed": LP+"/b/bed.gif",     "big": LP+"/b/big.gif",
    "bird": LP+"/b/bird.gif",   "black": LP+"/b/black.gif",
    "blue": LP+"/b/blue.gif",   "book": LP+"/b/book.gif",
    "boy": LP+"/b/boy.gif",     "bread": LP+"/b/bread.gif",
    "brother": LP+"/b/brother.gif", "brown": LP+"/b/brown.gif",
    "bye": LP+"/g/goodbye.gif", "bathroom": LP+"/b/bathroom.gif",
    "between": LP+"/b/between.gif", "birthday": LP+"/b/birthday.gif",
    "bored": LP+"/b/bored.gif", "breakfast": LP+"/b/breakfast.gif",
    "busy": LP+"/b/busy.gif",   "buy": LP+"/b/buy.gif",
    # C
    "car": LP+"/c/car.gif",     "cat": LP+"/c/cat.gif",
    "chair": LP+"/c/chair.gif", "child": LP+"/c/child.gif",
    "city": LP+"/c/city.gif",   "clean": LP+"/c/clean.gif",
    "cold": LP+"/c/cold.gif",   "color": LP+"/c/color.gif",   # single entry
    "come": LP+"/c/come.gif",   "computer": LP+"/c/computer.gif",
    "cookie": LP+"/c/cookie.gif","can": LP+"/c/can.gif",
    "candy": LP+"/c/candy.gif", "change": LP+"/c/change.gif",
    "cheap": LP+"/c/cheap.gif", "children": LP+"/c/children.gif",
    "chocolate": LP+"/c/chocolate.gif", "church": LP+"/c/church.gif",
    "class": LP+"/c/class.gif", "coffee": LP+"/c/coffee.gif",
    "college": LP+"/c/college.gif", "cook": LP+"/c/cook.gif",
    "cost": LP+"/c/cost.gif",   "cry": LP+"/c/cry.gif",
    "cute": LP+"/c/cute.gif",
    # D
    "dance": LP+"/d/dance.gif", "day": LP+"/d/day.gif",
    "deaf": LP+"/d/deaf.gif",   "doctor": LP+"/d/doctor.gif",
    "dog": LP+"/d/dog.gif",     "dad": LP+"/d/dad.gif",
    "daughter": LP+"/d/daughter.gif", "different": LP+"/d/different.gif",
    "dinner": LP+"/d/dinner.gif","dirty": LP+"/d/dirty.gif",
    "dizzy": LP+"/d/dizzy.gif", "door": LP+"/d/door.gif",
    "down": LP+"/d/down.gif",   "drink": LP+"/d/drink.gif",
    "drive": LP+"/d/drive.gif", "drop": LP+"/d/drop.gif",
    "dry": LP+"/d/dry.gif",
    # E
    "eat": LP+"/e/eat.gif",     "egg": LP+"/e/egg.gif",
    "early": LP+"/e/early.gif", "easy": LP+"/e/easy.gif",
    "emergency": LP+"/e/emergency.gif", "emotion": LP+"/e/emotion.gif",
    "enough": LP+"/e/enough.gif","evening": LP+"/e/evening.gif",
    "every": LP+"/e/every.gif", "excuse": LP+"/e/excuse.gif",
    "expensive": LP+"/e/expensive.gif", "experience": LP+"/e/experience.gif",
    # F
    "family": LP+"/f/family.gif","father": LP+"/f/father.gif",
    "fine": LP+"/f/fine.gif",   "fish": LP+"/f/fish.gif",
    "flower": LP+"/f/flower.gif","food": LP+"/f/food.gif",
    "friend": LP+"/f/friend.gif","fruit": LP+"/f/fruit.gif",
    "fast": LP+"/f/fast.gif",   "feel": LP+"/f/feel.gif",
    "finish": LP+"/f/finish.gif","fire": LP+"/f/fire.gif",
    "first": LP+"/f/first.gif", "fly": LP+"/f/fly.gif",
    "forget": LP+"/f/forget.gif","friday": LP+"/f/friday.gif",
    "fun": LP+"/f/fun.gif",     "future": LP+"/f/future.gif",
    # G
    "girl": LP+"/g/girl.gif",   "go": LP+"/g/go.gif",
    "goodbye": LP+"/g/goodbye.gif","green": LP+"/g/green.gif",
    "game": LP+"/g/game.gif",   "give": LP+"/g/give.gif",
    "good": LP+"/g/good.gif",   "grandfather": LP+"/g/grandfather.gif",
    "grandmother": LP+"/g/grandmother.gif","grass": LP+"/g/grass.gif",
    "gray": LP+"/g/gray.gif",   "grow": LP+"/g/grow.gif",
    # H
    "have": LP+"/h/have.gif",   "he": LP+"/h/he.gif",
    "hello": LP+"/h/hello.gif", "home": LP+"/h/home.gif",
    "hot": LP+"/h/hot.gif",     "house": LP+"/h/house.gif",
    "hungry": LP+"/h/hungry.gif","happy": LP+"/h/happy.gif",
    "hard": LP+"/h/hard.gif",   "hate": LP+"/h/hate.gif",
    "headache": LP+"/h/headache.gif", "hear": LP+"/h/hear.gif",
    "heart": LP+"/h/heart.gif", "heavy": LP+"/h/heavy.gif",
    "help": LP+"/h/help.gif",   "here": LP+"/h/here.gif",
    "hi": LP+"/h/hello.gif",    "hospital": LP+"/h/hospital.gif",
    "how": LP+"/h/how.gif",     "hurt": LP+"/h/hurt.gif",
    "husband": LP+"/h/husband.gif",
    # I
    "i": LP+"/i/i.gif",         "it": LP+"/i/it.gif",
    "idea": LP+"/i/idea.gif",   "important": LP+"/i/important.gif",
    "improve": LP+"/i/improve.gif","interest": LP+"/i/interest.gif",
    # J
    "job": LP+"/j/job.gif",     "join": LP+"/j/join.gif",
    "jump": LP+"/j/jump.gif",
    # K
    "know": LP+"/k/know.gif",   "keep": LP+"/k/keep.gif",
    "key": LP+"/k/key.gif",     "kind": LP+"/k/kind.gif",
    "kitchen": LP+"/k/kitchen.gif",
    # L
    "learn": LP+"/l/learn.gif", "like": LP+"/l/like.gif",
    "little": LP+"/l/little.gif","love": LP+"/l/love.gif",
    "last": LP+"/l/last.gif",   "late": LP+"/l/late.gif",
    "laugh": LP+"/l/laugh.gif", "left": LP+"/l/left.gif",
    "listen": LP+"/l/listen.gif","live": LP+"/l/live.gif",
    "look": LP+"/l/look.gif",   "lost": LP+"/l/lost.gif",
    "lunch": LP+"/l/lunch.gif",
    # M
    "man": LP+"/m/man.gif",     "me": LP+"/m/me.gif",
    "milk": LP+"/m/milk.gif",   "more": LP+"/m/more.gif",
    "mother": LP+"/m/mother.gif","my": LP+"/m/my.gif",
    "mad": LP+"/m/mad.gif",     "make": LP+"/m/make.gif",
    "many": LP+"/m/many.gif",   "maybe": LP+"/m/maybe.gif",
    "meet": LP+"/m/meet.gif",   "monday": LP+"/m/monday.gif",
    "money": LP+"/m/money.gif", "month": LP+"/m/month.gif",
    "morning": LP+"/m/morning.gif","mom": LP+"/m/mother.gif",
    # N
    "name": LP+"/n/name.gif",   "night": LP+"/n/night.gif",
    "now": LP+"/n/now.gif",     "need": LP+"/n/need.gif",
    "never": LP+"/n/never.gif", "new": LP+"/n/new.gif",
    "next": LP+"/n/next.gif",   "nice": LP+"/n/nice.gif",
    "no": LP+"/n/no.gif",       "none": LP+"/n/none.gif",
    "not": LP+"/n/not.gif",     "nurse": LP+"/n/nurse.gif",
    # O
    "orange": LP+"/o/orange.gif","old": LP+"/o/old.gif",
    "open": LP+"/o/open.gif",   "or": LP+"/o/or.gif",
    "our": LP+"/o/our.gif",     "outside": LP+"/o/outside.gif",
    "over": LP+"/o/over.gif",   "own": LP+"/o/own.gif",
    # P
    "paper": LP+"/p/paper.gif", "play": LP+"/p/play.gif",
    "pain": LP+"/p/pain.gif",   "past": LP+"/p/past.gif",
    "pay": LP+"/p/pay.gif",     "people": LP+"/p/people.gif",
    "phone": LP+"/p/phone.gif", "picture": LP+"/p/picture.gif",
    "pink": LP+"/p/pink.gif",   "please": LP+"/p/please.gif",
    "police": LP+"/p/police.gif","practice": LP+"/p/practice.gif",
    "pray": LP+"/p/pray.gif",   "purple": LP+"/p/purple.gif",
    # Q
    "question": LP+"/q/question.gif","quiet": LP+"/q/quiet.gif",
    # R
    "read": LP+"/r/read.gif",   "red": LP+"/r/red.gif",
    "run": LP+"/r/run.gif",     "rain": LP+"/r/rain.gif",
    "ready": LP+"/r/ready.gif", "remember": LP+"/r/remember.gif",
    "rest": LP+"/r/rest.gif",   "right": LP+"/r/right.gif",
    "room": LP+"/r/room.gif",
    # S
    "school": LP+"/s/school.gif","see": LP+"/s/see.gif",
    "she": LP+"/s/she.gif",     "shoe": LP+"/s/shoe.gif",
    "sleep": LP+"/s/sleep.gif", "slow": LP+"/s/slow.gif",
    "sorry": LP+"/s/sorry.gif", "stand": LP+"/s/stand.gif",
    "stop": LP+"/s/stop.gif",   "sun": LP+"/s/sun.gif",
    "sad": LP+"/s/sad.gif",     "safe": LP+"/s/safe.gif",
    "same": LP+"/s/same.gif",   "saturday": LP+"/s/saturday.gif",
    "sick": LP+"/s/sick.gif",   "sign": LP+"/s/sign.gif",
    "sister": LP+"/s/sister.gif","sit": LP+"/s/sit.gif",
    "small": LP+"/s/small.gif", "smile": LP+"/s/smile.gif",
    "snow": LP+"/s/snow.gif",   "son": LP+"/s/son.gif",
    "speak": LP+"/s/speak.gif", "store": LP+"/s/store.gif",
    "street": LP+"/s/street.gif","student": LP+"/s/student.gif",
    "sunday": LP+"/s/sunday.gif","surgery": LP+"/s/surgery.gif",
    "swim": LP+"/s/swim.gif",
    # T
    "table": LP+"/t/table.gif", "teacher": LP+"/t/teacher.gif",
    "that": LP+"/t/that.gif",   "they": LP+"/t/they.gif",
    "thing": LP+"/t/thing.gif", "think": LP+"/t/think.gif",
    "time": LP+"/t/time.gif",   "toilet": LP+"/t/toilet.gif",
    "tomorrow": LP+"/t/tomorrow.gif","tree": LP+"/t/tree.gif",
    "talk": LP+"/t/talk.gif",   "tall": LP+"/t/tall.gif",
    "taste": LP+"/t/taste.gif", "teach": LP+"/t/teach.gif",
    "telephone": LP+"/t/telephone.gif","tell": LP+"/t/tell.gif",
    "thanks": LP+"/t/thank-you.gif", "thank": LP+"/t/thank-you.gif",
    "thankyou": LP+"/t/thank-you.gif","thursday": LP+"/t/thursday.gif",
    "tired": LP+"/t/tired.gif", "today": LP+"/t/today.gif",
    "together": LP+"/t/together.gif","try": LP+"/t/try.gif",
    "tuesday": LP+"/t/tuesday.gif",
    # U
    "understand": LP+"/u/understand.gif","up": LP+"/u/up.gif",
    "us": LP+"/u/us.gif",
    # V
    "vacation": LP+"/v/vacation.gif","visit": LP+"/v/visit.gif",
    # W
    "walk": LP+"/w/walk.gif",   "want": LP+"/w/want.gif",
    "wash": LP+"/w/wash.gif",   "water": LP+"/w/water.gif",
    "we": LP+"/w/we.gif",       "what": LP+"/w/what.gif",
    "when": LP+"/w/when.gif",   "where": LP+"/w/where.gif",
    "white": LP+"/w/white.gif", "who": LP+"/w/who.gif",
    "why": LP+"/w/why.gif",     "woman": LP+"/w/woman.gif",
    "work": LP+"/w/work.gif",   "write": LP+"/w/write.gif",
    "wait": LP+"/w/wait.gif",   "watch": LP+"/w/watch.gif",
    "wednesday": LP+"/w/wednesday.gif","week": LP+"/w/week.gif",
    "wife": LP+"/w/wife.gif",   "win": LP+"/w/win.gif",
    "with": LP+"/w/with.gif",   "word": LP+"/w/word.gif",
    "worry": LP+"/w/worry.gif", "wrong": LP+"/w/wrong.gif",
    # Y
    "yellow": LP+"/y/yellow.gif","yesterday": LP+"/y/yesterday.gif",
    "you": LP+"/y/you.gif",     "your": LP+"/y/your.gif",
    "year": LP+"/y/year.gif",   "yes": LP+"/y/yes.gif",
    "young": LP+"/y/young.gif",
    # Z
    "zero": LP+"/0/0.gif",
}


def verify_url(url):
    """Only used for unknown words NOT in the core dictionary."""
    if not url:
        return False
    try:
        r = requests.head(url, timeout=2.0,
                          headers={'User-Agent': 'Mozilla/5.0'},
                          allow_redirects=True)
        return r.status_code == 200
    except Exception:
        try:
            r = requests.get(url, timeout=2.0, stream=True,
                             headers={'User-Agent': 'Mozilla/5.0'})
            return r.status_code == 200
        except Exception:
            return False


def get_lifeprint_url(word):
    """
    Return most-likely LifePrint URL without network verification.
    Frontend handles 404 via onerror attribute.
    """
    first_char = word[0].lower() if word else 'a'
    return f"https://www.lifeprint.com/asl101/gifs/{first_char}/{word.lower()}.gif"


def get_ai_synthetic_gif(word, get_letter_frames_func, df):
    """
    AI Fallback: fingerspell the word letter-by-letter using the data.csv
    pixel dataset.  Returns a data-URI string or None.

    FIX: added explicit guard for df is None to avoid silent failure.
    """
    if df is None:
        return None
    if not word:
        return None

    all_frames = []
    for char in word:
        if char.isalpha():
            frames = get_letter_frames_func(char, df)
            if frames:
                all_frames.extend(frames)

    if not all_frames:
        return None

    output = io.BytesIO()
    all_frames[0].save(
        output, format='GIF',
        append_images=all_frames[1:],
        save_all=True, duration=100, loop=0
    )
    return "data:image/gif;base64," + base64.b64encode(output.getvalue()).decode()
