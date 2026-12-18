# Weekly digest: 2026-12-14 to 2026-12-20

5 updates from 4 people across 3 projects. Top item: Released app version 3.4 with saved carts to 10% of Android users [11]. 3 blocker(s); oldest: Still waiting on payments provider sandbox credentials for refunds testing (PAY-230) [3], open 11 days. 2 decision(s) recorded.

_5 updates · 4 people · 18 items (1 duplicates merged) · summary: extractive_

## Highlights

- Released app version 3.4 with saved carts to 10% of Android users (mobile-app, Li) [11]
- Shipped idempotent payment retries to production (PAY-212), duplicate charges down to zero this week (checkout-api, Meera, Arjun) [1]
- Released the self-serve revenue dashboard to the finance team (data-platform, Sana) [18]
- Closed DATA-88: duplicate customer IDs in the CRM export (data-platform, Sana) [8]
- Migrated the nightly sales pipeline from cron to the orchestrator, runtime down 38% (data-platform, Sana) [6]

## Blockers

- Still waiting on payments provider sandbox credentials for refunds testing (PAY-230) (checkout-api, Meera · open 11 days) ⚠ stale [3]
- Warehouse storage at 86% of quota; needs a retention decision by Friday (data-platform, Sana · open 4 days) [9]
- iOS release waiting on App Store review for 4 days (mobile-app, Li · open 4 days) [13]

## Decisions

- Refunds over 50,000 INR need a second approver (checkout-api) [5]
- Keep raw event data for 13 months, aggregates forever (data-platform) [17]

## Next week

- Refunds API behind a feature flag (checkout-api, Meera) [4]
- Backfill 2024 orders with the new schema (data-platform, Sana) [10]
- Roll 3.4 out to 100% if crash rate stays flat (mobile-app, Li) [14]
- Add alerting on payment webhook failures (checkout-api, Arjun) [16]

## By project

### checkout-api

_3 done, 1 blocker, 1 decision, 2 next steps_

- Shipped idempotent payment retries to production (PAY-212), duplicate charges down to zero this week [1]
- Fixed currency rounding bug on INR orders (PAY-219) [2]
- Load test: checkout holds 1,200 orders per minute with no errors [15]

### data-platform

_3 done, 1 note, 1 blocker, 1 decision, 1 next step_

- Migrated the nightly sales pipeline from cron to the orchestrator, runtime down 38% [6]
- Added row-count and null-rate checks on the orders table [7]
- Closed DATA-88: duplicate customer IDs in the CRM export [8]
- Released the self-serve revenue dashboard to the finance team [18]

### mobile-app

_2 done, 1 blocker, 1 next step_

- Released app version 3.4 with saved carts to 10% of Android users [11]
- Crash-free sessions at 99.6% after the image cache fix (MOB-77) [12]

## Sources

[1] checkout-api/2026-12-15-meera.md:5, checkout-api/2026-12-17-arjun.md:5
[2] checkout-api/2026-12-15-meera.md:6
[3] checkout-api/2026-12-15-meera.md:9
[4] checkout-api/2026-12-15-meera.md:12
[5] checkout-api/2026-12-15-meera.md:14
[6] data-platform/2026-12-16-sana.md:5
[7] data-platform/2026-12-16-sana.md:6
[8] data-platform/2026-12-16-sana.md:7
[9] data-platform/2026-12-16-sana.md:10
[10] data-platform/2026-12-16-sana.md:13
[11] mobile-app/2026-12-16-li.md:6
[12] mobile-app/2026-12-16-li.md:7
[13] mobile-app/2026-12-16-li.md:10
[14] mobile-app/2026-12-16-li.md:13
[15] checkout-api/2026-12-17-arjun.md:6
[16] checkout-api/2026-12-17-arjun.md:9
[17] data-platform/2026-12-18-sana.txt:1
[18] data-platform/2026-12-18-sana.txt:2

## Warnings

- mobile-app/notes-without-date.md: no date in front matter or file name
