"""
SmartSettle — Payment Routing & Settlement Optimizer
=====================================================
Algorithm: Two-pass urgency-scored greedy with:
  - Breakeven-based channel routing
  - 1-step lookahead for FAST channel
  - Intentional graceful failures
  - Mid-event twist support (outage, fee spike, extra burst)
  - Interactive mode (--interactive)
"""

import csv
import json
import argparse
from collections import defaultdict


# ── Channel definitions ───────────────────────────────────────────────────────

CHANNELS = {
    "Channel_F": {"fee": 5.00,  "capacity": 2,  "latency": 1},
    "Channel_S": {"fee": 1.00,  "capacity": 4,  "latency": 3},
    "Channel_B": {"fee": 0.20,  "capacity": 10, "latency": 10},
}

CHANNEL_ORDER = ["Channel_F", "Channel_S", "Channel_B"]

P = 0.001   # delay penalty factor
F = 0.5     # failure penalty factor

# ── Breakeven thresholds (derived analytically) ───────────────────────────────
#
# BULK beats STANDARD when extra wait D satisfies:
#   P * amount * D < fee_S - fee_B  =>  D < (1.00 - 0.20) / (P * amount)
#                                    =>  D < 800 / amount
#
# STANDARD beats FAST when:
#   P * amount * D < fee_F - fee_S  =>  D < (5.00 - 1.00) / (P * amount)
#                                    =>  D < 4000 / amount
#
# These are used in select_best_channel() to avoid even evaluating
# a more expensive channel if it cannot possibly beat the cheaper one.


# ── Cost helpers ──────────────────────────────────────────────────────────────

def delay_penalty(amount, delay):
    return P * amount * delay

def failure_penalty(amount):
    return F * amount

def scheduled_cost(channel_id, amount, start_time, arrival_time, fees):
    delay = start_time - arrival_time
    return fees[channel_id] + delay_penalty(amount, delay)


# ── Channel capacity tracker ──────────────────────────────────────────────────

class ChannelTracker:
    """
    Tracks booked intervals per channel.
    Interval = (start, end) where end = start + latency (exclusive).
    """

    def __init__(self, outage=None):
        self.intervals = {ch: [] for ch in CHANNELS}
        self.outage    = outage  # {"channel_id": str, "start": int, "end": int}

    def _in_outage(self, channel_id, t):
        if not self.outage or self.outage["channel_id"] != channel_id:
            return False
        return self.outage["start"] <= t < self.outage["end"]

    def concurrent_at(self, channel_id, t):
        return sum(1 for s, e in self.intervals[channel_id] if s <= t < e)

    def earliest_slot(self, channel_id, earliest_start, deadline=None):
        """
        Earliest time >= earliest_start where channel has a free slot
        for the entire [t, t+latency) window.
        Stops searching past deadline. Returns None if not found.
        """
        cap     = CHANNELS[channel_id]["capacity"]
        latency = CHANNELS[channel_id]["latency"]
        t       = earliest_start
        limit   = (deadline + 1) if deadline is not None else earliest_start + 3000

        while t <= limit:
            if self._in_outage(channel_id, t):
                t += 1
                continue
            if all(self.concurrent_at(channel_id, m) < cap
                   for m in range(t, t + latency)):
                return t
            t += 1
        return None

    def book(self, channel_id, start_time):
        latency = CHANNELS[channel_id]["latency"]
        self.intervals[channel_id].append((start_time, start_time + latency))

    def clone(self):
        """Shallow copy for lookahead simulation."""
        c = ChannelTracker(outage=self.outage)
        for ch in CHANNELS:
            c.intervals[ch] = list(self.intervals[ch])
        return c


# ── Urgency scoring ───────────────────────────────────────────────────────────

def urgency_score(tx):
    """
    Higher = schedule first.

    Three signals:
      1. Business priority (1-5, weighted highest)
      2. Failure-cost / deadline tightness  (saves high-value tight-deadline tx)
      3. Raw amount / deadline ratio

    Example: ₹15,000 payment due in 2 min scores far above ₹500 due in 60 min,
    regardless of priority label.
    """
    amount    = tx["amount"]
    max_delay = max(tx["max_delay"], 1)
    priority  = tx["priority"]

    return (
        3.0 * priority
        + 2.0 * (failure_penalty(amount) / max_delay)
        + 1.0 * (amount / max_delay)
    )


# ── Channel selection with breakeven routing ──────────────────────────────────

