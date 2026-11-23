"""Upload quantity resolution: derive only from explicit total/headcount."""
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from django.core.exceptions import ValidationError
from .models import Recipe


def resolve_upload_amount(raw, total=None, headcount=None):
    def number(value):
        try:
            n = Decimal(str(value).replace(',', '').strip())
            if not n.is_finite() or n <= 0:
                raise ValueError()
            return n
        except (InvalidOperation, ValueError, TypeError):
            raise ValidationError('수량과 식수는 0보다 큰 유한한 숫자여야 합니다.')
    if raw is not None and str(raw).strip():
        amount = number(raw)
        status = '입력값'
    elif total is not None and str(total).strip() and headcount is not None and str(headcount).strip():
        count = number(headcount)
        if count != count.to_integral_value():
            raise ValidationError('예상 식수는 정수여야 합니다.')
        amount = (number(total) / count).quantize(Decimal('.000001'), rounding=ROUND_HALF_UP)
        status = '총량 ÷ 식수 자동 계산'
    else:
        return None, '기준량 미입력'
    if amount <= 0 or amount > Decimal('99999999.999999') or amount.normalize().as_tuple().exponent < -6:
        raise ValidationError('1인분 수량은 양수이며 소수점 6자리 이하여야 합니다.')
    return amount, status


def save_upload_recipe(menu, ingredient, amount, unit):
    existing = Recipe.objects.select_for_update().filter(menu=menu, ingredient=ingredient).first()
    if amount is None and existing is not None and existing.required_amount is not None:
        return existing, '기존 기준량 유지'
    row, _ = Recipe.objects.update_or_create(menu=menu, ingredient=ingredient,
        defaults={'required_amount': amount, 'unit': unit})
    return row, '기준량 미입력' if amount is None else ''
