from django.urls import path, include
from .views import *
from rest_framework_simplejwt.views import TokenRefreshView

from .serializers import RememberTokenRefreshSerializer

app_name = "accounts"

urlpatterns = [
    path('', index, name='index'),
    path('register/', RegisterView.as_view(), name='register'),
    path('login/', LoginView.as_view(), name='login'),
    path('login-otp/', RequestLoginOtpView.as_view(), name='login-otp'),
    path('verify-login-otp/', VerifyLoginOtpView.as_view(), name='verify-login-otp'),

    # The plain token/ login route was removed: it had no rate limit and issued tokens
    # without the email-verified, active and suspended checks that LoginView applies.
    path(
        'token/refresh/',
        TokenRefreshView.as_view(serializer_class=RememberTokenRefreshSerializer),
        name='token_refresh',
    ),
    
    path('forgot-password/', ForgotPasswordView.as_view(), name='forgot-password'),
    path('verify-password-reset-otp/', VerifyPasswordResetOtpView.as_view(), name='verify-password-reset-otp'),
    path('reset-password/', ResetPasswordView.as_view(), name='reset-password'),
    
    path('change-password/', ChangePasswordView.as_view(), name='change-password'),
    path('logout/', LogoutView.as_view(), name='logout'),
    
    path('verify-otp/', OtpVerifyView.as_view(), name='verify-otp'),  # new path for verifying OTP
    path('resend-otp/', ResendOtpView.as_view(), name='resend-otp'),
    path('verify-email/', VerifyEmailView.as_view(), name='verify-email'),

    path('google/pathfinder/', GoogleLoginView.as_view(), {'role': 'pathfinder'}, name='google-pathfinder'),
    path('google/enabler/', GoogleLoginView.as_view(), {'role': 'enabler'}, name="google-enabler"),
    path('set-password/', SetPasswordView.as_view(), name='set-password'),
    path('delete-account/', DeleteUserView.as_view(), name='delete-account'),
    path('export-data/', ExportDataView.as_view(), name='export-data'),
]
    