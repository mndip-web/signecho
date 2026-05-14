"""
URL configuration for signecho project.
"""

from django.urls import path
from . import views

urlpatterns = [

path('', views.home, name='home'),
path('about/', views.about, name='about'),
path('translator/', views.translator, name='translator'),
path('api/translate/', views.translate_api, name='translate_api'),
path('api/speech-to-text/', views.speech_recognition_api, name='speech_recognition_api'),
path('api/gesture-recognition/', views.gesture_recognition_api, name='gesture_recognition_api'),
path('api/tts/', views.tts_api, name='tts_api'),
path('api/get-sign/', views.get_sign_api, name='get_sign_api'),
path('api/get-sign-sequence/', views.get_sign_sequence_api, name='get_sign_sequence_api'),
path('dashboard/', views.dashboard_view, name='dashboard'),
path('profile/', views.profile, name='profile'),
path('admin_dashboard/', views.admin_dashboard, name='admin_dashboard'),
path('admin_dashboard/delete_user/<int:uid>/', views.delete_user_view, name='delete_user'),
path('admin_dashboard/add_sign/', views.add_sign_view, name='add_sign'),
path('admin_dashboard/update_sign/<int:sign_id>/', views.update_sign_view, name='update_sign'),
path('admin_dashboard/delete_sign/<int:sign_id>/', views.delete_sign_view, name='delete_sign'),
path('login/',views.login_view,name='login'),
path('register/',views.register_view, name='register'),
path('verify/',views.verify_2fa_view,name='verify'),
path('logout/',views.logout_view,name='logout'),
path('forgot_password/', views.forgot_password_view, name='forgot_password'),
path('admin_recovery_verify/', views.admin_recovery_verify_view, name='admin_recovery_verify'),
path('reset_password/', views.reset_password_view, name='reset_password'),
path('change_password/', views.change_password_view, name='change_password'),
path('history/', views.history_view, name='history'),

path('api/get-sessions/', views.get_sessions_api, name='get_sessions_api'),
path('api/get-session-messages/<int:session_id>/', views.get_session_messages_api, name='get_session_messages_api'),
path('api/create-session/', views.create_session_api, name='create_session_api'),
path('api/delete-session/<int:session_id>/', views.delete_session_api, name='delete_session_api'),
path('api/rename-session/<int:session_id>/', views.rename_session_api, name='rename_session_api'),

]