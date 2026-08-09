import { createAccount, createClient } from "genlayer-js";
import { studionet } from "genlayer-js/chains";
import { TransactionStatus } from "genlayer-js/types";

const required = (name) => {
  const value = process.env[name];
  if (!value) throw new Error(`Missing ${name}`);
  return value;
};

const accountFrom = (name) => {
  const value = required(name);
  return createAccount(value.startsWith("0x") ? value : `0x${value}`);
};

const address = required("CONTRACT_ADDRESS");
const owner = accountFrom("OWNER_PRIVATE_KEY");
const buyer = accountFrom("BUYER_PRIVATE_KEY");
const ownerClient = createClient({ chain: studionet, account: owner });
const buyerClient = createClient({ chain: studionet, account: buyer });
const immutableUrl = "https://arweave.net/mHBBeFsHoL648YQoMO2voeqsnlaePoYFzLFZk3OBe98";
const digest = "sha256:4c6f5081c24a9f90a09a44d155cb13ce46af6eeb59be24937dabb647a45b7d49";

const readJson = async (client, functionName, args = []) =>
  JSON.parse(await client.readContract({ address, functionName, args }));

const assert = (condition, message, details) => {
  if (!condition) throw new Error(`${message}\n${JSON.stringify(details, null, 2)}`);
};

const write = async (client, functionName, args = [], value = 0n) => {
  const hash = await client.writeContract({ address, functionName, args, value });
  const receipt = await client.waitForTransactionReceipt({
    hash,
    status: TransactionStatus.ACCEPTED,
    interval: 2000,
    retries: 180,
    fullTransaction: false,
  });
  const transaction = await client.getTransaction({ hash });
  const execution = transaction.txExecutionResultName || receipt.txExecutionResultName || "NOT_EXPOSED";
  if (execution && !["SUCCESS", "SUCCEEDED", "ACCEPTED", "NOT_EXPOSED"].includes(execution)) {
    throw new Error(`${functionName} execution returned ${execution}: ${hash}`);
  }
  return { hash, status: transaction.statusName || receipt.statusName, execution };
};

const print = (value) => process.stdout.write(`${JSON.stringify(value, null, 2)}\n`);
const initial = await readJson(ownerClient, "get_state");
const poolId = BigInt(initial.pool_count);
const claimId = BigInt(initial.claim_count);

const openedTx = await write(ownerClient, "open_pool", [
  "RecallVault live custody test",
  "All units from the public test batch are eligible",
  immutableUrl,
  digest,
  5n,
  2n,
], 10n);
const opened = await readJson(ownerClient, "get_pool", [poolId]);
assert(opened.owner === owner.address.toLowerCase(), "Pool owner was not bound to the sender", opened);
assert(opened.available === "10" && opened.status === "AWAITING_REMEDY", "Pool funding was not held", opened);
print({ step: "open_pool", transaction: openedTx, pool: opened });

const remedyTx = await write(ownerClient, "lock_remedy", [poolId, immutableUrl, digest]);
const ready = await readJson(ownerClient, "get_pool", [poolId]);
assert(ready.status === "OPEN", "Remedy did not open the pool", ready);
print({ step: "lock_remedy", transaction: remedyTx, pool: ready });

const claimTx = await write(buyerClient, "file_claim", [
  poolId,
  "Public test batch unit",
  digest,
  immutableUrl,
  digest,
]);
const claimed = await readJson(ownerClient, "get_claim", [claimId]);
const reservedPool = await readJson(ownerClient, "get_pool", [poolId]);
assert(claimed.buyer === buyer.address.toLowerCase(), "Buyer was not bound to the sender", claimed);
assert(claimed.status === "AWAITING_RESPONSE" && claimed.reserved === "5", "Claim reserve was not created", claimed);
assert(reservedPool.available === "5" && reservedPool.reserved === "5", "Pool reserve accounting is wrong", reservedPool);
print({ step: "file_claim", transaction: claimTx, claim: claimed, pool: reservedPool });

const cancelTx = await write(buyerClient, "cancel_claim", [claimId]);
const cancelled = await readJson(ownerClient, "get_claim", [claimId]);
const restoredPool = await readJson(ownerClient, "get_pool", [poolId]);
assert(cancelled.status === "CANCELLED" && cancelled.reserved === "0", "Claim cancellation did not clear reserve", cancelled);
assert(restoredPool.available === "10" && restoredPool.reserved === "0", "Pool funds were not restored", restoredPool);
print({ step: "cancel_claim", transaction: cancelTx, claim: cancelled, pool: restoredPool });

const closeTx = await write(ownerClient, "close_pool", [poolId]);
const closed = await readJson(ownerClient, "get_pool", [poolId]);
const finalState = await readJson(ownerClient, "get_state");
assert(closed.status === "CLOSED" && closed.available === "0", "Pool did not close and release custody", closed);
assert(finalState.total_reserved === "0", "Global reserve was not cleared", finalState);
print({
  step: "close_pool",
  transaction: closeTx,
  pool: closed,
  finalState,
  owner: owner.address,
  buyer: buyer.address,
  poolId: poolId.toString(),
  claimId: claimId.toString(),
  lifecycleVerified: true,
});
