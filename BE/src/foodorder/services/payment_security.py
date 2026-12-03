"""Server-side payment primitives for FoodOrder.

These helpers deliberately do not mark orders paid. The caller must additionally
validate the transaction reference, exact amount, currency, merchant and provider
success status, then persist the result idempotently in a database transaction.
"""
from __future__ import annotations

import hashlib
import hmac
import os
from decimal import Decimal, InvalidOperation
from typing import Mapping
from urllib.parse import quote_plus, urlencode


def _secret(name: str) -> str:
    value = os.getenv(name, "").strip()
    if not value:
        raise RuntimeError(f"Missing payment setting: {name}")
    return value


def amount_to_minor_units(amount: Decimal) -> int:
    """Convert VND amount to integer; reject fractional VND and non-positive values."""
    try:
        normalized = Decimal(amount)
    except (InvalidOperation, TypeError):
        raise ValueError("Invalid amount")
    if not normalized.is_finite() or normalized <= 0 or normalized != normalized.to_integral_value():
        raise ValueError("VND amount must be a positive integer")
    return int(normalized)


def _vnpay_query_string(params: Mapping[str, str]) -> str:
    # VNPay v2.1.0: sort keys and URL encode values before HMAC-SHA512.
    pairs = [(k, str(v)) for k, v in sorted(params.items()) if v is not None and str(v) != ""]
    return urlencode(pairs, quote_via=quote_plus)


def vnpay_sign(params: Mapping[str, str], secret: str | None = None) -> str:
    key = secret or _secret("VNPAY_HASH_SECRET")
    return hmac.new(key.encode(), _vnpay_query_string(params).encode(), hashlib.sha512).hexdigest()


def vnpay_verify(params: Mapping[str, str]) -> bool:
    received = str(params.get("vnp_SecureHash", ""))
    if not received:
        return False
    unsigned = {k: str(v) for k, v in params.items() if k not in {"vnp_SecureHash", "vnp_SecureHashType"}}
    try:
        expected = vnpay_sign(unsigned)
    except RuntimeError:
        return False
    return hmac.compare_digest(received.lower(), expected.lower())


def momo_create_signature(payload: Mapping[str, object], secret: str | None = None) -> str:
    """MoMo captureWallet v2 signature; fields are in provider-defined order."""
    key = secret or _secret("MOMO_SECRET_KEY")
    names = ("accessKey", "amount", "extraData", "ipnUrl", "orderId", "orderInfo",
             "partnerCode", "redirectUrl", "requestId", "requestType")
    raw = "&".join(f"{name}={payload.get(name, '')}" for name in names)
    return hmac.new(key.encode(), raw.encode(), hashlib.sha256).hexdigest()


def momo_ipn_verify(payload: Mapping[str, object]) -> bool:
    """Verify MoMo captureWallet IPN HMAC-SHA256 using documented response field order."""
    received = str(payload.get("signature", ""))
    if not received:
        return False
    try:
        key = _secret("MOMO_SECRET_KEY")
    except RuntimeError:
        return False
    names = ("accessKey", "amount", "extraData", "message", "orderId", "orderInfo",
             "orderType", "partnerCode", "payType", "requestId", "responseTime",
             "resultCode", "transId")
    raw = "&".join(f"{name}={payload.get(name, '')}" for name in names)
    expected = hmac.new(key.encode(), raw.encode(), hashlib.sha256).hexdigest()
    return hmac.compare_digest(received.lower(), expected.lower())


def bank_vietqr_url(*, bank_bin: str, account_number: str, amount: int, add_info: str,
                    account_name: str = "") -> str:
    """Create a VietQR image URL. This is NOT proof of payment or bank reconciliation."""
    if not bank_bin.isdigit() or not account_number.isdigit():
        raise ValueError("Bank BIN and account number must contain digits only")
    if amount_to_minor_units(Decimal(amount)) <= 0:
        raise ValueError("Invalid transfer amount")
    if not add_info.strip() or len(add_info) > 50:
        raise ValueError("Transfer reference must be 1-50 characters")
    name = quote_plus(account_name.strip()) if account_name else ""
    return (f"https://img.vietqr.io/image/{bank_bin}-{account_number}-qr_only.png"
            f"?amount={amount}&addInfo={quote_plus(add_info.strip())}&accountName={name}")
