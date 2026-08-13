# v0.2.16
# { "Depends": "py-genlayer:1jb45aa8ynh2a9c9xn3b7qqh8sm5q93hwfp7jqmwsfhh8jpz09h6" }
from genlayer import *
import typing
import json
import hashlib


@gl.evm.contract_interface
class _Recipient:
    class View:
        pass

    class Write:
        pass


class RecallVault(gl.Contract):
    pool_count: u256
    claim_count: u256

    pool_owner: TreeMap[u256, str]
    pool_product: TreeMap[u256, str]
    pool_model_rule: TreeMap[u256, str]
    pool_notice_url: TreeMap[u256, str]
    pool_notice_digest: TreeMap[u256, str]
    pool_remedy_url: TreeMap[u256, str]
    pool_remedy_digest: TreeMap[u256, str]
    pool_full_payout: TreeMap[u256, u256]
    pool_partial_payout: TreeMap[u256, u256]
    pool_available: TreeMap[u256, u256]
    pool_reserved: TreeMap[u256, u256]
    pool_paid: TreeMap[u256, u256]
    pool_status: TreeMap[u256, str]

    claim_pool: TreeMap[u256, u256]
    claim_buyer: TreeMap[u256, str]
    claim_model: TreeMap[u256, str]
    claim_serial_digest: TreeMap[u256, str]
    claim_purchase_url: TreeMap[u256, str]
    claim_purchase_digest: TreeMap[u256, str]
    claim_response_url: TreeMap[u256, str]
    claim_response_digest: TreeMap[u256, str]
    claim_status: TreeMap[u256, str]
    claim_decision: TreeMap[u256, str]
    claim_match: TreeMap[u256, str]
    claim_severity: TreeMap[u256, str]
    claim_reason: TreeMap[u256, str]
    claim_reserved: TreeMap[u256, u256]
    claim_replacement_used: TreeMap[u256, u256]
    serial_claim_index: TreeMap[str, u256]
    purchase_claim_index: TreeMap[str, u256]

    total_received: u256
    total_reserved: u256
    total_paid: u256
    total_refunded: u256

    def __init__(self):
        self.pool_count = u256(0)
        self.claim_count = u256(0)
        self.total_received = u256(0)
        self.total_reserved = u256(0)
        self.total_paid = u256(0)
        self.total_refunded = u256(0)

    def _valid_address(self, value: str) -> bool:
        return value.startswith("0x") and len(value) == 42

    def _valid_immutable_url(self, value: str) -> bool:
        lowered = value.lower()
        prefix = ""
        if lowered.startswith("https://arweave.net/"):
            prefix = "https://arweave.net/"
        elif lowered.startswith("https://ipfs.io/ipfs/"):
            prefix = "https://ipfs.io/ipfs/"
        identifier = lowered[len(prefix):]
        return (
            prefix != ""
            and len(value) <= 500
            and len(identifier) >= 32
            and "example" not in identifier
            and "replace" not in identifier
        )

    def _valid_digest(self, value: str) -> bool:
        if not value.startswith("sha256:") or len(value) != 71:
            return False
        digest = value[7:]
        if digest == ("0" * 64):
            return False
        try:
            int(digest, 16)
            return True
        except Exception:
            return False

    def _sha256_digest(self, body: typing.Any) -> str:
        return "sha256:" + hashlib.sha256(body).hexdigest()

    def _parse_verdict(self, result: typing.Any) -> typing.Any:
        if isinstance(result, str):
            try:
                data = json.loads(result)
            except Exception:
                return None
        else:
            data = result
        if not isinstance(data, dict):
            return None
        decision = str(data.get("decision", "MORE_EVIDENCE")).upper()
        model_match = str(data.get("model_match", "UNVERIFIED")).upper()
        severity = str(data.get("severity", "UNVERIFIED")).upper()
        if decision not in ("FULL", "PARTIAL", "ZERO", "MORE_EVIDENCE"):
            return None
        if model_match not in ("MATCH", "NO_MATCH", "UNVERIFIED"):
            return None
        if severity not in ("CRITICAL", "REPAIR", "NOTICE_ONLY", "UNVERIFIED"):
            return None
        if not self._consistent_verdict(decision, model_match, severity):
            return None
        reason = str(data.get("reason", "No evidence-based reason returned."))[:800]
        return (decision, model_match, severity, reason)

    def _consistent_verdict(self, decision: str, model_match: str, severity: str) -> bool:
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

    @gl.public.write.payable
    def open_pool(
        self,
        product: str,
        model_rule: str,
        notice_url: str,
        notice_digest: str,
        full_payout: u256,
        partial_payout: u256,
    ) -> typing.Any:
        owner = gl.message.sender_address.as_hex.lower()
        funding = gl.message.value
        if len(product) < 4 or len(product) > 100:
            raise gl.vm.UserError("INVALID_PRODUCT")
        if len(model_rule) < 8 or len(model_rule) > 180:
            raise gl.vm.UserError("INVALID_MODEL_RULE")
        if not self._valid_immutable_url(notice_url):
            raise gl.vm.UserError("IMMUTABLE_NOTICE_REQUIRED")
        if not self._valid_digest(notice_digest):
            raise gl.vm.UserError("INVALID_NOTICE_DIGEST")
        if funding == u256(0):
            raise gl.vm.UserError("POOL_FUNDING_REQUIRED")
        if partial_payout == u256(0) or full_payout <= partial_payout:
            raise gl.vm.UserError("INVALID_PAYOUT_BANDS")
        if full_payout > funding:
            raise gl.vm.UserError("PAYOUT_EXCEEDS_POOL")

        pool_id = self.pool_count
        self.pool_owner[pool_id] = owner
        self.pool_product[pool_id] = product
        self.pool_model_rule[pool_id] = model_rule
        self.pool_notice_url[pool_id] = notice_url
        self.pool_notice_digest[pool_id] = notice_digest.lower()
        self.pool_remedy_url[pool_id] = ""
        self.pool_remedy_digest[pool_id] = ""
        self.pool_full_payout[pool_id] = full_payout
        self.pool_partial_payout[pool_id] = partial_payout
        self.pool_available[pool_id] = funding
        self.pool_reserved[pool_id] = u256(0)
        self.pool_paid[pool_id] = u256(0)
        self.pool_status[pool_id] = "AWAITING_REMEDY"
        self.total_received = self.total_received + funding
        self.pool_count = pool_id + u256(1)
        return pool_id

    @gl.public.write
    def lock_remedy(self, pool_id: u256, remedy_url: str, remedy_digest: str) -> str:
        if pool_id >= self.pool_count:
            raise gl.vm.UserError("POOL_NOT_FOUND")
        if gl.message.sender_address.as_hex.lower() != self.pool_owner[pool_id]:
            raise gl.vm.UserError("POOL_OWNER_ONLY")
        if self.pool_status[pool_id] != "AWAITING_REMEDY":
            raise gl.vm.UserError("REMEDY_ALREADY_LOCKED")
        if not self._valid_immutable_url(remedy_url):
            raise gl.vm.UserError("IMMUTABLE_REMEDY_REQUIRED")
        if not self._valid_digest(remedy_digest):
            raise gl.vm.UserError("INVALID_REMEDY_DIGEST")
        self.pool_remedy_url[pool_id] = remedy_url
        self.pool_remedy_digest[pool_id] = remedy_digest.lower()
        self.pool_status[pool_id] = "OPEN"
        return "POOL_OPEN"

    @gl.public.write
    def file_claim(
        self,
        pool_id: u256,
        model: str,
        serial_digest: str,
        purchase_url: str,
        purchase_digest: str,
    ) -> typing.Any:
        if pool_id >= self.pool_count:
            raise gl.vm.UserError("POOL_NOT_FOUND")
        if self.pool_status[pool_id] != "OPEN":
            raise gl.vm.UserError("POOL_NOT_OPEN")
        if len(model) < 3 or len(model) > 100:
            raise gl.vm.UserError("INVALID_MODEL")
        if not self._valid_digest(serial_digest):
            raise gl.vm.UserError("INVALID_SERIAL_COMMITMENT")
        if not self._valid_immutable_url(purchase_url):
            raise gl.vm.UserError("IMMUTABLE_PURCHASE_PROOF_REQUIRED")
        if not self._valid_digest(purchase_digest):
            raise gl.vm.UserError("INVALID_PURCHASE_DIGEST")
        serial_commitment = serial_digest.lower()
        purchase_commitment = purchase_digest.lower()
        if self.serial_claim_index.get(serial_commitment, u256(0)) != u256(0):
            raise gl.vm.UserError("SERIAL_ALREADY_CLAIMED")
        if self.purchase_claim_index.get(purchase_commitment, u256(0)) != u256(0):
            raise gl.vm.UserError("PURCHASE_PROOF_ALREADY_USED")
        reserve = self.pool_full_payout[pool_id]
        available = self.pool_available[pool_id]
        if reserve > available:
            raise gl.vm.UserError("POOL_CAPACITY_EXHAUSTED")

        claim_id = self.claim_count
        buyer = gl.message.sender_address.as_hex.lower()
        self.claim_pool[claim_id] = pool_id
        self.claim_buyer[claim_id] = buyer
        self.claim_model[claim_id] = model
        self.claim_serial_digest[claim_id] = serial_commitment
        self.claim_purchase_url[claim_id] = purchase_url
        self.claim_purchase_digest[claim_id] = purchase_commitment
        self.claim_response_url[claim_id] = ""
        self.claim_response_digest[claim_id] = ""
        self.claim_status[claim_id] = "AWAITING_RESPONSE"
        self.claim_decision[claim_id] = "PENDING"
        self.claim_match[claim_id] = "UNVERIFIED"
        self.claim_severity[claim_id] = "UNVERIFIED"
        self.claim_reason[claim_id] = "Purchase proof locked; waiting for pool owner response."
        self.claim_reserved[claim_id] = reserve
        self.claim_replacement_used[claim_id] = u256(0)
        self.pool_available[pool_id] = available - reserve
        self.pool_reserved[pool_id] = self.pool_reserved[pool_id] + reserve
        self.total_reserved = self.total_reserved + reserve
        self.serial_claim_index[serial_commitment] = claim_id + u256(1)
        self.purchase_claim_index[purchase_commitment] = claim_id + u256(1)
        self.claim_count = claim_id + u256(1)
        return claim_id

    @gl.public.write
    def attach_response(self, claim_id: u256, response_url: str, response_digest: str) -> str:
        if claim_id >= self.claim_count:
            raise gl.vm.UserError("CLAIM_NOT_FOUND")
        pool_id = self.claim_pool[claim_id]
        if gl.message.sender_address.as_hex.lower() != self.pool_owner[pool_id]:
            raise gl.vm.UserError("POOL_OWNER_ONLY")
        if self.claim_status[claim_id] != "AWAITING_RESPONSE":
            raise gl.vm.UserError("RESPONSE_WINDOW_CLOSED")
        if not self._valid_immutable_url(response_url):
            raise gl.vm.UserError("IMMUTABLE_RESPONSE_REQUIRED")
        if not self._valid_digest(response_digest):
            raise gl.vm.UserError("INVALID_RESPONSE_DIGEST")
        self.claim_response_url[claim_id] = response_url
        self.claim_response_digest[claim_id] = response_digest.lower()
        self.claim_status[claim_id] = "READY_FOR_REVIEW"
        self.claim_reason[claim_id] = "Bilateral evidence is locked and ready for review."
        return "CLAIM_READY"

    @gl.public.write
    def replace_purchase_proof(
        self,
        claim_id: u256,
        purchase_url: str,
        purchase_digest: str,
    ) -> str:
        if claim_id >= self.claim_count:
            raise gl.vm.UserError("CLAIM_NOT_FOUND")
        if gl.message.sender_address.as_hex.lower() != self.claim_buyer[claim_id]:
            raise gl.vm.UserError("BUYER_ONLY")
        if self.claim_status[claim_id] != "MORE_EVIDENCE":
            raise gl.vm.UserError("REPLACEMENT_NOT_AVAILABLE")
        if self.claim_replacement_used[claim_id] != u256(0):
            raise gl.vm.UserError("REPLACEMENT_ALREADY_USED")
        if not self._valid_immutable_url(purchase_url):
            raise gl.vm.UserError("IMMUTABLE_PURCHASE_PROOF_REQUIRED")
        if not self._valid_digest(purchase_digest):
            raise gl.vm.UserError("INVALID_PURCHASE_DIGEST")
        purchase_commitment = purchase_digest.lower()
        if self.purchase_claim_index.get(purchase_commitment, u256(0)) != u256(0):
            raise gl.vm.UserError("PURCHASE_PROOF_ALREADY_USED")
        self.claim_purchase_url[claim_id] = purchase_url
        self.claim_purchase_digest[claim_id] = purchase_commitment
        self.purchase_claim_index[purchase_commitment] = claim_id + u256(1)
        self.claim_replacement_used[claim_id] = u256(1)
        self.claim_status[claim_id] = "READY_FOR_REVIEW"
        self.claim_reason[claim_id] = "One replacement proof locked; review may resume."
        return "REPLACEMENT_LOCKED"

    @gl.public.write
    def cancel_claim(self, claim_id: u256) -> str:
        if claim_id >= self.claim_count:
            raise gl.vm.UserError("CLAIM_NOT_FOUND")
        if gl.message.sender_address.as_hex.lower() != self.claim_buyer[claim_id]:
            raise gl.vm.UserError("BUYER_ONLY")
        status = self.claim_status[claim_id]
        if status != "AWAITING_RESPONSE" and status != "MORE_EVIDENCE":
            raise gl.vm.UserError("CLAIM_CANNOT_BE_CANCELLED")
        pool_id = self.claim_pool[claim_id]
        reserved = self.claim_reserved[claim_id]
        if reserved == u256(0) or reserved > self.pool_reserved[pool_id]:
            raise gl.vm.UserError("RESERVE_INVARIANT_BROKEN")
        self.claim_reserved[claim_id] = u256(0)
        self.pool_reserved[pool_id] = self.pool_reserved[pool_id] - reserved
        self.pool_available[pool_id] = self.pool_available[pool_id] + reserved
        self.total_reserved = self.total_reserved - reserved
        self.claim_status[claim_id] = "CANCELLED"
        self.claim_decision[claim_id] = "CANCELLED"
        self.claim_reason[claim_id] = "Buyer cancelled before a final ruling; reserve returned to the pool."
        return "CLAIM_CANCELLED"

    @gl.public.write
    def review_claim(self, claim_id: u256) -> str:
        if claim_id >= self.claim_count:
            raise gl.vm.UserError("CLAIM_NOT_FOUND")
        if self.claim_status[claim_id] != "READY_FOR_REVIEW":
            raise gl.vm.UserError("CLAIM_NOT_READY")
        pool_id = self.claim_pool[claim_id]
        product = self.pool_product[pool_id]
        model_rule = self.pool_model_rule[pool_id]
        notice_url = self.pool_notice_url[pool_id]
        notice_digest = self.pool_notice_digest[pool_id]
        remedy_url = self.pool_remedy_url[pool_id]
        remedy_digest = self.pool_remedy_digest[pool_id]
        model = self.claim_model[claim_id]
        serial_digest = self.claim_serial_digest[claim_id]
        purchase_url = self.claim_purchase_url[claim_id]
        purchase_digest = self.claim_purchase_digest[claim_id]
        response_url = self.claim_response_url[claim_id]
        response_digest = self.claim_response_digest[claim_id]

        def evaluate() -> str:
            def render_source(url: str, label: str, expected_digest: str) -> str:
                try:
                    response = gl.nondet.web.get(url)
                    body = response.body
                    content = body.decode("utf-8")
                    if len(content) < 80:
                        return label + "_UNAVAILABLE"
                    actual_digest = self._sha256_digest(body)
                    if actual_digest.lower() != expected_digest.lower():
                        return label + "_DIGEST_MISMATCH actual=" + actual_digest
                    return label + "_VERIFIED_DIGEST=" + actual_digest + "\n" + content[:2200]
                except Exception:
                    return label + "_UNAVAILABLE"

            notice = render_source(notice_url, "NOTICE", notice_digest)
            remedy = render_source(remedy_url, "REMEDY", remedy_digest)
            purchase = render_source(purchase_url, "PURCHASE", purchase_digest)
            response = render_source(response_url, "RESPONSE", response_digest)
            sources = notice + remedy + purchase + response
            if "_DIGEST_MISMATCH" in sources or "_UNAVAILABLE" in sources:
                return json.dumps({
                    "decision": "MORE_EVIDENCE",
                    "model_match": "UNVERIFIED",
                    "reason": "At least one fetched source was unavailable or failed its committed SHA-256 digest check.",
                    "severity": "UNVERIFIED",
                }, sort_keys=True, separators=(",", ":"))
            prompt = f"""You are the independent GenLayer product-recall jury.
Real escrowed GEN depends on this ruling. Do not infer missing identifiers.

PRODUCT: {product}
LOCKED MODEL/BATCH RULE: {model_rule}
BUYER MODEL/BATCH: {model}
SERIAL COMMITMENT: {serial_digest}
NOTICE DIGEST: {notice_digest}
REMEDY DIGEST: {remedy_digest}
PURCHASE DIGEST: {purchase_digest}
MANUFACTURER RESPONSE DIGEST: {response_digest}

OFFICIAL RECALL NOTICE
{notice}

LOCKED REMEDY TERMS
{remedy}

BUYER PURCHASE PROOF
{purchase}

MANUFACTURER RESPONSE
{response}

Decide whether the buyer's model or batch is covered by the locked official recall,
the proof belongs to the claimant, and the remedy severity supports a fixed band.
Choose FULL only for a critical stop-use/refund remedy with a verified match.
Choose PARTIAL for a verified repair/replacement remedy.
Choose ZERO only for a clear model/batch mismatch or ineligible notice-only event.
Choose MORE_EVIDENCE if identity is ambiguous or the verified sources materially
conflict. Every source below has already passed its committed SHA-256 digest check.
Do not invent serial numbers or payout amounts.

Respond with ONLY:
{{"decision":"FULL|PARTIAL|ZERO|MORE_EVIDENCE","model_match":"MATCH|NO_MATCH|UNVERIFIED","severity":"CRITICAL|REPAIR|NOTICE_ONLY|UNVERIFIED","reason":"source-grounded reason under 650 chars"}}"""
            return gl.nondet.exec_prompt(prompt)

        principle = """Compare the substantive economic outcome, not exact wording.
Outputs are equivalent only when they choose the same FULL, PARTIAL, ZERO, or
MORE_EVIDENCE band and agree on model-match eligibility and remedy severity.
A paying and non-paying result are never equivalent. Reason wording may differ."""
        parsed = self._parse_verdict(
            gl.eq_principle.prompt_comparative(evaluate, principle)
        )
        if parsed is None:
            if self.claim_replacement_used[claim_id] == u256(0):
                self.claim_status[claim_id] = "MORE_EVIDENCE"
                self.claim_decision[claim_id] = "MORE_EVIDENCE"
                self.claim_reason[claim_id] = "Validator output could not be safely interpreted."
                return "MORE_EVIDENCE"
            reserved = self.claim_reserved[claim_id]
            self.claim_reserved[claim_id] = u256(0)
            self.pool_reserved[pool_id] = self.pool_reserved[pool_id] - reserved
            self.pool_available[pool_id] = self.pool_available[pool_id] + reserved
            self.total_reserved = self.total_reserved - reserved
            self.claim_status[claim_id] = "EVIDENCE_EXHAUSTED"
            self.claim_decision[claim_id] = "MORE_EVIDENCE"
            self.claim_reason[claim_id] = "Replacement evidence remained inconclusive; reserve returned to the pool."
            return "EVIDENCE_EXHAUSTED"
        decision, model_match, severity, reason = parsed
        self.claim_decision[claim_id] = decision
        self.claim_match[claim_id] = model_match
        self.claim_severity[claim_id] = severity
        self.claim_reason[claim_id] = reason
        if decision == "MORE_EVIDENCE":
            if self.claim_replacement_used[claim_id] == u256(0):
                self.claim_status[claim_id] = "MORE_EVIDENCE"
            else:
                reserved = self.claim_reserved[claim_id]
                self.claim_reserved[claim_id] = u256(0)
                self.pool_reserved[pool_id] = self.pool_reserved[pool_id] - reserved
                self.pool_available[pool_id] = self.pool_available[pool_id] + reserved
                self.total_reserved = self.total_reserved - reserved
                self.claim_status[claim_id] = "EVIDENCE_EXHAUSTED"
                self.claim_reason[claim_id] = "Replacement evidence remained inconclusive; reserve returned to the pool."
        else:
            self.claim_status[claim_id] = "RULING_READY"
        return self.claim_status[claim_id]

    @gl.public.write
    def settle_claim(self, claim_id: u256) -> str:
        if claim_id >= self.claim_count:
            raise gl.vm.UserError("CLAIM_NOT_FOUND")
        if self.claim_status[claim_id] != "RULING_READY":
            raise gl.vm.UserError("RULING_NOT_READY")
        pool_id = self.claim_pool[claim_id]
        sender = gl.message.sender_address.as_hex.lower()
        if sender != self.claim_buyer[claim_id] and sender != self.pool_owner[pool_id]:
            raise gl.vm.UserError("PARTY_ONLY")
        reserved = self.claim_reserved[claim_id]
        if reserved == u256(0) or reserved > self.pool_reserved[pool_id]:
            raise gl.vm.UserError("RESERVE_INVARIANT_BROKEN")

        decision = self.claim_decision[claim_id]
        if not self._consistent_verdict(
            decision,
            self.claim_match[claim_id],
            self.claim_severity[claim_id],
        ):
            raise gl.vm.UserError("INCONSISTENT_VERDICT")
        payout = u256(0)
        terminal = ""
        if decision == "FULL":
            payout = self.pool_full_payout[pool_id]
            terminal = "PAID_FULL"
        elif decision == "PARTIAL":
            payout = self.pool_partial_payout[pool_id]
            terminal = "PAID_PARTIAL"
        elif decision == "ZERO":
            payout = u256(0)
            terminal = "REJECTED"
        else:
            raise gl.vm.UserError("INVALID_SETTLEMENT_DECISION")
        if payout > reserved or payout > self.balance:
            raise gl.vm.UserError("PAYOUT_INVARIANT_BROKEN")

        remainder = reserved - payout
        self.claim_reserved[claim_id] = u256(0)
        self.pool_reserved[pool_id] = self.pool_reserved[pool_id] - reserved
        self.pool_available[pool_id] = self.pool_available[pool_id] + remainder
        self.pool_paid[pool_id] = self.pool_paid[pool_id] + payout
        self.total_reserved = self.total_reserved - reserved
        self.total_paid = self.total_paid + payout
        self.claim_status[claim_id] = terminal
        if payout > u256(0):
            _Recipient(Address(self.claim_buyer[claim_id])).emit_transfer(value=payout)
        return terminal

    @gl.public.write
    def close_pool(self, pool_id: u256) -> str:
        if pool_id >= self.pool_count:
            raise gl.vm.UserError("POOL_NOT_FOUND")
        owner = self.pool_owner[pool_id]
        if gl.message.sender_address.as_hex.lower() != owner:
            raise gl.vm.UserError("POOL_OWNER_ONLY")
        if self.pool_status[pool_id] != "OPEN":
            raise gl.vm.UserError("POOL_NOT_OPEN")
        if self.pool_reserved[pool_id] != u256(0):
            raise gl.vm.UserError("ACTIVE_CLAIMS_EXIST")
        refund = self.pool_available[pool_id]
        if refund == u256(0) or refund > self.balance:
            raise gl.vm.UserError("NO_REFUND_AVAILABLE")
        self.pool_available[pool_id] = u256(0)
        self.pool_status[pool_id] = "CLOSED"
        self.total_refunded = self.total_refunded + refund
        _Recipient(Address(owner)).emit_transfer(value=refund)
        return "POOL_CLOSED"

    @gl.public.view
    def get_pool(self, pool_id: u256) -> str:
        if pool_id >= self.pool_count:
            return "{}"
        data = {
            "id": str(pool_id),
            "owner": self.pool_owner[pool_id],
            "product": self.pool_product[pool_id],
            "model_rule": self.pool_model_rule[pool_id],
            "notice_url": self.pool_notice_url[pool_id],
            "remedy_url": self.pool_remedy_url[pool_id],
            "full_payout": str(self.pool_full_payout[pool_id]),
            "partial_payout": str(self.pool_partial_payout[pool_id]),
            "available": str(self.pool_available[pool_id]),
            "reserved": str(self.pool_reserved[pool_id]),
            "paid": str(self.pool_paid[pool_id]),
            "status": self.pool_status[pool_id],
        }
        return json.dumps(data, sort_keys=True, separators=(",", ":"))

    @gl.public.view
    def get_claim(self, claim_id: u256) -> str:
        if claim_id >= self.claim_count:
            return "{}"
        data = {
            "id": str(claim_id),
            "pool_id": str(self.claim_pool[claim_id]),
            "buyer": self.claim_buyer[claim_id],
            "model": self.claim_model[claim_id],
            "serial_digest": self.claim_serial_digest[claim_id],
            "purchase_url": self.claim_purchase_url[claim_id],
            "response_url": self.claim_response_url[claim_id],
            "status": self.claim_status[claim_id],
            "decision": self.claim_decision[claim_id],
            "model_match": self.claim_match[claim_id],
            "severity": self.claim_severity[claim_id],
            "reason": self.claim_reason[claim_id],
            "reserved": str(self.claim_reserved[claim_id]),
            "replacement_used": str(self.claim_replacement_used[claim_id]),
        }
        return json.dumps(data, sort_keys=True, separators=(",", ":"))

    @gl.public.view
    def get_state(self) -> str:
        data = {
            "claim_count": str(self.claim_count),
            "pool_count": str(self.pool_count),
            "total_paid": str(self.total_paid),
            "total_received": str(self.total_received),
            "total_refunded": str(self.total_refunded),
            "total_reserved": str(self.total_reserved),
        }
        return json.dumps(data, sort_keys=True, separators=(",", ":"))
