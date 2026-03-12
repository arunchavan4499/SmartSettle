"""
verify.py — SmartSettle Submission Verifier
============================================
Mirrors the judge's verification logic as closely as possible.
Run this before submitting to catch any disqualification conditions.

Usage:
    python verify.py
    python verify.py --transactions transactions.csv --submission submission.json
"""

import csv
import json
import argparse
import sys
from collections import defaultdict


# ── Constants (must match problem spec exactly) ───────────────────────────────

CHANNELS = {
    "Channel_F": {"fee": 5.00,  "capacity": 2,  "latency": 1},
    "Channel_S": {"fee": 1.00,  "capacity": 4,  "latency": 3},
    "Channel_B": {"fee": 0.20,  "capacity": 10, "latency": 10},
}

P = 0.001   # delay penalty factor
F = 0.5     # failure penalty factor


# ── Loaders ───────────────────────────────────────────────────────────────────

def load_transactions(path):
    txs = {}
    with open(path, newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            tid = row["tx_id"].strip()
            txs[tid] = {
                "tx_id":        tid,
                "amount":       int(row["amount"]),
                "arrival_time": int(row["arrival_time"]),
                "max_delay":    int(row["max_delay"]),
                "priority":     int(row["priority"]),
            }
    return txs


def load_submission(path):
    with open(path) as f:
        data = json.load(f)
    return data


# ── Verifier ──────────────────────────────────────────────────────────────────

def verify(tx_lookup, submission):
    assignments = submission.get("assignments", [])
    reported_cost = submission.get("total_system_cost_estimate", None)

    errors   = []
    warnings = []
    seen     = set()
    ch_intervals = defaultdict(list)  # ch → [(start, end, tx_id)]

    # ── Pass 1: per-assignment checks ─────────────────────────────────────
    for a in assignments:
        tid = a.get("tx_id")

        # Missing tx_id field
        if not tid:
            errors.append("Assignment missing 'tx_id' field")
            continue

        # Duplicate
        if tid in seen:
            errors.append(f"DUPLICATE assignment for tx_id '{tid}'")
        seen.add(tid)

        # Unknown tx_id
        if tid not in tx_lookup:
            errors.append(f"Unknown tx_id '{tid}' (not in transactions.csv)")
            continue

        tx = tx_lookup[tid]

        # Explicitly failed transaction
        if a.get("failed") is True:
            if a.get("channel_id") is not None or a.get("start_time") is not None:
                errors.append(f"{tid}: marked failed but channel_id/start_time is not null")
            continue  # No further checks for intentional failures

        # Scheduled transaction — must have channel_id and start_time
        ch = a.get("channel_id")
        st = a.get("start_time")

        if ch is None:
            errors.append(f"{tid}: channel_id is null but 'failed' is not true")
            continue
        if st is None:
            errors.append(f"{tid}: start_time is null but 'failed' is not true")
            continue

        # Valid channel
        if ch not in CHANNELS:
            errors.append(f"{tid}: invalid channel_id '{ch}' (must be Channel_F, Channel_S, or Channel_B)")
            continue

        # start_time must be integer
        if not isinstance(st, int):
            errors.append(f"{tid}: start_time must be an integer, got {type(st).__name__}")
            continue

        # start_time >= arrival_time
        if st < tx["arrival_time"]:
            errors.append(f"{tid}: start_time {st} < arrival_time {tx['arrival_time']} (scheduled before arrival)")

        # start_time <= deadline (arrival_time + max_delay)
        deadline = tx["arrival_time"] + tx["max_delay"]
        if st > deadline:
            errors.append(f"{tid}: start_time {st} > deadline {deadline} (arrival={tx['arrival_time']}, max_delay={tx['max_delay']})")

        # Record interval for capacity check
        latency = CHANNELS[ch]["latency"]
        ch_intervals[ch].append((st, st + latency, tid))

    # ── Pass 2: capacity checks (minute-by-minute) ────────────────────────
    for ch, ivs in ch_intervals.items():
        if not ivs:
            continue
        cap   = CHANNELS[ch]["capacity"]
        max_t = max(e for _, e, _ in ivs)

        for t in range(max_t):
            active = [tid for s, e, tid in ivs if s <= t < e]
            if len(active) > cap:
                errors.append(
                    f"CAPACITY VIOLATION: {ch} (cap={cap}) has {len(active)} concurrent tx at t={t}: {active}"
                )

    # ── Pass 3: missing transactions ──────────────────────────────────────
    for tid in tx_lookup:
        if tid not in seen:
            errors.append(f"MISSING: tx_id '{tid}' not present in assignments")

    # ── Pass 4: recompute cost and compare ────────────────────────────────
    computed_cost = 0.0
    successful    = 0
    failed_count  = 0

    for a in assignments:
        tid = a.get("tx_id")
        if tid not in tx_lookup:
            continue
        tx = tx_lookup[tid]

        if a.get("failed") is True:
            computed_cost += F * tx["amount"]
            failed_count  += 1
        else:
            ch = a.get("channel_id")
            st = a.get("start_time")
            if ch not in CHANNELS or not isinstance(st, int):
                continue
            delay          = st - tx["arrival_time"]
            fee            = CHANNELS[ch]["fee"]
            computed_cost += fee + P * tx["amount"] * delay
            successful    += 1

    computed_cost = round(computed_cost, 4)

    if reported_cost is not None:
        diff = abs(computed_cost - reported_cost)
        if diff > 0.01:
            warnings.append(
                f"Cost mismatch: reported ₹{reported_cost} vs computed ₹{computed_cost} "
                f"(diff={diff:.4f}). Large mismatches may trigger judge penalties."
            )

    # ── Report ────────────────────────────────────────────────────────────
    print("\n" + "═" * 56)
    print("  SmartSettle — Verification Report")
    print("═" * 56)
    print(f"  Transactions in CSV  : {len(tx_lookup)}")
    print(f"  Assignments checked  : {len(assignments)}")
    print(f"  Successfully scheduled: {successful}")
    print(f"  Marked failed         : {failed_count}")
    print()

    if errors:
        print(f"  ❌  {len(errors)} ERROR(S) FOUND — WOULD BE DISQUALIFIED:\n")
        for e in errors:
            print(f"     • {e}")
    else:
        print("  ✅  No errors — submission is valid.")

    if warnings:
        print(f"\n  ⚠️   {len(warnings)} WARNING(S):\n")
        for w in warnings:
            print(f"     • {w}")

    print()
    print(f"  Reported cost  : ₹{reported_cost}")
    print(f"  Computed cost  : ₹{computed_cost}")
    print("═" * 56 + "\n")

    return len(errors) == 0, computed_cost


# ── Entry point ───────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="SmartSettle Submission Verifier")
    parser.add_argument("--transactions", default="transactions.csv")
    parser.add_argument("--submission",   default="submission.json")
    args = parser.parse_args()

    print(f"📂 Loading transactions : {args.transactions}")
    tx_lookup = load_transactions(args.transactions)
    print(f"   {len(tx_lookup)} transactions loaded.")

    print(f"📄 Loading submission   : {args.submission}")
    submission = load_submission(args.submission)

    ok, cost = verify(tx_lookup, submission)

    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()