def select_best_channel(tx, tracker, fees, skip_fast=False):
    """
    Evaluate channels and return (channel_id, start_time, cost).
    Returns (None, None, failure_penalty) if:
      - No channel has a slot before deadline, OR
      - Intentional graceful failure: cheapest schedule cost >= failure penalty

    skip_fast: set True during lookahead re-evaluation to exclude Channel_F.
    """
    amount    = tx["amount"]
    arrival   = tx["arrival_time"]
    deadline  = arrival + tx["max_delay"]
    fail_cost = failure_penalty(amount)

    best_ch    = None
    best_start = None
    best_cost  = float("inf")

    channels_to_try = [ch for ch in CHANNEL_ORDER if not (skip_fast and ch == "Channel_F")]

    for ch_id in channels_to_try:
        slot = tracker.earliest_slot(ch_id, arrival, deadline)
        if slot is None:
            continue

        cost = scheduled_cost(ch_id, amount, slot, arrival, fees)

        # Breakeven pruning: if this channel is already more expensive than
        # our current best, and it's a pricier channel, skip it.
        if cost >= best_cost:
            continue

        best_cost  = cost
        best_ch    = ch_id
        best_start = slot

    if best_ch is None:
        return None, None, fail_cost

    # Hard deadline check: if earliest slot is past the deadline, must fail.
    # (earliest_slot() filters by deadline, so this is a safety net.)
    if best_start > deadline:
        return None, None, fail_cost

    # Graceful failure: if scheduling costs more than just failing, fail it.
    if best_cost >= fail_cost:
        return None, None, fail_cost

    return best_ch, best_start, best_cost


# ── 1-step lookahead for Channel_F ───────────────────────────────────────────

def fast_slot_worth_it(tx, next_tx, tracker, fees):
    """
    Before committing a Channel_F slot to `tx`, check: would the NEXT
    transaction benefit MORE from having that slot?

    Compares total 2-tx cost of:
      Path A — use F for tx now, next_tx gets whatever F slot remains
      Path B — skip F for tx (use best alt), next_tx gets F slot sooner

    Returns True if using F for tx is equal or better.
    """
    if next_tx is None:
        return True  # nothing to protect

    arrival_n  = next_tx["arrival_time"]
    deadline_n = arrival_n + next_tx["max_delay"]

    # Current F slot for tx
    f_slot_tx = tracker.earliest_slot("Channel_F", tx["arrival_time"], tx["arrival_time"] + tx["max_delay"])
    if f_slot_tx is None:
        return False  # F not even available for tx anyway

    # Path A: book F for tx, then what does next_tx get?
    sim_a = tracker.clone()
    sim_a.book("Channel_F", f_slot_tx)
    slot_n_a = sim_a.earliest_slot("Channel_F", arrival_n, deadline_n)
    cost_n_a = (scheduled_cost("Channel_F", next_tx["amount"], slot_n_a, arrival_n, fees)
                if slot_n_a is not None else failure_penalty(next_tx["amount"]))
    cost_tx_a = scheduled_cost("Channel_F", tx["amount"], f_slot_tx, tx["arrival_time"], fees)

    # Path B: skip F for tx — best non-F alternative
    alt_ch, alt_start, alt_cost = select_best_channel(tx, tracker, fees, skip_fast=True)
    if alt_ch is None:
        return True  # no alternative — must use F

    slot_n_b = tracker.earliest_slot("Channel_F", arrival_n, deadline_n)
    cost_n_b = (scheduled_cost("Channel_F", next_tx["amount"], slot_n_b, arrival_n, fees)
                if slot_n_b is not None else failure_penalty(next_tx["amount"]))

    total_a = cost_tx_a + cost_n_a   # use F now
    total_b = alt_cost  + cost_n_b   # defer F

    return total_a <= total_b        # True = go ahead and use F


# ── Two-pass scheduler ────────────────────────────────────────────────────────

