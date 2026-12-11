"""DZD amounts and signed SQLite INTEGER centimes (100 centimes per DZD)."""

import re
from contextlib import contextmanager
from decimal import Context, Decimal, Inexact, InvalidOperation, ROUND_HALF_UP, localcontext

CENTIME = Decimal("0.01")
ZERO = Decimal("0.00")
MIN_CENTIMES = -(2**63)
MAX_CENTIMES = 2**63 - 1
_MIN_DZD = Decimal(f"{MIN_CENTIMES}e-2")
_MAX_DZD = Decimal(f"{MAX_CENTIMES}e-2")

# A line has at most 19 centime digits and SQLite has at most 2**63-1 rows.
# Allow headroom for report subtotals, and fail if an operation loses digits.
_CALCULATION = Context(prec=50)
_CALCULATION.traps[Inexact] = True
_NUMBER = re.compile(r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?")


class MoneyError(ValueError):
    """Invalid monetary input, precision or range."""


@contextmanager
def exact_calculation():
    """Isolate multi-line report arithmetic from the caller's Decimal context."""
    with localcontext(_CALCULATION):
        yield


def as_decimal(value: object) -> Decimal:
    """Parse finite DZD. Legacy floats convey only their shortest decimal spelling."""
    if isinstance(value, bool) or not isinstance(value, (Decimal, int, str, float)):
        raise MoneyError("Expected a decimal monetary amount.")
    if isinstance(value, float):
        value = str(value)
    if isinstance(value, str):
        value = value.strip()
        if not _NUMBER.fullmatch(value):
            raise MoneyError("Invalid decimal monetary amount.")
    try:
        amount = Decimal(value)
    except InvalidOperation as exc:
        raise MoneyError("Invalid decimal monetary amount.") from exc
    if not amount.is_finite():
        raise MoneyError("Monetary amounts must be finite.")
    return amount


def validate_amount(value: object, *, round_half_up: bool = False) -> Decimal:
    """Return two-place DZD. Only an explicit opt-in may round fractional centimes."""
    amount = as_decimal(value)
    # Avoid expanding an unbounded exponent. The final check includes rounding.
    if amount and amount.adjusted() > 16:
        raise MoneyError("Amount exceeds the signed 64-bit centime range.")
    with localcontext(_CALCULATION) as ctx:
        ctx.traps[Inexact] = False
        result = amount.quantize(CENTIME, rounding=ROUND_HALF_UP)
    if not round_half_up and result != amount:
        raise MoneyError("Amount contains a fractional centime.")
    if not _MIN_DZD <= result <= _MAX_DZD:
        raise MoneyError("Amount exceeds the signed 64-bit centime range.")
    return result if result else ZERO


def parse_amount_cell(value: object) -> Decimal:
    """Read a journal/Excel cell. Accept blank as zero and spaces as thousands separators."""
    if value is None:
        return ZERO
    if isinstance(value, str):
        value = value.strip().replace("\u202f", " ").replace(",", ".")
        if not value:
            return ZERO
        if " " in value:
            if not re.fullmatch(r"[+-]?\d{1,3}(?: \d{3})+(?:\.\d+)?", value):
                raise MoneyError("Invalid thousands grouping in monetary amount.")
            value = value.replace(" ", "")
    amount = validate_amount(value)
    if amount < 0:
        raise MoneyError("Debit and credit amounts must be non-negative.")
    return amount


def to_centimes(value: object) -> int:
    """Convert DZD to checked integer centimes without rounding."""
    with exact_calculation():
        return int(validate_amount(value) * 100)


def from_centimes(centimes: int) -> Decimal:
    """Convert a signed SQLite INTEGER to exact two-place DZD."""
    if isinstance(centimes, bool) or not isinstance(centimes, int):
        raise MoneyError("Expected integer centimes.")
    if not MIN_CENTIMES <= centimes <= MAX_CENTIMES:
        raise MoneyError("Expected signed 64-bit integer centimes.")
    with exact_calculation():
        return Decimal(centimes).scaleb(-2)


def add(left: object, right: object) -> Decimal:
    return from_centimes(to_centimes(left) + to_centimes(right))


def subtract(left: object, right: object) -> Decimal:
    return from_centimes(to_centimes(left) - to_centimes(right))


def compare(left: object, right: object) -> int:
    a, b = validate_amount(left), validate_amount(right)
    return (a > b) - (a < b)


def legacy_real(centimes: int) -> float:
    """Bind to SQLite REAL only if reading the float back preserves the centimes."""
    amount = from_centimes(centimes)
    value = float(amount)
    if as_decimal(value) != amount:
        raise MoneyError("SQLite REAL cannot preserve this amount to the centime.")
    return value
