import ast
import copy
import hashlib
import json
import types
import typing
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
CONTRACT = ROOT / "contracts" / "RecallVault.py"
SOURCE = CONTRACT.read_text(encoding="utf-8")
TREE = ast.parse(SOURCE)
BUYER = "0x" + "2" * 40
OWNER = "0x" + "1" * 40
OTHER = "0x" + "3" * 40
PROOF_URL = "https://arweave.net/" + "a" * 43
DIGEST_A = "sha256:" + "a" * 64
DIGEST_B = "sha256:" + "b" * 64
DIGEST_C = "sha256:" + "c" * 64


class UserError(Exception):
    pass


class SenderAddress:
    def __init__(self, value):
        self.as_hex = value


class FakeMap(dict):
    pass


def load_production_harness():
    contract = next(
        node for node in TREE.body
        if isinstance(node, ast.ClassDef) and node.name == "RecallVault"
    )
    names = {
        "_valid_immutable_url",
        "_valid_digest",
        "_sha256_digest",
        "_consistent_verdict",
        "file_claim",
        "replace_purchase_proof",
        "settle_claim",
    }
    methods = []
    for node in contract.body:
        if isinstance(node, ast.FunctionDef) and node.name in names:
            method = copy.deepcopy(node)
            method.decorator_list = []
            methods.append(method)
    harness = ast.ClassDef(
        name="ProductionHarness",
        bases=[],
        keywords=[],
        body=methods,
        decorator_list=[],
    )
    module = ast.fix_missing_locations(ast.Module(body=[harness], type_ignores=[]))
    gl = types.SimpleNamespace(
        message=types.SimpleNamespace(
            sender_address=SenderAddress(BUYER),
        ),
        vm=types.SimpleNamespace(UserError=UserError),
    )
    namespace = {
        "Address": lambda value: value,
        "_Recipient": lambda _address: None,
        "gl": gl,
        "hashlib": hashlib,
        "json": json,
        "typing": typing,
        "u256": int,
    }
    exec(compile(module, str(CONTRACT), "exec"), namespace)
    instance = namespace["ProductionHarness"]()
    instance.balance = 1_000
    instance.pool_count = 1
    instance.claim_count = 0
    instance.total_reserved = 0
    instance.total_paid = 0
    instance.pool_status = FakeMap({0: "OPEN"})
    instance.pool_owner = FakeMap({0: OWNER})
    instance.pool_full_payout = FakeMap({0: 100})
    instance.pool_partial_payout = FakeMap({0: 40})
    instance.pool_available = FakeMap({0: 500})
    instance.pool_reserved = FakeMap({0: 0})
    instance.pool_paid = FakeMap({0: 0})
    for field in (
        "claim_pool",
        "claim_buyer",
        "claim_model",
        "claim_serial_digest",
        "claim_purchase_url",
        "claim_purchase_digest",
        "claim_response_url",
        "claim_response_digest",
        "claim_status",
        "claim_decision",
        "claim_match",
        "claim_severity",
        "claim_reason",
        "claim_reserved",
        "claim_replacement_used",
        "serial_claim_index",
        "purchase_claim_index",
    ):
        setattr(instance, field, FakeMap())
    return instance, gl


class ProductionContractPathTests(unittest.TestCase):
    def test_production_digest_hashes_exact_response_bytes(self):
        contract, _ = load_production_harness()
        body = b"locked recall evidence\r\nwith exact bytes"
        expected = "sha256:" + hashlib.sha256(body).hexdigest()
        self.assertEqual(contract._sha256_digest(body), expected)
        self.assertNotEqual(
            contract._sha256_digest(body.replace(b"exact", b"edited")),
            expected,
        )

    def test_production_file_claim_rejects_serial_and_purchase_reuse(self):
        contract, gl = load_production_harness()
        gl.message.sender_address = SenderAddress(BUYER)
        claim_id = contract.file_claim(0, "Model RV-42", DIGEST_A, PROOF_URL, DIGEST_B)
        self.assertEqual(claim_id, 0)
        self.assertEqual(contract.pool_available[0], 400)
        self.assertEqual(contract.pool_reserved[0], 100)

        with self.assertRaisesRegex(UserError, "SERIAL_ALREADY_CLAIMED"):
            contract.file_claim(0, "Model RV-43", DIGEST_A, PROOF_URL, DIGEST_C)
        with self.assertRaisesRegex(UserError, "PURCHASE_PROOF_ALREADY_USED"):
            contract.file_claim(0, "Model RV-43", DIGEST_C, PROOF_URL, DIGEST_B)

    def test_production_replacement_rejects_reused_purchase_commitment(self):
        contract, gl = load_production_harness()
        gl.message.sender_address = SenderAddress(BUYER)
        claim_id = contract.file_claim(0, "Model RV-42", DIGEST_A, PROOF_URL, DIGEST_B)
        contract.claim_status[claim_id] = "MORE_EVIDENCE"

        with self.assertRaisesRegex(UserError, "PURCHASE_PROOF_ALREADY_USED"):
            contract.replace_purchase_proof(claim_id, PROOF_URL, DIGEST_B)
        self.assertEqual(
            contract.replace_purchase_proof(claim_id, PROOF_URL, DIGEST_C),
            "REPLACEMENT_LOCKED",
        )

    def test_production_settlement_rejects_conflicting_verdict_tuple(self):
        contract, gl = load_production_harness()
        gl.message.sender_address = SenderAddress(BUYER)
        claim_id = contract.file_claim(0, "Model RV-42", DIGEST_A, PROOF_URL, DIGEST_B)
        contract.claim_status[claim_id] = "RULING_READY"
        contract.claim_decision[claim_id] = "FULL"
        contract.claim_match[claim_id] = "NO_MATCH"
        contract.claim_severity[claim_id] = "NOTICE_ONLY"
        before = (
            contract.claim_reserved[claim_id],
            contract.pool_reserved[0],
            contract.pool_available[0],
            contract.total_paid,
        )

        with self.assertRaisesRegex(UserError, "INCONSISTENT_VERDICT"):
            contract.settle_claim(claim_id)
        self.assertEqual(
            before,
            (
                contract.claim_reserved[claim_id],
                contract.pool_reserved[0],
                contract.pool_available[0],
                contract.total_paid,
            ),
        )

    def test_production_settlement_rejects_unrelated_sender(self):
        contract, gl = load_production_harness()
        gl.message.sender_address = SenderAddress(BUYER)
        claim_id = contract.file_claim(0, "Model RV-42", DIGEST_A, PROOF_URL, DIGEST_B)
        contract.claim_status[claim_id] = "RULING_READY"
        contract.claim_decision[claim_id] = "ZERO"
        contract.claim_match[claim_id] = "NO_MATCH"
        contract.claim_severity[claim_id] = "NOTICE_ONLY"
        gl.message.sender_address = SenderAddress(OTHER)

        with self.assertRaisesRegex(UserError, "PARTY_ONLY"):
            contract.settle_claim(claim_id)


if __name__ == "__main__":
    unittest.main()
