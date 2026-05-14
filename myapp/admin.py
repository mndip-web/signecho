from django.contrib import admin
from myapp.models import UserRegister1, TranslationSession, TranslationHistory, SignDataset, Todo_2

@admin.register(UserRegister1)
class UserRegisterAdmin(admin.ModelAdmin):
    list_display = ('username', 'email', 'preferred_language')
    search_fields = ('username', 'email')

@admin.register(TranslationSession)
class TranslationSessionAdmin(admin.ModelAdmin):
    list_display = ('user', 'session_title', 'created_at')
    list_filter = ('created_at',)
    search_fields = ('session_title', 'user__username')

@admin.register(TranslationHistory)
class TranslationHistoryAdmin(admin.ModelAdmin):
    list_display = ('user', 'input_text', 'translated_text', 'msg_type', 'created_at')
    list_filter = ('msg_type', 'created_at')
    search_fields = ('input_text', 'translated_text', 'user__username')

@admin.register(SignDataset)
class SignDatasetAdmin(admin.ModelAdmin):
    list_display = ('sign_name', 'uploaded_by', 'created_at')
    search_fields = ('sign_name',)

@admin.register(Todo_2)
class TodoAdmin(admin.ModelAdmin):
    list_display = ('user', 'title', 'created_at')
    search_fields = ('title', 'user__username')
