from rest_framework import serializers, status
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer

from .age import parse_adult_date_of_birth
from .models import CustomUser, EmailVerification

from django.contrib.auth import authenticate
from django.core.exceptions import ValidationError as DjangoValidationError
from django.contrib.auth.password_validation import validate_password
from django.db import transaction

from google.oauth2 import id_token
from google.auth.transport import requests as google_requests
from django.conf import settings

import logging

# Create your serializers here.
class CustomUserRegistrationSerializer(serializers.ModelSerializer):
    password2 = serializers.CharField(write_only=True)
    date_of_birth = serializers.DateField(write_only=True)

    class Meta:
        model = CustomUser
        fields = ['id', 'username', 'email', 'password', 'role', 'password2', 'date_of_birth']

        extra_kwargs = {
            'password': {'write_only': True}
        }

    def validate_date_of_birth(self, value):
        born, error = parse_adult_date_of_birth(value)
        if error:
            raise serializers.ValidationError(error)
        return born

    def validate(self, attrs):  # double password validation, determine to keep or not
        if attrs['password'] != attrs['password2']:
            raise serializers.ValidationError({"password": "Password fields didn't match."})
        return attrs

    def create(self, validated_data):
        validated_data.pop('password2')
        validated_data['email'] = validated_data['email'].lower()
        user = CustomUser.objects.create_user(**validated_data)
        return user

    # Update serializers can be added here for profile updates, password changes, etc.
    def validate_password(self, value):
        """This would validate the password like checking its strength and length.
        DRF takes the password field automatically and runs this method on it."""
        try:
            validate_password(value)
        except DjangoValidationError as e:
            logging.error(f"Password validation error: {e.messages}")
            raise serializers.ValidationError(e.messages)
        return value


class CustomUserLoginSerializer(serializers.Serializer):
    username_or_email = serializers.CharField()
    password = serializers.CharField(
        style={'input_type': 'password'}, write_only=True)
    remember = serializers.BooleanField(required=False, default=False)

    def validate(self, data):
        username_or_email = data.get('username_or_email')
        password = data.get('password')

        if not username_or_email or not password:
            raise serializers.ValidationError("Email/Username and password are required.")

        # try with email first
        user = authenticate(email_or_username=username_or_email, password=password)

        if not user:
            try:
                existing_user = CustomUser.objects.get(
                    email=username_or_email
                )
                if existing_user.auth_provider == 'google':
                    raise serializers.ValidationError(
                        "This account was created with Google. "
                        "Please use Google login or set a password first via /api/auth/set-password/."
                    )
            except CustomUser.DoesNotExist:
                pass
            raise serializers.ValidationError("Invalid login credentials.")
        if not user.is_active:
            raise serializers.ValidationError("User account is disabled.")
        
        if not user.is_email_verified:
            raise serializers.ValidationError(
                "Email not verified. Please check your inbox for the OTP."
            )

        # Store user in context for use in the view
        data['user'] = user
        return data


class LogoutSerializer(serializers.Serializer):
    pass  # No fields needed for logout


class ForgotPasswordSerializer(serializers.Serializer):
    email = serializers.EmailField()

    def validate_email(self, value):
        return value.lower().strip()
        

class ResetPasswordSerializer(serializers.Serializer):
    token = serializers.CharField(max_length=64)  # single-use reset token from verify-password-reset-otp
    uid = serializers.IntegerField(required=False)  # legacy field — accepted but no longer used to authorize the reset
    new_password = serializers.CharField(write_only=True)
    confirm_password = serializers.CharField(write_only=True)

    def validate_new_password(self, value):
        try:
            validate_password(value)
        except DjangoValidationError as e:
            raise serializers.ValidationError(e.messages)
        return value
    
    def validate(self, data):
        if data['new_password'] != data['confirm_password']:
            raise serializers.ValidationError(
                {"confirm_password": "Passwords do not match."}
            )
        return data


class ChangePasswordSerializer(serializers.Serializer):
    old_password = serializers.CharField(
        style={'input_type': 'password'}, write_only=True)
    new_password = serializers.CharField(
        style={'input_type': 'password'}, write_only=True)
    confirm_password = serializers.CharField(
        style={'input_type': 'password'}, write_only=True)

    def validate_old_password(self, value):
        user = self.context['request'].user
        if not user.check_password(value):
            logging.error(f"Password change failed for user {user.id}: Old password is incorrect.")
            raise serializers.ValidationError(
                {"old_password": "Old password is not correct"}, code=status.HTTP_400_BAD_REQUEST)
        return value

    def validate(self, data):
        if data['new_password'] != data['confirm_password']:
            logging.error(
                f"Password change failed for user {self.context['request'].user.id}: New passwords do not match.")
            raise serializers.ValidationError(
                {"confirm_password": "Passwords do not match"}, code=status.HTTP_400_BAD_REQUEST)
        return data


