"""Display helpers for quantities stored with 6 decimal places."""
from decimal import Decimal, InvalidOperation

from django import template

register = template.Library()


@register.filter
def qty(value):
    """32.500000 -> 32.5, 7.000000 -> 7. Display only; stored precision is untouched.

    Non-numeric input is returned unchanged so templates never raise.
    """
    if value is None or value == "":
        return value
    try:
        number = Decimal(str(value))
    except (InvalidOperation, ValueError):
        return value
    if not number.is_finite():
        return value
    text = format(number.quantize(Decimal("0.000001")), "f")
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return "0" if text in ("-0", "") else text