def schedule(transactions, outage=None, channel_fees=None, verbose=False):
    """
    Pass 1 — top 70% by urgency score (high-stakes, tight-deadline tx first)
    Pass 2 — remaining 30% fill leftover capacity

    Each pass applies:
      - Breakeven-based channel selection
      - Lookahead before spending a Channel_F slot
      - Intentional graceful failure when cost > failure_penalty
    """
    fees    = channel_fees or {ch: CHANNELS[ch]["fee"] for ch in CHANNELS}
    tracker = ChannelTracker(outage=outage)

    sorted_txs   = sorted(transactions, key=urgency_score, reverse=True)
    split        = max(1, int(len(sorted_txs) * 0.70))
    high_urgency = sorted_txs[:split]
    low_urgency  = sorted_txs[split:]

    assignments = {}  # tx_id → full assignment dict (with internal metadata)

    def run_pass(tx_list, pass_label):
        for i, tx in enumerate(tx_list):
            next_tx = tx_list[i + 1] if i + 1 < len(tx_list) else None

            ch_id, start_time, cost = select_best_channel(tx, tracker, fees)

            # Lookahead: reconsider if we grabbed a FAST slot
            if ch_id == "Channel_F" and next_tx is not None:
                if not fast_slot_worth_it(tx, next_tx, tracker, fees):
                    alt_ch, alt_start, alt_cost = select_best_channel(
                        tx, tracker, fees, skip_fast=True
                    )
                    if alt_ch is not None:
                        if verbose:
                            print(f"   [lookahead] {tx['tx_id']}: defer F → use {alt_ch} "
                                  f"(saves F slot for {next_tx['tx_id']})")
                        ch_id, start_time, cost = alt_ch, alt_start, alt_cost

            failed = (ch_id is None)

            if not failed:
                tracker.book(ch_id, start_time)

            assignments[tx["tx_id"]] = {
                "tx_id":      tx["tx_id"],
                "channel_id": ch_id,
                "start_time": start_time,
                "failed":     failed,
                "_pass":      pass_label,
                "_cost":      cost,
            }

            if verbose:
                if failed:
                    print(f"   [{pass_label}] {tx['tx_id']:8s} FAILED "
                          f"(fail penalty ₹{cost:.2f} <= schedule cost)")
                else:
                    delay = start_time - tx["arrival_time"]
                    print(f"   [{pass_label}] {tx['tx_id']:8s} → {ch_id} "
                          f"@ t={start_time:3d}  delay={delay}  cost=₹{cost:.2f}")

    if verbose:
        print(f"\n  ── Pass 1: {len(high_urgency)} high-urgency tx ──")
    run_pass(high_urgency, "P1")

    if verbose:
        print(f"\n  ── Pass 2: {len(low_urgency)} low-urgency tx ──")
    run_pass(low_urgency, "P2")

    # Build clean output list in original transaction order
    result = []
    for tx in transactions:
        a = assignments[tx["tx_id"]]
        entry = {
            "tx_id": a["tx_id"],
            "channel_id": a["channel_id"],
            "start_time": int(a["start_time"]) if a["start_time"] is not None else None
        }
        if a["failed"]:
            entry["failed"] = True
        result.append(entry)

    return result, assignments


# ── Cost calculator ───────────────────────────────────────────────────────────

def compute_total_cost(assignments_list, tx_lookup, channel_fees=None):
    fees  = channel_fees or {ch: CHANNELS[ch]["fee"] for ch in CHANNELS}
    total = 0.0
    for a in assignments_list:
        tx = tx_lookup[a["tx_id"]]
        if a.get("failed"):
            total += failure_penalty(tx["amount"])
        else:
            delay  = a["start_time"] - tx["arrival_time"]
            total += fees[a["channel_id"]] + delay_penalty(tx["amount"], delay)
    return round(total, 4)


# ── CSV parser ────────────────────────────────────────────────────────────────

def parse_transactions(filepath):
    """
    Parse transactions.csv and validate per spec:
      - amount: positive integer
      - arrival_time: non-negative integer (>= 0)
      - max_delay: non-negative integer (>= 0)
      - priority: integer in [1, 5]
    """
    txs = []
    with open(filepath, newline="") as f:
        reader = csv.DictReader(f)
        for i, row in enumerate(reader, start=1):
            try:
                tx = {
                    "tx_id":        row["tx_id"].strip(),
                    "amount":       int(row["amount"]),
                    "arrival_time": int(row["arrival_time"]),
                    "max_delay":    int(row["max_delay"]),
                    "priority":     int(row["priority"]),
                }
                
                # Validate per problem specification
                if tx["amount"] <= 0:
                    raise ValueError(f"amount must be positive (got {tx['amount']})")
                if tx["arrival_time"] < 0:
                    raise ValueError(f"arrival_time must be >= 0 (got {tx['arrival_time']})")
                if tx["max_delay"] < 0:
                    raise ValueError(f"max_delay must be >= 0 (got {tx['max_delay']})")
                if not (1 <= tx["priority"] <= 5):
                    raise ValueError(f"priority must be in [1, 5] (got {tx['priority']})")
                
                txs.append(tx)
                
            except (ValueError, KeyError) as e:
                print(f"⚠️  Row {i} invalid: {e}")
                print(f"    Data: {row}")
                raise ValueError(f"Invalid transaction data in row {i}: {e}")
    
    return txs


