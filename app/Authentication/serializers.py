"""Auth serializers that are not part of the user_database app."""
from django.contrib.auth import get_user_model
from rest_framework.exceptions import AuthenticationFailed
from rest_framework_simplejwt.serializers import TokenRefreshSerializer
from rest_framework_simplejwt.settings import api_settings

from .tokens import refresh_lifetime


class RememberTokenRefreshSerializer(TokenRefreshSerializer):
    """Rotate refresh tokens without dropping a Remember me session back to 6 hours."""

    def validate(self, attrs):
        refresh = self.token_class(attrs["refresh"])
        remember = bool(refresh.payload.get("remember", False))

        user_id = refresh.payload.get(api_settings.USER_ID_CLAIM, None)
        if user_id and (
            user := get_user_model().objects.filter(
                **{api_settings.USER_ID_FIELD: user_id}
            ).first()
        ):
            if not api_settings.USER_AUTHENTICATION_RULE(user):
                raise AuthenticationFailed(
                    self.error_messages["no_active_account"],
                    "no_active_account",
                )

        data = {"access": str(refresh.access_token)}

        if api_settings.ROTATE_REFRESH_TOKENS:
            if api_settings.BLACKLIST_AFTER_ROTATION:
                try:
                    refresh.blacklist()
                except AttributeError:
                    pass

            refresh.set_jti()
            refresh.set_exp(lifetime=refresh_lifetime(remember))
            refresh.set_iat()
            refresh["remember"] = remember
            refresh.outstand()
            data["refresh"] = str(refresh)

        return data
