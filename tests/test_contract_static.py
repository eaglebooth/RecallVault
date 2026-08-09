import ast
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
CONTRACT = ROOT / "contracts" / "RecallVault.py"
SOURCE = CONTRACT.read_text(encoding="utf-8")
TREE = ast.parse(SOURCE)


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

    def test_economic_and_permission_guards(self):
        for marker in [
            'raise gl.vm.UserError("POOL_OWNER_ONLY")',
            'raise gl.vm.UserError("BUYER_ONLY")',
            'raise gl.vm.UserError("PARTY_ONLY")',
            'raise gl.vm.UserError("RULING_NOT_READY")',
            'raise gl.vm.UserError("RESERVE_INVARIANT_BROKEN")',
            'raise gl.vm.UserError("ACTIVE_CLAIMS_EXIST")',
            'raise gl.vm.UserError("CLAIM_CANNOT_BE_CANCELLED")',
            "gl.message.sender_address.as_hex.lower()",
            "https://arweave.net/",
            "https://ipfs.io/ipfs/",
        ]:
            self.assertIn(marker, SOURCE)

    def test_recovery_paths_release_reserved_value(self):
        self.assertIn("def cancel_claim", SOURCE)
        self.assertIn('self.claim_status[claim_id] = "EVIDENCE_EXHAUSTED"', SOURCE)
        self.assertGreaterEqual(SOURCE.count("self.pool_available[pool_id] = self.pool_available[pool_id] + reserved"), 3)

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
