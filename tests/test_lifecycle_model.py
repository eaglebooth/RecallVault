import hashlib
import unittest


OWNER = "0x" + "1" * 40
BUYER = "0x" + "2" * 40
STRANGER = "0x" + "3" * 40


class VaultModel:
    def __init__(self, funding=100, full=30, partial=15):
        self.owner = OWNER
        self.buyer = BUYER
        self.balance = funding
        self.available = funding
        self.reserved = 0
        self.paid = 0
        self.claim_reserve = 0
        self.status = "OPEN"
        self.decision = "PENDING"
        self.replacement_used = False
        self.full = full
        self.partial = partial
        self.serial_claims = {}
        self.purchase_claims = {}
        self.serial = ""
        self.purchase = ""
        self.model_match = "UNVERIFIED"
        self.severity = "UNVERIFIED"

    @staticmethod
    def digest(content):
        return "sha256:" + hashlib.sha256(content.encode("utf-8")).hexdigest()

    @staticmethod
    def consistent_verdict(decision, model_match, severity):
        if decision == "FULL":
            return model_match == "MATCH" and severity == "CRITICAL"
        if decision == "PARTIAL":
            return model_match == "MATCH" and severity == "REPAIR"
        if decision == "ZERO":
            return model_match == "NO_MATCH" or (
                model_match == "MATCH" and severity == "NOTICE_ONLY"
            )
        if decision == "MORE_EVIDENCE":
            return model_match == "UNVERIFIED" or severity == "UNVERIFIED"
        return False

    def file_claim(self, sender, serial="serial-a", purchase="purchase-a"):
        if self.status != "OPEN" or self.available < self.full:
            return "REJECTED"
        if serial in self.serial_claims:
            return "SERIAL_ALREADY_CLAIMED"
        if purchase in self.purchase_claims:
            return "PURCHASE_PROOF_ALREADY_USED"
        self.buyer = sender
        self.serial = serial
        self.purchase = purchase
        self.serial_claims[serial] = 1
        self.purchase_claims[purchase] = 1
        self.available -= self.full
        self.reserved += self.full
        self.claim_reserve = self.full
        self.status = "AWAITING_RESPONSE"
        return "FILED"

    def cancel(self, sender):
        if sender != self.buyer:
            return "BUYER_ONLY"
        if self.status not in ("AWAITING_RESPONSE", "MORE_EVIDENCE"):
            return "CLAIM_CANNOT_BE_CANCELLED"
        self.available += self.claim_reserve
        self.reserved -= self.claim_reserve
        self.claim_reserve = 0
        self.status = "CANCELLED"
        return "CLAIM_CANCELLED"

    def replace(self, sender, purchase="purchase-b"):
        if sender != self.buyer:
            return "BUYER_ONLY"
        if self.status != "MORE_EVIDENCE" or self.replacement_used:
            return "REPLACEMENT_NOT_AVAILABLE"
        if purchase in self.purchase_claims:
            return "PURCHASE_PROOF_ALREADY_USED"
        self.purchase_claims[purchase] = 1
        self.purchase = purchase
        self.replacement_used = True
        self.status = "READY_FOR_REVIEW"
        return "REPLACEMENT_LOCKED"

    def review(self, decision, model_match="UNVERIFIED", severity="UNVERIFIED"):
        if not self.consistent_verdict(decision, model_match, severity):
            decision = "MORE_EVIDENCE"
            model_match = "UNVERIFIED"
            severity = "UNVERIFIED"
        if decision == "MORE_EVIDENCE" and self.replacement_used:
            self.available += self.claim_reserve
            self.reserved -= self.claim_reserve
            self.claim_reserve = 0
            self.status = "EVIDENCE_EXHAUSTED"
            return self.status
        self.decision = decision
        self.model_match = model_match
        self.severity = severity
        self.status = "MORE_EVIDENCE" if decision == "MORE_EVIDENCE" else "RULING_READY"
        return self.status

    def settle(self, sender):
        if sender not in (self.owner, self.buyer):
            return "PARTY_ONLY"
        if self.status != "RULING_READY":
            return "RULING_NOT_READY"
        if not self.consistent_verdict(self.decision, self.model_match, self.severity):
            return "INCONSISTENT_VERDICT"
        payout = self.full if self.decision == "FULL" else self.partial if self.decision == "PARTIAL" else 0
        remainder = self.claim_reserve - payout
        self.balance -= payout
        self.available += remainder
        self.reserved -= self.claim_reserve
        self.paid += payout
        self.claim_reserve = 0
        self.status = "PAID_FULL" if payout == self.full else "PAID_PARTIAL" if payout else "REJECTED"
        return self.status

    def conserved(self):
        return self.balance == self.available + self.reserved


