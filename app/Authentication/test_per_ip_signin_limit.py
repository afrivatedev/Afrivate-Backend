"""Per-IP sign-in limit.

1. Twenty failed sign-ins from one IP, across different accounts, lock that IP.
2. The locked IP is refused even with the right password for an existing account.
3. Another IP is not affected.
4. Spoofing X-Forwarded-For does not get around the lock.
"""
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from user_database.models import CustomUser

GOOD_PASSWORD = 'GoodPass123!'


@override_settings(CACHES={'default': {'BACKEND': 'django.core.cache.backends.locmem.LocMemCache'}})
class PerIpSignInLimitTests(TestCase):
    def setUp(self):
        cache.clear()
        CustomUser.objects.create_user(
            username='ipuser', email='ipuser@example.com', password=GOOD_PASSWORD,
            role='pathfinder', is_email_verified=True,
        )
        self.url = reverse('accounts:login')

    def _login(self, username, password, ip, **extra):
        return APIClient().post(
            self.url, {'username_or_email': username, 'password': password},
            format='json', REMOTE_ADDR=ip, **extra,
        )

    def _fail_many(self, ip, count):
        for i in range(count):
            response = self._login(f'nobody{i}@example.com', 'wrong-guess', ip)
            self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_twenty_failures_from_one_ip_lock_that_ip(self):
        self._fail_many('198.51.100.7', 20)
        response = self._login('ipuser', GOOD_PASSWORD, '198.51.100.7')
        self.assertEqual(response.status_code, status.HTTP_429_TOO_MANY_REQUESTS)

    def test_other_ips_are_not_affected(self):
        self._fail_many('198.51.100.7', 20)
        response = self._login('ipuser', GOOD_PASSWORD, '198.51.100.8')
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_spoofed_forwarded_header_does_not_reset_the_ip_lock(self):
        self._fail_many('198.51.100.7', 20)
        response = self._login(
            'ipuser', GOOD_PASSWORD, '198.51.100.7', HTTP_X_FORWARDED_FOR='203.0.113.200',
        )
        self.assertEqual(response.status_code, status.HTTP_429_TOO_MANY_REQUESTS)

    def test_nineteen_failures_do_not_lock_the_ip(self):
        self._fail_many('198.51.100.7', 19)
        response = self._login('ipuser', GOOD_PASSWORD, '198.51.100.7')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
