# Geometry Pilot v2 — Resume Gate

This is an append-only continuation record. The earlier partial run, its raw errors, and its two durable results remain preserved.

## Remote-ledger preflight

Read-only Modal Volume inspection confirmed exactly two durable claims and two durable successful result files, for IDs `e3f1c528cdeb382e55d7046a` and `ba95942f877cd7b423c63e3c`. Both are recovered locally and in the reconciled success file. The other 22 frozen request IDs have no durable result or claim. No Modal app from the failed run is active.

The frozen manifest is unchanged at SHA-256 `a55503d81c734a91c555e64d58a7b39eb6c6ad798a8fb7ed93cb1c5f547da976`. The resumable runner will skip the two durable successes, submit the other 22 IDs once, and stop on its first connection or remote execution error. It will not retry a failed ID.

## Resource gate

Latest read-only CLI billing: metered `$23.58361144`, billed `$0.00`, credits adjustment `−$21.65`. Increment relative to the pre-phase baseline is `$0.45` metered. Using the displayed `$42.50` usage limit yields approximately `$20.85` headroom; remaining included credits are estimated at `$8.35` from the `$30` plan less `$21.65` applied credits.

For one fresh worker and 22 remaining requests, configured ceiling is 300 s startup + 22×60 s request time + 120 s scale-down = 1,740 s. At the base H200/CPU/RAM rate, the published 1.75× region upper bound and 20% overhead, remaining work is estimated at `$5.42`; observed plus projected phase total is `$5.87`, within the approved `$8` planning envelope and estimated remaining included credits. This is not a provider-enforced spend cap.

## Decision

**GO for one fail-fast continuation of the 22 IDs confirmed to lack durable results.** Any failure stops the continuation. No further automatic retries, GPU switching, or new evaluation requests are allowed.
