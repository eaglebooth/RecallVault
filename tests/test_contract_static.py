import ast
import json
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
CONTRACT = ROOT / "contracts" / "RecallVault.py"
SOURCE = CONTRACT.read_text(encoding="utf-8")
TREE = ast.parse(SOURCE)


def load_contract_verdict_methods():
    contract = next(
        node for node in TREE.body
        if isinstance(node, ast.ClassDef) and node.name == "RecallVault"
    )
    methods = [
        node for node in contract.body
        if isinstance(node, ast.FunctionDef)
        and node.name in ("_parse_verdict", "_consistent_verdict")
    ]
    test_class = ast.ClassDef(
        name="VerdictHarness",
        bases=[],
        keywords=[],
        body=methods,
        decorator_list=[],
    )
    module = ast.fix_missing_locations(ast.Module(body=[test_class], type_ignores=[]))
    namespace = {"json": json, "typing": __import__("typing")}
    exec(compile(module, str(CONTRACT), "exec"), namespace)
    return namespace["VerdictHarness"]()


class ContractStaticTests(unittest.TestCase):
    def test_runner_header_and_syntax(self):
        self.assertEqual(
            SOURCE.splitlines()[:3],
            [
                "# v0.2.16",
                '# { "Depends": "py-genlayer:1jb45aa8ynh2a9c9xn3b7qqh8sm5q93hwfp7jqmwsfhh8jpz09h6" }',
                "from genlayer import *",
            ],
        )

    def test_semantic_consensus_and_value_flow(self):
        self.assertIn("gl.eq_principle.prompt_comparative", SOURCE)
        self.assertNotIn("gl.eq_principle.strict_eq", SOURCE)
        self.assertIn("@gl.public.write.payable", SOURCE)
        self.assertIn("emit_transfer(value=payout)", SOURCE)
        self.assertIn("emit_transfer(value=refund)", SOURCE)
        self.assertIn("hashlib.sha256", SOURCE)
        self.assertIn("gl.nondet.web.get", SOURCE)
        self.assertNotIn("gl.nondet.web.render", SOURCE)

    def test_economic_and_permission_guards(self):
        for marker in [
            'raise gl.vm.UserError("POOL_OWNER_ONLY")',
            'raise gl.vm.UserError("BUYER_ONLY")',
            'raise gl.vm.UserError("PARTY_ONLY")',
            'raise gl.vm.UserError("RULING_NOT_READY")',
            'raise gl.vm.UserError("RESERVE_INVARIANT_BROKEN")',
            'raise gl.vm.UserError("ACTIVE_CLAIMS_EXIST")',
            'raise gl.vm.UserError("CLAIM_CANNOT_BE_CANCELLED")',
            'raise gl.vm.UserError("SERIAL_ALREADY_CLAIMED")',
            'raise gl.vm.UserError("PURCHASE_PROOF_ALREADY_USED")',
            'raise gl.vm.UserError("INCONSISTENT_VERDICT")',
            "gl.message.sender_address.as_hex.lower()",
            "https://arweave.net/",
            "https://ipfs.io/ipfs/",
        ]:
            self.assertIn(marker, SOURCE)

    def test_recovery_paths_release_reserved_value(self):
        self.assertIn("def cancel_claim", SOURCE)
        self.assertIn('self.claim_status[claim_id] = "EVIDENCE_EXHAUSTED"', SOURCE)
        self.assertGreaterEqual(SOURCE.count("self.pool_available[pool_id] = self.pool_available[pool_id] + reserved"), 3)

    def test_value_bearing_evidence_is_bound_to_content_and_unique_claims(self):
        for marker in [
            "serial_claim_index: TreeMap[str, u256]",
            "purchase_claim_index: TreeMap[str, u256]",
            "self.serial_claim_index.get(serial_commitment, u256(0))",
            "self.purchase_claim_index.get(purchase_commitment, u256(0))",
            "self.serial_claim_index[serial_commitment] = claim_id + u256(1)",
            "self.purchase_claim_index[purchase_commitment] = claim_id + u256(1)",
            'if "_DIGEST_MISMATCH" in sources or "_UNAVAILABLE" in sources:',
            "def _consistent_verdict",
            "if not self._consistent_verdict",
        ]:
            self.assertIn(marker, SOURCE)

        self.assertNotIn("self.serial_claim_index[serial_commitment] !=", SOURCE)
        self.assertNotIn("self.purchase_claim_index[purchase_commitment] !=", SOURCE)

    def test_production_verdict_parser_rejects_conflicting_payout_bands(self):
        harness = load_contract_verdict_methods()
        accepted = [
            ("FULL", "MATCH", "CRITICAL"),
            ("PARTIAL", "MATCH", "REPAIR"),
            ("ZERO", "NO_MATCH", "CRITICAL"),
            ("ZERO", "MATCH", "NOTICE_ONLY"),
            ("MORE_EVIDENCE", "UNVERIFIED", "UNVERIFIED"),
        ]
        rejected = [
            ("FULL", "NO_MATCH", "CRITICAL"),
            ("FULL", "MATCH", "REPAIR"),
            ("PARTIAL", "MATCH", "CRITICAL"),
            ("ZERO", "MATCH", "REPAIR"),
            ("MORE_EVIDENCE", "MATCH", "CRITICAL"),
        ]
        for decision, model_match, severity in accepted:
            result = harness._parse_verdict({
                "decision": decision,
                "model_match": model_match,
                "severity": severity,
                "reason": "Bound evidence supports this result.",
            })
            self.assertIsNotNone(result, (decision, model_match, severity))
        for decision, model_match, severity in rejected:
            result = harness._parse_verdict({
                "decision": decision,
                "model_match": model_match,
                "severity": severity,
                "reason": "This contradictory result must not settle.",
            })
            self.assertIsNone(result, (decision, model_match, severity))

    def test_no_unbounded_history_scan_or_fake_runtime(self):
        for marker in ["range(self.pool_count", "range(self.claim_count", "while True", "mockContract", "testnetAsimov"]:
            self.assertNotIn(marker, SOURCE)

    def test_public_methods_stay_small(self):
        for node in ast.walk(TREE):
            if isinstance(node, ast.FunctionDef) and any(
                isinstance(item, ast.Attribute) and item.attr in ("write", "view", "payable")
                for item in node.decorator_list
            ):
                self.assertLessEqual(len(node.args.args) - 1, 6, node.name)


if __name__ == "__main__":
    unittest.main()