class LifecycleBehaviorTests(unittest.TestCase):
    def test_full_payout_conserves_value_and_cannot_settle_twice(self):
        model = VaultModel()
        self.assertEqual(model.file_claim(BUYER), "FILED")
        model.status = "READY_FOR_REVIEW"
        self.assertEqual(model.review("FULL", "MATCH", "CRITICAL"), "RULING_READY")
        self.assertEqual(model.settle(BUYER), "PAID_FULL")
        self.assertEqual(model.balance, 70)
        self.assertEqual(model.paid, 30)
        self.assertTrue(model.conserved())
        self.assertEqual(model.settle(BUYER), "RULING_NOT_READY")

    def test_unauthorized_settlement_does_not_move_value(self):
        model = VaultModel()
        model.file_claim(BUYER)
        model.status = "READY_FOR_REVIEW"
        model.review("PARTIAL", "MATCH", "REPAIR")
        before = (model.balance, model.available, model.reserved)
        self.assertEqual(model.settle(STRANGER), "PARTY_ONLY")
        self.assertEqual((model.balance, model.available, model.reserved), before)

    def test_buyer_can_recover_reserve_before_owner_response(self):
        model = VaultModel()
        model.file_claim(BUYER)
        self.assertEqual(model.cancel(STRANGER), "BUYER_ONLY")
        self.assertEqual(model.cancel(BUYER), "CLAIM_CANCELLED")
        self.assertEqual((model.available, model.reserved), (100, 0))
        self.assertTrue(model.conserved())

    def test_content_bytes_must_match_the_committed_digest(self):
        original = "Recall R-220 applies to model HHM-220 batch 2026-04-A."
        changed = original + " Expanded to every model."
        committed = VaultModel.digest(original)
        self.assertEqual(VaultModel.digest(original), committed)
        self.assertNotEqual(VaultModel.digest(changed), committed)

    def test_serial_and_purchase_proof_cannot_be_reused(self):
        first = VaultModel()
        self.assertEqual(first.file_claim(BUYER, "serial-a", "purchase-a"), "FILED")

        second = VaultModel()
        second.serial_claims = first.serial_claims.copy()
        second.purchase_claims = first.purchase_claims.copy()
        self.assertEqual(
            second.file_claim(STRANGER, "serial-a", "purchase-b"),
            "SERIAL_ALREADY_CLAIMED",
        )
        self.assertEqual(
            second.file_claim(STRANGER, "serial-b", "purchase-a"),
            "PURCHASE_PROOF_ALREADY_USED",
        )

    def test_replacement_purchase_proof_must_be_new(self):
        model = VaultModel()
        model.file_claim(BUYER, "serial-a", "purchase-a")
        model.status = "MORE_EVIDENCE"
        self.assertEqual(
            model.replace(BUYER, "purchase-a"),
            "PURCHASE_PROOF_ALREADY_USED",
        )
        self.assertEqual(model.replace(BUYER, "purchase-b"), "REPLACEMENT_LOCKED")

    def test_conflicting_verdict_cannot_reach_payout(self):
        model = VaultModel()
        model.file_claim(BUYER)
        model.status = "READY_FOR_REVIEW"
        self.assertEqual(
            model.review("FULL", "NO_MATCH", "NOTICE_ONLY"),
            "MORE_EVIDENCE",
        )
        self.assertEqual(model.settle(BUYER), "RULING_NOT_READY")

        model.status = "RULING_READY"
        model.decision = "PARTIAL"
        model.model_match = "MATCH"
        model.severity = "CRITICAL"
        self.assertEqual(model.settle(BUYER), "INCONSISTENT_VERDICT")

    def test_second_inconclusive_review_releases_reserve(self):
        model = VaultModel()
        model.file_claim(BUYER)
        model.status = "READY_FOR_REVIEW"
        self.assertEqual(model.review("MORE_EVIDENCE"), "MORE_EVIDENCE")
        self.assertEqual(model.replace(BUYER), "REPLACEMENT_LOCKED")
        self.assertEqual(model.review("MORE_EVIDENCE"), "EVIDENCE_EXHAUSTED")
        self.assertEqual((model.available, model.reserved), (100, 0))
        self.assertTrue(model.conserved())


if __name__ == "__main__":
    unittest.main()
