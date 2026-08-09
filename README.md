# RecallVault

RecallVault is a GenLayer-native product recall compensation pool. Manufacturers lock real GEN against a published recall, buyers commit immutable purchase evidence, and a semantic validator jury decides whether a fixed full, partial, or zero payout band applies.

## Why GenLayer

Recall notices are fragmented across regulator pages, manufacturer remedy terms, model ranges, batches, and purchase records. Eligibility is consequential and contextual, while neither the manufacturer nor claimant should control the ruling alone.

## Lifecycle

1. A manufacturer opens and funds a recall pool.
2. The manufacturer locks an immutable remedy snapshot.
3. A buyer files a claim and the maximum payout is reserved.
4. The manufacturer locks a separately authenticated response.
5. GenLayer validators compare the official notice, remedy, purchase proof, and response with `prompt_comparative`.
6. The contract pays a precommitted full/partial band or releases the reservation.
7. One replacement-proof path handles unavailable evidence; a second inconclusive review releases the reserve instead of trapping funds.
8. Buyers can cancel before an owner response or while replacement evidence is requested, returning the full reserve to the pool.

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

The current Studionet deployment is `0xd1795b597d61FDE7d99fe05DF3E2f25dd3F3f693`. It is configured through `NEXT_PUBLIC_CONTRACT_ADDRESS` in the frontend environment files. The Contract page also lets reviewers select another deployment at runtime without rebuilding the app.

## Live positive-payout verification

The repository includes a two-wallet Studionet lifecycle that verifies every
evidence URL and SHA-256 digest before opening a funded pool. It then files a
claim, attaches the manufacturer response, runs the semantic jury, settles the
claim, and checks the payout and reserve invariants against live contract state.

```bash
cd frontend
$env:CONTRACT_ADDRESS="0xd1795b597d61FDE7d99fe05DF3E2f25dd3F3f693"
$env:OWNER_PRIVATE_KEY="<manufacturer test wallet key>"
$env:BUYER_PRIVATE_KEY="<buyer test wallet key>"
npm run test:positive-payout
```

The committed public fixtures describe one internally consistent synthetic
recall for model `HHM-220`, batch `2026-04-A`. They are test records, not claims
about a real product recall. The verified lifecycle produced a `FULL` ruling,
`PAID_FULL` claim status, a 5 wei buyer payout, and a zero remaining reserve.

- [Studionet contract and transaction history](https://explorer-studio.genlayer.com/address/0xd1795b597d61FDE7d99fe05DF3E2f25dd3F3f693)
- Evidence fixtures: `tests/fixtures/positive-payout/`
- Reproducible runner: `frontend/scripts/live-positive-payout.mjs`
