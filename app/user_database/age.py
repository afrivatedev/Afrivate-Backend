"""Signup age rule. AfriVate accounts are for adults."""

from datetime import date

from django.utils import timezone

MINIMUM_ACCOUNT_AGE = 18


def parse_adult_date_of_birth(value):
    """Return (date, error_message). error_message is None when the person is 18 or older."""
    if value in (None, ""):
        return None, "Date of birth is required."
    if isinstance(value, date):
        born = value
    else:
        try:
            born = date.fromisoformat(str(value).strip()[:10])
        except ValueError:
            return None, "Enter a real date of birth."
    today = timezone.now().date()
    if born > today:
        return None, "Date of birth cannot be in the future."
    years = today.year - born.year - ((today.month, today.day) < (born.month, born.day))
    if years < MINIMUM_ACCOUNT_AGE:
        return None, "You must be 18 or older to create an AfriVate account."
    return born, None
