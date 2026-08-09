import { createHash } from "node:crypto";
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

const evidence = {
  notice: {
    url: "https://arweave.net/z4LUVfc8kUCigvV_Gc-iXekWdwbOxu4NOclEwuz2-YE",
    digest: "sha256:3efe38f84999785a6e377d03165658674ff14165ab109b7a84f9dbc464c6477f",
  },
  remedy: {
    url: "https://arweave.net/fSukBpWLRDRMEesNSdrhE51cHEtEwnrRH3sUDKrMZWk",
    digest: "sha256:560d0d6436a6f85d9bf91eb8b204cb8db29707a5d464a9b1b981b40578d1aca3",
  },
  purchase: {
    url: "https://arweave.net/tLvGdpGq9KJilj7NWAfiSEJnEWbH9TpuveRIwiGTEdY",
    digest: "sha256:e6f80458b8d40ba680ad87d27abbc23dd1d36106240b8c749ba2a606f5bbacb5",
  },
  response: {
    url: "https://arweave.net/EOrW1khtJaqKy4MDn6HKgxrpxWGNh39nFwLkmuDzqRE",
    digest: "sha256:4b93626dae47456bd01f60412589732fa1ffd8327c223975b96613593c047435",
  },
};

const verifyEvidence = async () => {
  for (const [name, source] of Object.entries(evidence)) {
    const response = await fetch(source.url);
    if (!response.ok) {
      throw new Error(`${name} evidence is not public yet: HTTP ${response.status}`);
    }
    const body = Buffer.from(await response.arrayBuffer());
    const digest = `sha256:${createHash("sha256").update(body).digest("hex")}`;
    if (digest !== source.digest) {
      throw new Error(`${name} evidence digest mismatch: ${digest}`);
    }
  }
};

const read = async (client, functionName, args = []) =>
  JSON.parse(await client.readContract({ address, functionName, args }));

const write = async (client, functionName, args = [], value = 0n) => {
  const hash = await client.writeContract({ address, functionName, args, value });
  await client.waitForTransactionReceipt({
    hash,
    status: TransactionStatus.ACCEPTED,
    interval: 10000,
    retries: functionName === "review_claim" ? 120 : 45,
    fullTransaction: false,
  });
  await new Promise((resolve) => setTimeout(resolve, 5000));
  return hash;
};

await verifyEvidence();

const initial = await read(ownerClient, "get_state");
const poolId = BigInt(initial.pool_count);
const claimId = BigInt(initial.claim_count);
const initialPaid = BigInt(initial.total_paid);
const serialDigest = `sha256:${createHash("sha256")
  .update("RV-HHM220-202604A-00017")
  .digest("hex")}`;
const transactions = {};

transactions.open = await write(
  ownerClient,
  "open_pool",
  [
    "Aster HomeHeat Mini portable space heater",
    "Only model HHM-220 from manufacturing batch 2026-04-A is covered",
    evidence.notice.url,
    evidence.notice.digest,
    5n,
    2n,
  ],
  10n,
);
transactions.remedy = await write(ownerClient, "lock_remedy", [
  poolId,
  evidence.remedy.url,
  evidence.remedy.digest,
]);
transactions.claim = await write(buyerClient, "file_claim", [
  poolId,
  "Aster HomeHeat Mini model HHM-220 batch 2026-04-A",
  serialDigest,
  evidence.purchase.url,
  evidence.purchase.digest,
]);
transactions.response = await write(ownerClient, "attach_response", [
  claimId,
  evidence.response.url,
  evidence.response.digest,
]);
transactions.review = await write(buyerClient, "review_claim", [claimId]);

let claim = await read(ownerClient, "get_claim", [claimId]);
if (claim.status !== "RULING_READY") {
  throw new Error(
    `Positive evidence did not reach settlement: ${claim.status} / ${claim.decision} / ${claim.reason}`,
  );
}
if (claim.decision !== "FULL" && claim.decision !== "PARTIAL") {
  throw new Error(`Expected a paying decision, received ${claim.decision}`);
}

transactions.settle = await write(buyerClient, "settle_claim", [claimId]);
claim = await read(ownerClient, "get_claim", [claimId]);
let pool = await read(ownerClient, "get_pool", [poolId]);
const afterSettlement = await read(ownerClient, "get_state");

if (BigInt(afterSettlement.total_paid) <= initialPaid) {
  throw new Error("Settlement did not increase total_paid");
}
if (BigInt(pool.paid) <= 0n || pool.reserved !== "0") {
  throw new Error(`Pool payout invariant failed: ${JSON.stringify(pool)}`);
}

if (pool.status === "OPEN" && pool.available !== "0") {
  transactions.close = await write(ownerClient, "close_pool", [poolId]);
  pool = await read(ownerClient, "get_pool", [poolId]);
}

console.log(
  JSON.stringify(
    {
      positivePayoutVerified: true,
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
      pool: {
        status: pool.status,
        available: pool.available,
        reserved: pool.reserved,
        paid: pool.paid,
      },
      state: await read(ownerClient, "get_state"),
    },
    null,
    2,
  ),
);
