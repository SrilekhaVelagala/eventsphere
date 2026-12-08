from decimal import Decimal, ROUND_HALF_UP, InvalidOperation
from typing import Union
from fastapi import HTTPException, status
import math

MAX_RUPEES = Decimal("100000000")  # ₹10,00,00,000 (10 crore)


def to_paise(rupees: Union[float, int, str, Decimal]) -> int:
    """
    Converts a rupee amount to integer paise using Decimal ROUND_HALF_UP.
    Validates:
      - Must be a valid number (no NaN, Inf, non-numeric text)
      - Must be greater than 0: 'Amount must be greater than zero.'
      - Must have at most 2 decimal places and <= 10 crore: 'Enter a valid amount.'
    """
    if rupees is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Enter a valid amount."
        )

    if isinstance(rupees, float):
        if math.isnan(rupees) or math.isinf(rupees):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Enter a valid amount."
            )
        # Convert float via string representation
        rupee_str = str(rupees)
    elif isinstance(rupees, (int, str, Decimal)):
        rupee_str = str(rupees).strip()
    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Enter a valid amount."
        )

    try:
        dec = Decimal(rupee_str)
    except (InvalidOperation, ValueError):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Enter a valid amount."
        )

    if dec.is_nan() or dec.is_infinite():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Enter a valid amount."
        )

    if dec <= 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Amount must be greater than zero."
        )

    if dec > MAX_RUPEES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Enter a valid amount."
        )

    # Check decimal places
    # If exponent is negative, number of decimal digits is abs(exponent)
    # E.g. Decimal('10.555').as_tuple().exponent == -3 -> 3 decimals
    exponent = dec.as_tuple().exponent
    if isinstance(exponent, int) and exponent < -2:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Enter a valid amount."
        )

    paise = (dec * Decimal("100")).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    return int(paise)


def from_paise(paise: int) -> float:
    """
    Converts integer paise back to float rupees rounded to 2 decimal places.
    """
    if paise is None:
        return 0.0
    dec = (Decimal(paise) / Decimal("100")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return float(dec)


def format_inr(amount_rupees: Union[float, int, Decimal]) -> str:
    """
    Formats a rupee number using Indian number grouping (e.g. 5,00,000 or 50,000).
    Does not add currency symbol so caller can decide if symbol is needed.
    """
    if amount_rupees is None:
        return "0"
    dec = Decimal(str(amount_rupees)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    parts = f"{dec:.2f}".split(".")
    integer_part = parts[0]
    decimal_part = parts[1]

    is_negative = integer_part.startswith("-")
    if is_negative:
        integer_part = integer_part[1:]

    if len(integer_part) <= 3:
        formatted = integer_part
    else:
        last3 = integer_part[-3:]
        rest = integer_part[:-3]
        groups = []
        while len(rest) > 2:
            groups.insert(0, rest[-2:])
            rest = rest[:-2]
        if rest:
            groups.insert(0, rest)
        formatted = ",".join(groups) + "," + last3

    if is_negative:
        formatted = "-" + formatted

    if decimal_part == "00":
        return formatted
    return f"{formatted}.{decimal_part}"