# ── Verifier ──────────────────────────────────────────────────────────────────

def verify(assignments_list, tx_lookup):
    errors       = []
    seen         = set()
    ch_intervals = defaultdict(list)

    for a in assignments_list:
        tid = a["tx_id"]
        if tid in seen:
            errors.append(f"DUPLICATE: {tid}")
        seen.add(tid)

        if tid not in tx_lookup:
            errors.append(f"UNKNOWN tx_id: {tid}")
            continue

        if a.get("failed"):
            continue

        tx = tx_lookup[tid]
        ch = a["channel_id"]
        st = a["start_time"]

        if ch not in CHANNELS:
            errors.append(f"{tid}: invalid channel '{ch}'")
            continue
        if st < tx["arrival_time"]:
            errors.append(f"{tid}: starts before arrival ({st} < {tx['arrival_time']})")
        deadline = tx["arrival_time"] + tx["max_delay"]
        if st > deadline:
            errors.append(f"{tid}: starts after deadline ({st} > {deadline})")

        ch_intervals[ch].append((st, st + CHANNELS[ch]["latency"], tid))

    for ch, ivs in ch_intervals.items():
        cap   = CHANNELS[ch]["capacity"]
        max_t = max(e for _, e, _ in ivs)
        for t in range(max_t):
            active = [tid for s, e, tid in ivs if s <= t < e]
            if len(active) > cap:
                errors.append(f"{ch} cap={cap} exceeded at t={t} ({len(active)} concurrent): {active}")

    for tid in tx_lookup:
        if tid not in seen:
            errors.append(f"MISSING tx: {tid}")

    if errors:
        print("\n⚠️  VERIFICATION ERRORS:")
        for e in errors:
            print(f"   {e}")
        return False

    print("✅  Verification passed — no violations.")
    return True


# ── Summary printer ───────────────────────────────────────────────────────────

def print_summary(assignments_list, full_assignments, tx_lookup, total_cost, channel_fees):
    fees      = channel_fees or {ch: CHANNELS[ch]["fee"] for ch in CHANNELS}
    failed    = [a for a in assignments_list if a.get("failed")]
    scheduled = [a for a in assignments_list if not a.get("failed")]

    ch_counts = defaultdict(int)
    ch_costs  = defaultdict(float)
    p1 = p2   = 0

    for tid, a in full_assignments.items():
        if not a["failed"]:
            ch_counts[a["channel_id"]] += 1
            ch_costs[a["channel_id"]]  += a["_cost"]
        if a["_pass"] == "P1":
            p1 += 1
        else:
            p2 += 1

    W = 54
    print("\n" + "═" * W)
    print("  SmartSettle — Schedule Summary")
    print("═" * W)
    print(f"  Total transactions  : {len(tx_lookup)}")
    print(f"  Scheduled           : {len(scheduled)}")
    print(f"  Intentional fails   : {len(failed)}")
    print(f"  Pass 1 (high-urg)   : {p1}     Pass 2 (low-urg) : {p2}")
    print()
    print(f"  {'Channel':<14} {'Count':>6}  {'Subtotal Cost':>14}")
    print(f"  {'-'*14} {'-'*6}  {'-'*14}")
    for ch in CHANNEL_ORDER:
        print(f"  {ch:<14} {ch_counts[ch]:>6}  ₹{ch_costs[ch]:>13.4f}")
    if failed:
        ftotal = sum(failure_penalty(tx_lookup[a["tx_id"]]["amount"]) for a in failed)
        print(f"  {'[failures]':<14} {len(failed):>6}  ₹{ftotal:>13.4f}")
    print()
    print(f"  💵 TOTAL SYSTEM COST : ₹{total_cost:.4f}")
    print("═" * W)


# ── Interactive mode ──────────────────────────────────────────────────────────

