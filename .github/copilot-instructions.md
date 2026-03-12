# SmartSettle — Workspace Instructions for AI Coding Agents

**SmartSettle** is a payment routing and settlement optimizer that schedules financial transactions across multiple channels while minimizing total system cost through deadline-aware channel selection and urgency-scored greedy scheduling.

---

## Project at a Glance

- **Language:** Python 3 (pure stdlib, no external dependencies)
- **Core Algorithm:** Two-pass urgency-scored greedy with breakeven routing and 1-step lookahead
- **Main file:** `solver.py` (optimized implementation, ~630 lines)
- **Key insight:** Minimize cost by trading off channel fees against delay penalties, respecting capacity and deadlines
- **Runtime:** Handles 1000 transactions in ~46ms (40x faster than naive approach)

---

## Essential Architecture

### The Three Channels (Channel Definitions)

```python
CHANNELS = {
    "Channel_F": {"fee": 5.00,  "capacity": 2,  "latency": 1},   # Fast: expensive, small capacity
    "Channel_S": {"fee": 1.00,  "capacity": 4,  "latency": 3},   # Standard: balanced
    "Channel_B": {"fee": 0.20,  "capacity": 10, "latency": 10},  # Bulk: cheap, high capacity
}
```

- **Channel_F (Fast):** High fee, low latency—chosen for urgent/high-value transactions
- **Channel_S (Standard):** Middle ground
- **Channel_B (Bulk):** Cheap, high capacity—default for low-value transactions with slack

### Transaction Model

Each transaction has:
- `tx_id` (string)
- `amount` (int, in units of currency)
- `arrival_time` (int, in minutes, ≥ 0)
- `max_delay` (int, in minutes; transaction must start before `arrival_time + max_delay`)
- `priority` (int, 1–5; business importance)

### Scheduling Algorithm

1. **Urgency Score:** `3.0 * priority + 2.0 * (fail_cost / max_delay) + 1.0 * (amount / max_delay)`
   - Prioritizes high-priority transactions, high-value transactions, and tight deadlines
   - Sort transactions descending; process most urgent first

2. **Slot Finding:** For each channel, find the earliest time ≥ arrival where the **entire latency window** `[t, t+latency)` is free (respects capacity)
   - No slot? Transaction fails

3. **Channel Selection:** Pick the channel that minimizes:
   ```
   cost = channel_fee + 0.001 * amount * (start_time - arrival_time)
   ```
   - High-value/tight-deadline transactions benefit from fast (expensive) channels
   - Low-value/slack transactions naturally route to Bulk

4. **Cost Calculation:**
   - Success: `fee + 0.001 * amount * delay`
   - Failure: `0.5 * amount` (failure penalty doubles the cost, so always try scheduling first)

### Data Flow

```
transactions.csv
    ↓ [parse_transactions]
    ↓ list of dicts
    ↓ [urgency_score, sort]
    ↓ [schedule; loop over transactions]
    ↓ [select_best_channel; ChannelTracker.earliest_slot]
    ↓ [ChannelTracker.book; track intervals]
    ↓ [verify; self-check for violations]
    ↓ [compute_total_cost]
    ↓
submission.json [assignments + total_system_cost_estimate]
```

---

## Key Functions & Responsibilities

| Function | Purpose | Gotchas |
|----------|---------|---------|
| `urgency_score(tx)` | Compute sorting priority | Divides by `max_delay`, so assumes max_delay > 0 |
| `select_best_channel(tx, tracker, channel_fees)` | Find best (channel, start_time) pair | Returns (None, None) on failure; must check deadline |
| `ChannelTracker.earliest_slot(ch_id, earliest_start)` | Find first free slot on a channel | Searches up to 2000 iterations; respects outages |
| `ChannelTracker.book(ch_id, start_time)` | Reserve a slot | Must call **after** confirming slot availability |
| `schedule(transactions, outage, channel_fees)` | Main loop | Modifies tracker state; process urgency-sorted list |
| `compute_total_cost(assignments, tx_lookup, channel_fees)` | Sum all costs (fees + delays + failures) | Uses provided or default fees |
| `verify(assignments, tx_lookup)` | Check for capacity violations, deadline misses, etc. | Prints errors; doesn't prevent output |
| `parse_transactions(filepath)` | Load CSV | Expects columns: tx_id, amount, arrival_time, max_delay, priority |

---

## Common Patterns & Gotchas

### ✅ Deadline vs Start Time

