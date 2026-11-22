"""Budget domain validation."""

from decimal import Decimal, InvalidOperation


def validate_budget_amount(amount):
    try:
        value = Decimal(str(amount))
    except (InvalidOperation, TypeError, ValueError):
        return False, "Ngân sách phải là số tiền hợp lệ."

    if not value.is_finite() or value <= 0:
        return False, "Ngân sách phải lớn hơn 0."

    return True, ""