class OTPRequestSerializer(serializers.Serializer):
    email = serializers.EmailField()

    def validate_email(self, email):
        try:
            # Check if any user has already been registered with this email
            if CustomUser.objects.filter(email=email).exists():
                return email
                # user = CustomUser.objects.get(email=value)
        except CustomUser.DoesNotExist:
            raise serializers.ValidationError(
                {"error": "No user is associated with this email"}, code=status.HTTP_400_BAD_REQUEST)
        return email


class VerifyOTPSerializer(serializers.Serializer):
    email = serializers.EmailField()
    otp = serializers.CharField(max_length=6)

    class Meta:
        fields = ['otp']

    def validate(self, attrs):
        email = attrs.get('email').lower().strip()
        otp = attrs.get('otp')

        # Get the OTP instance
        try:
            verification = EmailVerification.objects.filter(
                email=email,
                token=otp,
                verification_type='password_reset',
                is_verified=False
            ).order_by('-created_at').first()

            if not verification:
                raise serializers.ValidationError({
                    'otp': 'Invalid OTP code'
                })

            if verification.is_expired():
                raise serializers.ValidationError({
                    'otp': 'OTP has expired. Please request a new one.'
                })

            user = CustomUser.objects.get(email=email)

            attrs['verification'] = verification
            attrs['user'] = user

        except CustomUser.DoesNotExist:
            raise serializers.ValidationError({
                'email': 'User not found'
            })

class VerifyEmailSerializer(serializers.Serializer):

    class Meta:
        ref_name = "CustomVerifyEmailSerializer"
        
    # email = serializers.EmailField()    
    token = serializers.CharField(max_length=64)

    # This endpoint is for email *links* only (waitlist confirmation). It has
    # no email field, so it must never accept a 6-digit OTP or a password-reset
    # record: anyone could otherwise guess codes across every pending record.
    LINK_VERIFICATION_TYPES = ('waitlist', 'user_signup')

    def validate_token(self, value):
        if not EmailVerification.is_link_token(value):
            raise serializers.ValidationError("Invalid verification token.")

        try:
            self.verification_obj = EmailVerification.objects.get(
                token=value,
                verification_type__in=self.LINK_VERIFICATION_TYPES,
            )
            
            if self.verification_obj.is_verified:
                raise serializers.ValidationError("This verification link has already been used.")
            
            if self.verification_obj.is_expired():
                raise serializers.ValidationError("This verification link has expired.")
            
            return value
        except EmailVerification.DoesNotExist:
            raise serializers.ValidationError("Invalid verification token.")

    def verify(self):
        """Process the verification"""
        verification = self.verification_obj  

        try:
            with transaction.atomic():  
                # Mark verification as complete
                verification.mark_verified()
                
                # Update model based on verification type
                if verification.verification_type == 'waitlist':
                    if hasattr(verification, 'waitlist_email'):
                        verification.waitlist_email.is_verified = True
                        verification.waitlist_email.save()
                
                elif verification.verification_type == 'user_signup':
                    if verification.user:
                        verification.user.is_email_verified = True
                        verification.user.save()
                
                return verification
        except Exception as e:
            logging.error(f"Error during verification process: {str(e)}")
            raise e


class CustomTokenObtainPairSerializer(TokenObtainPairSerializer):
    
    @classmethod
    def get_token(cls, user):
        token = super().get_token(user)
    
        token["role"] = user.role
        token["email"] = user.email

        return token
    

class VerifyRegistrationOTPSerializer(serializers.Serializer):
    email = serializers.EmailField()
    otp = serializers.CharField(max_length=6)
    remember = serializers.BooleanField(required=False, default=False)

    def validate(self, attrs):
        email = attrs.get('email').lower().strip()
        otp = attrs.get('otp')

        verification = EmailVerification.objects.filter(
            email=email,
            token=otp,
            verification_type='user_signup',
            is_verified=False
        ).order_by('-created_at').first()

        if not verification:
            raise serializers.ValidationError({
                'otp': 'Invalid or incorrect OTP code.'
            })

        if verification.is_expired():
            raise serializers.ValidationError({
                'otp': 'OTP has expired. Please request a new one.'
            })

        try:
            user = CustomUser.objects.get(email=email)
            
            attrs['verification'] = verification
            attrs['user'] = user
            
        except CustomUser.DoesNotExist:
            raise serializers.ValidationError({
                'email': 'User not found.'
            })
            
        return attrs 
    
