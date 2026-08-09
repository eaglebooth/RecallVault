import { createAccount, createClient } from "genlayer-js";
import { studionet } from "genlayer-js/chains";
import { TransactionStatus } from "genlayer-js/types";

const required = (name) => {
  const value = process.env[name];
  if (!value) throw new Error(`Missing ${name}`);
  return value;
};

const accountFrom = (name) => {
  const key = required(name);
  return createAccount(key.startsWith("0x") ? key : `0x${key}`);
};

const address = required("CONTRACT_ADDRESS");
const owner = accountFrom("OWNER_PRIVATE_KEY");
const buyer = accountFrom("BUYER_PRIVATE_KEY");
const ownerClient = createClient({ chain: studionet, account: owner });
const buyerClient = createClient({ chain: studionet, account: buyer });
const evidenceUrl = "https://arweave.net/mHBBeFsHoL648YQoMO2voeqsnlaePoYFzLFZk3OBe98";
const digest = "sha256:4c6f5081c24a9f90a09a44d155cb13ce46af6eeb59be24937dabb647a45b7d49";

const read = async (client, functionName, args = []) =>
  JSON.parse(await client.readContract({ address, functionName, args }));

const write = async (client, functionName, args = [], value = 0n) => {
  const hash = await client.writeContract({ address, functionName, args, value });
  await client.waitForTransactionReceipt({
    hash,
    status: TransactionStatus.ACCEPTED,
    interval: 3000,
    retries: functionName === "review_claim" ? 300 : 180,
    fullTransaction: false,
  });
  await new Promise((resolve) => setTimeout(resolve, 2500));
  return hash;
};

const initial = await read(ownerClient, "get_state");
const poolId = BigInt(initial.pool_count);
const claimId = BigInt(initial.claim_count);
const transactions = {};

transactions.open = await write(ownerClient, "open_pool", [
  "RecallVault semantic jury test",
  "Only the exact locked model and batch shown by bilateral evidence is eligible",
  evidenceUrl,
  digest,
  5n,
  2n,
], 10n);
transactions.remedy = await write(ownerClient, "lock_remedy", [poolId, evidenceUrl, digest]);
transactions.claim = await write(buyerClient, "file_claim", [
  poolId,
  "Exact model requires source verification",
  digest,
  evidenceUrl,
  digest,
]);
transactions.response = await write(ownerClient, "attach_response", [claimId, evidenceUrl, digest]);
transactions.review = await write(buyerClient, "review_claim", [claimId]);

let claim = await read(ownerClient, "get_claim", [claimId]);
if (claim.status === "RULING_READY") {
  transactions.settle = await write(buyerClient, "settle_claim", [claimId]);
} else if (claim.status === "MORE_EVIDENCE") {
  transactions.cancel = await write(buyerClient, "cancel_claim", [claimId]);
} else if (claim.status !== "EVIDENCE_EXHAUSTED") {
  throw new Error(`Unexpected post-review status: ${claim.status}`);
}

claim = await read(ownerClient, "get_claim", [claimId]);
let pool = await read(ownerClient, "get_pool", [poolId]);
if (pool.reserved !== "0") throw new Error(`Reserve remains locked: ${pool.reserved}`);
if (pool.status === "OPEN" && pool.available !== "0") {
  transactions.close = await write(ownerClient, "close_pool", [poolId]);
}

pool = await read(ownerClient, "get_pool", [poolId]);
const state = await read(ownerClient, "get_state");
console.log(JSON.stringify({
  lifecycleVerified: true,
  owner: owner.address,
  buyer: buyer.address,
  poolId: poolId.toString(),
  claimId: claimId.toString(),
  transactions,
  verdict: {
    status: claim.status,
    decision: claim.decision,
    modelMatch: claim.model_match,
    severity: claim.severity,
    reason: claim.reason,
  },
  pool: { status: pool.status, available: pool.available, reserved: pool.reserved, paid: pool.paid },
  state,
}, null, 2));