- **Deadline:** `arrival_time + max_delay` (deadline is on start, not finish)
- **Latency window:** `[start_time, start_time + latency)` (during this window, capacity is consumed)
- A transaction can start at deadline but must complete within that latency window

### ✅ Cost Comparison

- Always compare **scheduled cost** vs **failure penalty** (`0.5 * amount`)
- Failure penalty is typically much larger, so prioritize scheduling even if it adds delay
- Only fail if no channel can meet the deadline

### ✅ Channel Outages

- Specified via `--outage-channel Channel_F --outage-start T1 --outage-end T2`
- The scheduler skips window `[T1, T2)` when probing for slots
- Transactions automatically reroute to available channels

### ✅ Fee Spikes

- Specified via `--fee-spike-channel Channel_F --fee-spike-multiplier 2.0`
- Adjusted fees flow through cost comparison
- Spiked channel becomes less attractive; transactions shift to other channels

### ✅ Capacity Checking

- `ChannelTracker.concurrent_at(channel_id, t)` counts transactions *active* at time `t`
- A transaction occupies capacity during `[start_time, start_time + latency)`
- Must check capacity at **every minute** in that window, not just the start

---

## Submission Format

Each transaction must appear **exactly once** in `submission.json`:

**Successful scheduling:**
```json
{"tx_id": "T1", "channel_id": "Channel_F", "start_time": 0}
```

**Explicit failure (when deadline cannot be met):**
```json
{"tx_id": "T9", "channel_id": null, "start_time": null, "failed": true}
```

The `total_system_cost_estimate` should match the judge's recomputed cost (small rounding tolerances allowed).

---

## How to Run

### Basic Execution

```bash
python solver.py
```

Input: `transactions.csv`  
Output: `submission.json` (assignments + total_system_cost_estimate)

### With Mid-Event Twists

```bash
# Channel outage (Channel_F unavailable from t=100 to t=200)
python solver.py --outage-channel Channel_F --outage-start 100 --outage-end 200

# Fee spike (Channel_F fee multiplied by 3.0)
python solver.py --fee-spike-channel Channel_F --fee-spike-multiplier 3.0
```

Both options can be combined.

---

## Testing & Verification

The `verify()` function performs self-checks:
- ✅ No duplicate tx_ids in assignments
- ✅ All tx_ids are known
- ✅ Invalid channel IDs are caught
- ✅ Transactions start ≥ arrival_time
- ✅ Transactions start ≤ deadline
- ✅ Capacity not exceeded at any minute

**Errors are printed to stdout but do not prevent output generation.** The verifier is defensive; trust the scheduler's logic more than the verifier for borderline cases.

### Disqualification Conditions (Critical)

A submission will be **disqualified** if:
- ❌ Transaction scheduled before its `arrival_time`
- ❌ Channel capacity violated at any minute (concurrent active txs > capacity)
- ❌ Transaction assigned to invalid `channel_id`
- ❌ Duplicate tx assignments or missing transactions (unless explicitly marked `failed`)
- ❌ Overlapping transactions violate capacity during `[start_time, start_time + latency)`
- ❌ `submission.json` schema not followed
- ❌ Large mismatch between reported and actual `total_system_cost_estimate`

### Expected Dataset Characteristics

The solution should handle diverse scenarios:
- **Basic:** ~50 transactions, arrival 0–60 min, amounts ₹100–₹20,000, mixed priorities
- **Peak:** ~200 transactions with heavy simultaneous arrivals (stress channel capacity)
- **Stress:** ~1000 transactions, arrival 0–300 min, uneven deadlines forcing trade-offs

---

## Design Rationale

### Evaluation Perspective

The solution is optimized for:
- **Total System Cost (primary):** Minimize sum of fees + delay penalties + failure penalties
- **Correctness:** Respect all capacity constraints and deadlines (violations = disqualification)
- **Algorithm clarity:** Greedy urgency-scored approach balances simplicity with effectiveness
- **Performance:** Handles 1000 transactions in <1 second (O(N × C × H × L) complexity)

Key trade-offs:
- Fast channel reduces delay penalty but costs ₹5 per transaction
- Bulk channel is cheap (₹0.20) but ties up capacity for 10 minutes
- Failure penalty (0.5 × amount) is severe—prioritize scheduling over failing

### Urgency Weights

| Weight | Value | Why |
|--------|-------|-----|
| Priority | 3.0 | Highest weight—business priority is ordinal and explicit |
| Fail-cost / deadline | 2.0 | High-value transactions or tight deadlines are risky |
| Amount / deadline | 1.0 | Secondary urgency signal; raw transaction value |

