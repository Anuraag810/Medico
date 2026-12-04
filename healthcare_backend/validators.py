"""Shared input validators for the healthcare_backend project."""

import re

from rest_framework import serializers

PHONE_PATTERN = re.compile(r'^\+?[\d(][\d\s\-()]*\d$')


def validate_phone_number_value(value: str, *, allow_blank: bool = False) -> str:
    """Validate and normalize a phone number string (7-15 digits)."""
    cleaned = value.strip()
    if not cleaned:
        if allow_blank:
            return ''
        raise serializers.ValidationError('Phone number cannot be blank.')

    digits = re.sub(r'\D', '', cleaned)
    if not PHONE_PATTERN.match(cleaned) or not (7 <= len(digits) <= 15):
        raise serializers.ValidationError(
            'Enter a valid phone number (7 to 15 digits; only digits, spaces, +, -, and parentheses allowed).'
        )
    return cleaned
