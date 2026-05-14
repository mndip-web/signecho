from django.db import models
from django.contrib.auth.hashers import make_password, check_password


class UserRegister1(models.Model):
    username = models.CharField(max_length=150, unique=True)
    email = models.EmailField(unique=True)
    password = models.CharField(max_length=120)
    reset_code = models.CharField(max_length=6, null=True, blank=True)
    otp_code = models.CharField(max_length=6, null=True, blank=True)
    otp_expiry = models.DateTimeField(null=True, blank=True)
    preferred_language = models.CharField(max_length=50, default='en-US')

    def set_password(self, raw_password):
        self.password = make_password(raw_password)

    def check_password(self, raw_password):
        return check_password(raw_password, self.password)

    def __str__(self):
        return self.username


class TranslationSession(models.Model):
    user = models.ForeignKey(UserRegister1, on_delete=models.CASCADE)
    session_title = models.CharField(max_length=255, default="New Session")
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.user.username} - {self.session_title}"


class TranslationHistory(models.Model):
    user = models.ForeignKey(UserRegister1, on_delete=models.CASCADE)
    session = models.ForeignKey(
        TranslationSession, on_delete=models.CASCADE,
        null=True, blank=True, related_name='messages'
    )
    input_text = models.TextField()
    translated_text = models.TextField()
    msg_type = models.CharField(max_length=10, default='sign')  # 'sign' or 'speech'
    source_lang = models.CharField(max_length=50, default='en')
    target_lang = models.CharField(max_length=50, default='en')
    matched_sign = models.ForeignKey(
        'SignDataset', on_delete=models.SET_NULL,
        null=True, blank=True, related_name='history_usages'
    )
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.user.username}: {self.input_text[:20]}"


class SignDataset(models.Model):
    sign_name = models.CharField(max_length=100)
    video_file = models.FileField(upload_to='signs/')
    uploaded_by = models.ForeignKey(
        UserRegister1, on_delete=models.SET_NULL,
        null=True, blank=True, related_name='uploaded_signs'
    )
    created_at = models.DateTimeField(auto_now_add=True, null=True)

    def __str__(self):
        return self.sign_name


class UserProfile(models.Model):
    user = models.OneToOneField(UserRegister1, on_delete=models.CASCADE)
    language = models.CharField(max_length=50)

    def __str__(self):
        return self.user.username


class Todo_2(models.Model):
    user = models.ForeignKey(UserRegister1, on_delete=models.CASCADE)
    title = models.CharField(max_length=200)
    # FIX Bug 5: description must allow blank/null so add_todo_view
    # (which only sends title) doesn't crash with an IntegrityError.
    description = models.TextField(blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.title


class AdminSecurityConfig(models.Model):
    """Placeholder — referenced by migration 0006."""
    key = models.CharField(max_length=100, unique=True)
    value = models.TextField(blank=True, default='')

    def __str__(self):
        return self.key