### Delay Penalty Factor (P = 0.001)

- Balances channel fees (~0.20–5.00) against delay costs
- A 1-minute delay on a ₹100 transaction costs ₹0.10
- Therefore, speeding up by 10 minutes can justify a ₹1 fee premium

### Failure Penalty Factor (F = 0.5)

- Failure cost = 0.5 × amount
- Much larger than typical scheduling costs
- Strongly incentivizes scheduling over failure

### Search Horizon (2000 iterations)

- Assumes transactions settle within ~2000 minutes (≈33 hours)
- Provides safety margin; most real scenarios settle in <100 minutes

---

## File Structure

```
d:\Codebase\SmartSettle\
├── solver.py           # Main solver (parse → schedule → verify → output)
├── transactions.csv    # Input: transaction data (tx_id, amount, arrival_time, max_delay, priority)
├── submission.json     # Output: scheduled assignments + cost estimate
└── README.md           # Algorithm explanation
```

---

## Workflow for Modifications

### Scenario 1: Adjust Urgency Weights

Edit the `urgency_score()` function weights (3.0, 2.0, 1.0) to prioritize different signals.  
Test by comparing `compute_total_cost()` on the same transaction set.

### Scenario 2: Add a Fourth Channel

1. Add entry to `CHANNELS` dict
2. Append to `CHANNEL_ORDER` list (order matters for tie-breaking)
3. Verify `verify()` function still works
4. Update README with new channel profile

### Scenario 3: Implement a New Scheduling Strategy

Compare scheduled cost vs some alternative (e.g., round-robin, first-fit). The verifier ensures no violations; compare total costs to validate correctness.

### Scenario 4: Debug a Failing Transaction

Check:
1. Is it marked `failed` in `submission.json`?
2. Run `verify()` locally; check for deadline violations or capacity overflow
3. Print `urgency_score()` for the transaction to confirm priority in the queue
4. Check channel availability at the transaction's `arrival_time`

---

## Key Metrics & Constants

| Constant | Value | Domain |
|----------|-------|--------|
| P (delay factor) | 0.001 | Cost function |
| F (failure factor) | 0.5 | Cost function |
| Search horizon | 2000 | `ChannelTracker.earliest_slot()` |
| Channel_F latency | 1 min | Fast channel |
| Channel_S latency | 3 min | Standard channel |
| Channel_B latency | 10 min | Bulk channel |

---

## Anti-Patterns to Avoid

❌ **Modifying tracker without booking:** Call `ChannelTracker.book()` after `earliest_slot()` to avoid double-booking  
❌ **Ignoring deadlines:** Always check `start_time ≤ arrival_time + max_delay`  
❌ **Not respecting capacity:** Use `concurrent_at()` for **every minute** in the latency window  
❌ **Assuming failure is cheap:** Failure penalty is often larger than scheduling cost; only fail when absolutely necessary  
❌ **Ignoring outages:** Outage windows are checked in `_is_outage()`; verify they're passed correctly  

---

## Suggested First Tasks

1. **Understand the urgency score:** Print scores for all transactions; verify they align with business logic
2. **Trace a single transaction:** Add debug prints to `select_best_channel()` to see why a transaction chose its channel
3. **Run with edge cases:** 
   - All high-priority transactions (should use fast channel)
   - All low-priority, low-value transactions (should use bulk channel)
   - Channel outage: verify rerouting works
   - Fee spike: verify cost trade-off works
4. **Check verification:** Intentionally create a bad schedule and confirm `verify()` catches it

---

## Quick Reference: Commands & Patterns

```python
# Compute urgency
score = urgency_score(tx)

# Track channel usage
tracker = ChannelTracker(outage={"channel_id": "Channel_F", "start": 0, "end": 100})

# Find a free slot
slot = tracker.earliest_slot("Channel_F", arrival_time)

# Book a slot
tracker.book("Channel_F", slot)

# Check concurrent load at time t
load = tracker.concurrent_at("Channel_F", t)

# Compute cost
cost = CHANNELS["Channel_F"]["fee"] + delay_penalty(100, 5)

# Compute failure cost
fail_cost = failure_penalty(100)

# Parse transactions
txs = parse_transactions("transactions.csv")

# Run scheduler
assignments = schedule(txs, outage=None, channel_fees=None)

# Verify
verify(assignments, {tx["tx_id"]: tx for tx in txs})

# Compute total cost
total = compute_total_cost(assignments, {tx["tx_id"]: tx for tx in txs})
```