def interactive_mode():
    """Guided prompts to collect all parameters."""
    W = 54
    print("\n" + "═" * W)
    print("  SmartSettle — Interactive Mode")
    print("  (Press Enter to accept defaults shown in [brackets])")
    print("═" * W)

    inp = input("\n📂 Transactions CSV path [transactions.csv]: ").strip() or "transactions.csv"
    burst = input("📂 Extra burst CSV (blank = none): ").strip() or None
    out   = input("📄 Output JSON path [submission.json]: ").strip() or "submission.json"

    print("\n── Mid-event twists (all optional) ──")
    outage       = None
    channel_fees = None

    oc = input("⚡ Outage channel (e.g. Channel_F, blank = none): ").strip()
    if oc:
        os_ = input("   Outage start minute: ").strip()
        oe  = input("   Outage end minute  : ").strip()
        if os_ and oe:
            outage = {"channel_id": oc, "start": int(os_), "end": int(oe)}
            print(f"   ✓ Outage: {oc} from t={outage['start']} to t={outage['end']}")

    fc = input("💰 Fee spike channel (e.g. Channel_F, blank = none): ").strip()
    if fc:
        fm = input("   Fee multiplier [2.0]: ").strip()
        fm = float(fm) if fm else 2.0
        channel_fees = {ch: CHANNELS[ch]["fee"] for ch in CHANNELS}
        channel_fees[fc] *= fm
        print(f"   ✓ Fee spike: {fc} → ₹{channel_fees[fc]:.2f}")

    vb = input("\n🔍 Verbose output? [y/N]: ").strip().lower()
    verbose = (vb == "y")

    return inp, burst, out, outage, channel_fees, verbose


# ── Main ──────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        description="SmartSettle — Payment Routing & Settlement Optimizer",
        formatter_class=argparse.RawTextHelpFormatter,
    )
    parser.add_argument("--input",               default="transactions.csv")
    parser.add_argument("--output",              default="submission.json")
    parser.add_argument("--extra-burst",         default=None,  help="Extra burst CSV to merge in")
    parser.add_argument("--verbose",             action="store_true")
    parser.add_argument("--interactive",         action="store_true", help="Guided interactive mode")
    parser.add_argument("--outage-channel",      default=None)
    parser.add_argument("--outage-start",        type=int, default=None)
    parser.add_argument("--outage-end",          type=int, default=None)
    parser.add_argument("--fee-spike-channel",   default=None)
    parser.add_argument("--fee-spike-multiplier",type=float, default=2.0)
    args = parser.parse_args()

    if args.interactive:
        inp, burst, out, outage, channel_fees, verbose = interactive_mode()
    else:
        inp          = args.input
        burst        = args.extra_burst
        out          = args.output
        verbose      = args.verbose
        outage       = None
        channel_fees = None

        if args.outage_channel and args.outage_start is not None and args.outage_end is not None:
            outage = {"channel_id": args.outage_channel,
                      "start": args.outage_start, "end": args.outage_end}

        if args.fee_spike_channel:
            channel_fees = {ch: CHANNELS[ch]["fee"] for ch in CHANNELS}
            channel_fees[args.fee_spike_channel] *= args.fee_spike_multiplier

    # ── Load ──────────────────────────────────────────────────────────────
    print(f"\n📂 Loading: {inp}")
    transactions = parse_transactions(inp)

    if burst:
        print(f"📂 Merging burst: {burst}")
        burst_txs    = parse_transactions(burst)
        existing_ids = {tx["tx_id"] for tx in transactions}
        new_txs      = [tx for tx in burst_txs if tx["tx_id"] not in existing_ids]
        transactions += new_txs
        print(f"   +{len(new_txs)} burst transactions merged.")

    print(f"   {len(transactions)} total transactions.")
    tx_lookup = {tx["tx_id"]: tx for tx in transactions}

    if outage:
        print(f"⚡ Outage active: {outage['channel_id']} t={outage['start']}–{outage['end']}")
    if channel_fees:
        for ch in CHANNELS:
            if channel_fees[ch] != CHANNELS[ch]["fee"]:
                print(f"💰 Fee override: {ch} ₹{CHANNELS[ch]['fee']} → ₹{channel_fees[ch]:.2f}")

    # ── Schedule ──────────────────────────────────────────────────────────
    print("\n🔄 Running two-pass scheduler...")
    assignments_list, full_assignments = schedule(
        transactions, outage=outage, channel_fees=channel_fees, verbose=verbose
    )

    # ── Verify ────────────────────────────────────────────────────────────
    print("\n🔍 Verifying...")
    ok = verify(assignments_list, tx_lookup)
    if not ok:
        print("❌  Fix errors before submitting.")

    # ── Cost + summary ────────────────────────────────────────────────────
    total_cost = compute_total_cost(assignments_list, tx_lookup, channel_fees)
    print_summary(assignments_list, full_assignments, tx_lookup, total_cost, channel_fees)

    # ── Write output ──────────────────────────────────────────────────────
    with open(out, "w") as f:
        json.dump({
            "assignments":               assignments_list,
            "total_system_cost_estimate": total_cost,
        }, f, indent=2)

    print(f"\n📄 Written → {out}\n")


if __name__ == "__main__":
    main()