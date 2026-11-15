"""US3.4 contract and FE/BE parity. No database access or checkout API."""

import json
from pathlib import Path
import unittest

from pydantic import ValidationError
from schemas import DeliveryRecipient

FIXTURES = json.loads((Path(__file__).parents[2] / "FE/tests/fixtures/delivery-recipient.json").read_text())


class RecipientContract(unittest.TestCase):
    def test_shared_frontend_backend_contract(self):
        for case in FIXTURES["cases"]:
            with self.subTest(case=case["name"]):
                raw = FIXTURES["valid"] | case["patch"]
                before = raw.copy()
                if "error" in case:
                    with self.assertRaises(ValidationError) as caught:
                        DeliveryRecipient.model_validate(raw)
                    self.assertEqual({e["loc"][0] for e in caught.exception.errors()}, {case["error"]})
                else:
                    self.assertEqual(DeliveryRecipient.model_validate(raw).model_dump(), FIXTURES["valid"] | case["expected"])
                self.assertEqual(raw, before)

    def test_valid_and_omitted_optional_note(self):
        self.assertEqual(DeliveryRecipient(**FIXTURES["valid"]).model_dump(), FIXTURES["valid"])
        self.assertEqual(DeliveryRecipient(**{k: v for k, v in FIXTURES["valid"].items() if k != "delivery_note"}).delivery_note, "")

    def test_missing_required_fields(self):
        for field in ("recipient_name", "recipient_phone", "delivery_address"):
            with self.subTest(field=field), self.assertRaises(ValidationError):
                DeliveryRecipient(**{k: v for k, v in FIXTURES["valid"].items() if k != field})

    def test_text_boundaries_after_trimming_unicode(self):
        for field, limit in (("recipient_name", 100), ("delivery_address", 1000), ("delivery_note", 500)):
            with self.subTest(field=field):
                value = "𠮷" * limit
                self.assertEqual(getattr(DeliveryRecipient(**(FIXTURES["valid"] | {field: "  " + value + "  "})), field), value)
                with self.assertRaises(ValidationError):
                    DeliveryRecipient(**(FIXTURES["valid"] | {field: value + "a"}))

    def test_raw_phone_boundary(self):
        self.assertEqual(DeliveryRecipient(**(FIXTURES["valid"] | {"recipient_phone": "0" + "-" * 22 + "901234567"})).recipient_phone, "0901234567")
        with self.assertRaises(ValidationError):
            DeliveryRecipient(**(FIXTURES["valid"] | {"recipient_phone": "0" + "-" * 23 + "901234567"}))

    def test_rejects_non_string_fields(self):
        for field in FIXTURES["valid"]:
            for value in (None, 123, True, [], {}):
                with self.subTest(field=field, value=value), self.assertRaises(ValidationError):
                    DeliveryRecipient(**(FIXTURES["valid"] | {field: value}))

    def test_client_cannot_attach_identity_prices_status_or_arbitrary_fields(self):
        for field in ("user_id", "customer_id", "shipper_id", "total_amount", "unit_price", "order_status", "payment_status", "unexpected"):
            with self.subTest(field=field), self.assertRaises(ValidationError):
                DeliveryRecipient(**(FIXTURES["valid"] | {field: "client-controlled"}))

    def test_validated_dto_has_only_delivery_fields(self):
        self.assertEqual(set(DeliveryRecipient.model_fields), set(FIXTURES["valid"]))
        self.assertEqual(DeliveryRecipient.model_json_schema()["additionalProperties"], False)
        # Public request documentation must allow formatted/+84 input, not only canonical output.
        self.assertEqual(DeliveryRecipient.model_json_schema()["properties"]["recipient_phone"]["maxLength"], 32)
