"""New accounts must include a date of birth, and the person must be 18 or older."""

from django.test import TestCase

from user_database.serializers import CustomUserRegistrationSerializer


class RegistrationAgeTests(TestCase):
    def _data(self, date_of_birth):
        return {
            "username": "ada_age",
            "email": "ada-age@example.com",
            "password": "GoodPass123!",
            "password2": "GoodPass123!",
            "role": "pathfinder",
            "date_of_birth": date_of_birth,
        }

    def test_under_18_is_rejected(self):
        serializer = CustomUserRegistrationSerializer(data=self._data("2016-04-01"))
        self.assertFalse(serializer.is_valid())
        self.assertIn("date_of_birth", serializer.errors)

    def test_adult_is_accepted(self):
        serializer = CustomUserRegistrationSerializer(data=self._data("2000-01-15"))
        self.assertTrue(serializer.is_valid(), serializer.errors)
