# RecallVault

RecallVault is a GenLayer-native product recall compensation pool. Manufacturers lock real GEN against a published recall, buyers commit immutable purchase evidence, and a semantic validator jury decides whether a fixed full, partial, or zero payout band applies.

## Why GenLayer

Recall notices are fragmented across regulator pages, manufacturer remedy terms, model ranges, batches, and purchase records. Eligibility is consequential and contextual, while neither the manufacturer nor claimant should control the ruling alone.

## Lifecycle

1. A manufacturer opens and funds a recall pool.
2. The manufacturer locks an immutable remedy snapshot.
3. A buyer files a claim and the maximum payout is reserved.
4. The manufacturer locks a separately authenticated response.
5. The contract fetches all four sources, verifies their exact response bytes against the stored SHA-256 commitments, then GenLayer validators compare only verified evidence with `prompt_comparative`.
6. The contract pays a precommitted full/partial band or releases the reservation.
7. One replacement-proof path handles unavailable evidence; a second inconclusive review releases the reserve instead of trapping funds.
8. Buyers can cancel before an owner response or while replacement evidence is requested, returning the full reserve to the pool.

Serial commitments and purchase-proof commitments are globally indexed on-chain. A commitment already bound to one claim cannot be reused in another claim or as replacement evidence. Verdict tuples are checked as a unit: for example, `FULL` is valid only with `MATCH + CRITICAL`, and settlement repeats this check before transferring value.

## Structure

```text
contracts/RecallVault.py
frontend/                 Next.js + genlayer-js
tests/                    Static checks plus behavioral permission and value-conservation tests
docs/                     Product and design notes
```

## Local verification

```bash
python -m unittest discover -s tests -v
cd frontend
npm install
npm run lint
npm run build
npm run dev -- --port 3043
```

The current Studionet deployment is `0x313Cd929bcfcfB65BD02C2861E74E6E63A706fd7`. The frontend uses this address by default, and the Contract page also supports runtime deployment selection without rebuilding the app.

## Lifecycle verification

The repository includes a two-wallet Studionet lifecycle runner that verifies every
evidence URL and SHA-256 digest before opening a funded pool. It then files a
claim, attaches the manufacturer response, runs the semantic jury, settles the
claim, and checks the payout and reserve invariants against live contract state.
Run it against the current deployment by setting the address explicitly:

```bash
cd frontend
$env:CONTRACT_ADDRESS="<current RecallVault deployment>"
$env:OWNER_PRIVATE_KEY="<manufacturer test wallet key>"
$env:BUYER_PRIVATE_KEY="<buyer test wallet key>"
npm run test:positive-payout
```

The committed public fixtures describe one internally consistent synthetic
recall for model `HHM-220`, batch `2026-04-A`. They are test records, not claims
about a real product recall.

The current deployment completed the two-wallet lifecycle on Studionet. Pool
`0` received `10 wei`; claim `0` reached `FULL / MATCH / CRITICAL`; the buyer
received `5 wei`; the owner recovered the unused `5 wei`; the reserve returned
to zero; and the pool closed. Final aggregate state was `total_received=10`,
`total_paid=5`, `total_refunded=5`, and `total_reserved=0`.

Key transaction evidence:

- Open pool: `0xb68306143e401660ba75dab43a0f9aaa921627b0a92fbf4991b206d7ca4e5ef1`
- File claim: `0xd0803d02d1061d8fc954ad3180049cec3f497cda0e46b22f175e29a68aecd1ef`
- Jury review: `0x5bf25c1752f967e7cbfa4ed0117fb74f2a74a9f87d2f02402c88adffcdc4f1e1`
- Settle payout: `0x623eab508265ee6f83fb296f85be4c1c7bd070da5b219af528f2693c654ac3aa`
- Close and refund: `0xc1fdd29edca43967e47e6f1f5ab690f7c62c8d184e8ccfc01b01158c274632ac`

- Current Studionet deployment: `0x313Cd929bcfcfB65BD02C2861E74E6E63A706fd7`
- Explorer: `https://explorer-studio.genlayer.com/address/0x313Cd929bcfcfB65BD02C2861E74E6E63A706fd7`
- Evidence fixtures: `tests/fixtures/positive-payout/`
- Reproducible runner: `frontend/scripts/live-positive-payout.mjs`