class RequestLoginOTPSerializer(serializers.Serializer):
    username_or_email = serializers.CharField()

    def validate_username_or_email(self, value):
        value = (value or '').strip()
        if not value:
            raise serializers.ValidationError("Email or username is required.")
        return value


class VerifyLoginOTPSerializer(serializers.Serializer):
    email = serializers.EmailField()
    otp = serializers.CharField(max_length=6)
    remember = serializers.BooleanField(required=False, default=False)

    def validate(self, attrs):
        email = attrs.get('email').lower().strip()
        otp = (attrs.get('otp') or '').strip()
        attrs['email'] = email

        verification = EmailVerification.objects.filter(
            email=email,
            token=otp,
            verification_type='login',
            is_verified=False
        ).order_by('-created_at').first()

        # Same message for a missing account, a wrong code, and an expired code
        # so this endpoint does not say whether the email is registered.
        invalid = {'otp': 'Invalid or expired OTP code.'}
        if not verification or verification.is_expired():
            raise serializers.ValidationError(invalid)

        try:
            user = CustomUser.objects.get(email=email)
        except CustomUser.DoesNotExist:
            raise serializers.ValidationError(invalid)

        if not user.is_active or user.is_suspended or not user.is_email_verified:
            raise serializers.ValidationError(invalid)

        attrs['verification'] = verification
        attrs['user'] = user
        return attrs


class VerifyPasswordResetOTPSerializer(serializers.Serializer):
    email = serializers.EmailField()
    otp = serializers.CharField(max_length=6)

    def validate(self, attrs):
        email = attrs.get('email').lower().strip()
        otp = attrs.get('otp')

        verification = EmailVerification.objects.filter(
            email=email,
            token=otp,
            verification_type='password_reset',  
            is_verified=False
        ).order_by('-created_at').first()

        if not verification:
            raise serializers.ValidationError({
                'otp': 'Invalid or incorrect OTP code.'
            })

        if verification.is_expired():
            raise serializers.ValidationError({
                'otp': 'OTP has expired. Please request a new one.'
            })

        try:
            user = CustomUser.objects.get(email=email)
            attrs['verification'] = verification
            attrs['user'] = user

        except CustomUser.DoesNotExist:
            raise serializers.ValidationError({
                'email': 'User not found.'
            })

        return attrs
    

class GoogleAuthSerializer(serializers.Serializer):
    token = serializers.CharField()
    remember = serializers.BooleanField(required=False, default=False)  

    def validate_token(self, value):
        try:
            id_info = id_token.verify_oauth2_token(
                value,
                google_requests.Request(),
                settings.GOOGLE_CLIENT_ID,
                clock_skew_in_seconds=10
            )

            if id_info.get('iss') not in ['accounts.google.com', 'https://accounts.google.com']:
                raise serializers.ValidationError('Invalid token issuer.')

            # Only trust the email if Google says it has verified it. Otherwise someone
            # could sign in as an address they do not control.
            if not id_info.get('email'):
                raise serializers.ValidationError('Google did not return an email address.')
            if id_info.get('email_verified') not in (True, 'true'):
                raise serializers.ValidationError('Your Google account email is not verified.')

            self.id_info = id_info
            return value

        except ValueError as e:
            raise serializers.ValidationError(f'Invalid Google token: {str(e)}')

    def get_user_data(self):
        email = self.id_info.get('email').strip().lower()
        return {
            'email': email,
            'first_name': self.id_info.get('given_name', ''),
            'last_name': self.id_info.get('family_name', ''),
            'username': email.split('@')[0],
        }
    
class SetPasswordSerializer(serializers.Serializer):
    new_password = serializers.CharField(write_only=True)
    confirm_password = serializers.CharField(write_only=True)

    def validate_new_password(self, value):
        try:
            validate_password(value)
        except DjangoValidationError as e:
            raise serializers.ValidationError(e.messages)
        return value
    
    def validate(self, data):
        if data['new_password'] != data['confirm_password']:
            raise serializers.ValidationError({'confirm_password': 'Passwords do not match.'})
        return data