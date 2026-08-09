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

    def file_claim(self, sender):
        if self.status != "OPEN" or self.available < self.full:
            return "REJECTED"
        self.buyer = sender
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

    def replace(self, sender):
        if sender != self.buyer:
            return "BUYER_ONLY"
        if self.status != "MORE_EVIDENCE" or self.replacement_used:
            return "REPLACEMENT_NOT_AVAILABLE"
        self.replacement_used = True
        self.status = "READY_FOR_REVIEW"
        return "REPLACEMENT_LOCKED"

    def review(self, decision):
        if decision == "MORE_EVIDENCE" and self.replacement_used:
            self.available += self.claim_reserve
            self.reserved -= self.claim_reserve
            self.claim_reserve = 0
            self.status = "EVIDENCE_EXHAUSTED"
            return self.status
        self.decision = decision
        self.status = "MORE_EVIDENCE" if decision == "MORE_EVIDENCE" else "RULING_READY"
        return self.status

    def settle(self, sender):
        if sender not in (self.owner, self.buyer):
            return "PARTY_ONLY"
        if self.status != "RULING_READY":
            return "RULING_NOT_READY"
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
        self.assertEqual(model.review("FULL"), "RULING_READY")
        self.assertEqual(model.settle(BUYER), "PAID_FULL")
        self.assertEqual(model.balance, 70)
        self.assertEqual(model.paid, 30)
        self.assertTrue(model.conserved())
        self.assertEqual(model.settle(BUYER), "RULING_NOT_READY")

    def test_unauthorized_settlement_does_not_move_value(self):
        model = VaultModel()
        model.file_claim(BUYER)
        model.status = "READY_FOR_REVIEW"
        model.review("PARTIAL")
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
