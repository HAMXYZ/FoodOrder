from sqlalchemy import CheckConstraint, UniqueConstraint

from foodorder.models.extended import PaymentTransaction


def test_payment_transaction_is_additive_and_does_not_store_secrets_or_raw_payload():
    table = PaymentTransaction.__table__
    assert table.name == "payment_transactions"
    assert {"id", "order_id", "provider", "status", "amount", "currency",
            "request_id", "provider_order_id", "provider_transaction_id",
            "checkout_url", "failure_code", "failure_message", "created_at",
            "updated_at", "paid_at"} <= set(table.columns.keys())
    assert "raw_payload" not in table.columns
    assert "secret" not in table.columns


def test_payment_transaction_has_provider_status_and_idempotency_constraints():
    table = PaymentTransaction.__table__
    unique_sets = {
        tuple(column.name for column in constraint.columns)
        for constraint in table.constraints
        if isinstance(constraint, UniqueConstraint)
    }
    assert ("provider", "request_id") in unique_sets
    assert ("provider", "provider_order_id") in unique_sets
    checks = [c for c in table.constraints if isinstance(c, CheckConstraint)]
    assert any("vnpay" in str(c.sqltext) and "momo" in str(c.sqltext) for c in checks)
    assert any("pending" in str(c.sqltext) and "succeeded" in str(c.sqltext) for c in checks)
