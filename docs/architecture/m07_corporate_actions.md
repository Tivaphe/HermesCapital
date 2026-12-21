# M07 — corporate actions and investment income

M07 handles corporate-action facts, rights, processing, settlement instructions, and reconciliation while **M03 remains the accounting authority**. The module is intentionally conservative: automatic processing is available only where the facts, instrument class, dates, currency, withholding rule, and fraction policy are sufficiently explicit. Ambiguity becomes a durable `REVIEW_REQUIRED` result rather than an invented accounting entry.

## Scope and boundaries

- **M03:** posts authoritative double-entry journals and owns replayable accounting projections.
- **M06:** remains read-only from M07; M07 does not mutate valuation snapshots.
- **M07:** stores append-only action revisions, processing attempts, rights/entitlements, payment records, source provenance, and reconciliation evidence.
- **No network dependency:** fixtures and tests are synthetic/offline. A future provider adapter may ingest a payload, but it must first produce the same validated revision contract.

The current schema head is `0005_corporate_actions`. The database migration adds:

- `corporate_action_revisions`
- `corporate_action_processing`
- `corporate_action_entitlements`
- `corporate_action_payments`

## Lifecycle

1. **Announce** — validate and append a revision with source provenance and payload hash.
2. **Revise or cancel** — append a new immutable revision; never overwrite the prior fact. If an earlier revision already created an entitlement or quantity journal, automatic re-posting of the correction is blocked for controlled reversal/reconciliation instead of double-counting.
3. **Evaluate rights** — use the effective/record date and M03 replay to identify the eligible holding. A missing, conflicting, or unavailable fact is reviewable.
4. **Process income** — calculate gross, withholding, net, and optional FX accounting amounts exactly. The M03 accrual is posted in the same database transaction as the M07 processing and entitlement records.
5. **Pay income** — settle no more than the entitlement. Payment is idempotent and produces a separate M03 cash journal.
6. **Process splits** — post an exact quantity adjustment. Historical cost is preserved. For fractions, `CASH_IN_LIEU` requires an explicit price and posts a disposal for the exact fractional quantity.
7. **Reconcile** — verify revision hashes, rights arithmetic, settlement bounds, and M03 replay integrity.

## Explicit accounting rules

### Dividend and distribution

For holding `q` and amount per unit `p`:

```text
gross = q × p
withholding = q × withholding_per_unit       (per-unit mode)
withholding = gross × rate                    (rate mode)
net = gross − withholding
```

If the settlement currency differs from the accounting currency, an explicit `FxEvidence` observation is required. The evidence reference is carried into the processing and payment payloads. The settlement currency remains visible in the entitlement; M03 receives the accounting-currency amounts.

Income accrual debits a receivable, debits withholding expense, and credits income. Payment debits cash and credits the receivable. Unknown withholding treatment, missing dates, absent FX, and unsupported instrument/action combinations produce review rather than silent defaults.

### Split, reverse split, and cash-in-lieu

```text
exact_quantity_after = quantity_before × ratio_numerator / ratio_denominator
```

The quantity adjustment is posted at exact decimal precision and historical cost remains unchanged. When the exact result contains a fraction:

- `CASH_IN_LIEU` needs an explicit cash-in-lieu price;
- the whole-unit quantity remains in the position;
- the fractional quantity is disposed at the explicit price;
- M03 allocates historical cost for the exact fractional quantity;
- the realized gain/loss journal is constructed from the same exact allocated-cost and gross-consideration values, avoiding a high-precision imbalance.

Unsupported complex actions, including mergers and spin-offs until their terms are modeled, are `REVIEW_REQUIRED`.

## Idempotency and atomicity

M07 operation keys are deterministic and stored in `corporate_action_processing`. Repeating announcement, successful accrual, payment, or split processing returns the existing result instead of posting another journal. A `BLOCKED` or `REVIEW_REQUIRED` attempt is an immutable audit record; a later controlled retry must use a new attempt key (for example after the rights date or after adding FX evidence). The service uses a shared SQLAlchemy connection and transaction boundary for M03 and M07. A failure after an M03 journal is staged but before M07 persistence rolls back both sides, allowing a safe retry with the same key.

## Review queue

`REVIEW_REQUIRED` is a first-class outcome, not an exception. Typical causes:

- action is outside the supported instrument/action matrix;
- missing ex-date, record-date, payment-date, effective date, or availability date;
- unknown withholding mode or malformed withholding values;
- non-base currency without FX evidence;
- fractional entitlement without a declared policy or CIL price;
- conflicting or revised facts requiring controlled handling;
- missing/ambiguous M03 holding or cost basis.

## Offline synthetic CLI

The following commands are read-only except for the isolated demo:

```bash
capital corporate-actions status --project-root /home/user/HermesCapital --json
capital corporate-actions actions --project-root /home/user/HermesCapital --json
capital corporate-actions entitlements --fund-id FUND-M07-0001 --project-root /home/user/HermesCapital --json
capital corporate-actions reconcile --fund-id FUND-M07-0001 --project-root /home/user/HermesCapital --json
capital corporate-actions demo --project-root /home/user/HermesCapital --json
```

The demo uses a temporary SQLite database and synthetic facts only. It does not call a provider, broker, market-data endpoint, or connected app.

## Proof artifacts

- Financial E2E coverage: `backend/tests/integration/financial/test_m07_financial_e2e.py`
- Synthetic fixture set: `fixtures/m07/corporate_actions.json`
- Stable payload contracts: `docs/contracts/m07_corporate_action.schema.json`, `m07_processing_result.schema.json`, and `m07_reconciliation.schema.json`
- Migration: `backend/migrations/versions/0005_corporate_actions.py`
