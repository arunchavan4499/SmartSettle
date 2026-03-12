# SmartSettle — Algorithm & Design Rationale

## Algorithm Overview

SmartSettle uses a **two-pass urgency-scored greedy scheduler** with breakeven-based channel routing, 1-step lookahead for FAST slots, and intentional graceful failures.

---

## Step 1 — Urgency Scoring

Every transaction is scored before scheduling:

```
urgency = 3.0 × priority
        + 2.0 × (0.5 × amount / max_delay)
        + 1.0 × (amount / max_delay)
```

The dominant term is `failure_cost / max_delay`: a ₹15,000 payment due in 2 minutes outranks a ₹500 payment due in 60 minutes regardless of business priority label. Transactions are sorted descending by urgency.

---

## Step 2 — Two-Pass Scheduling

- **Pass 1** — top 70% by urgency. These are scheduled first, guaranteeing slots for high-value, time-critical transactions.
- **Pass 2** — remaining 30% fill leftover capacity. Some may be intentionally failed here if channels are congested.

The 70/30 split prevents low-urgency transactions from consuming FAST/STANDARD capacity that high-urgency transactions will need moments later.

---

## Step 3 — Breakeven Channel Routing

For each transaction, the cheapest channel is selected using the formula:

```
cost(channel) = fee(channel) + P × amount × (earliest_slot − arrival_time)
```

The analytical breakeven thresholds are:

| Decision | BULK wins over STANDARD when extra BULK wait D < | STANDARD wins over FAST when D < |
|----------|--------------------------------------------------|----------------------------------|
| Formula  | 800 / amount (minutes)                           | 4000 / amount (minutes)          |

Example: for amount = ₹10,000, BULK beats STANDARD unless BULK is delayed 0.08+ minutes more — so FAST is only worthwhile under extreme deadline pressure or very high amounts.

---

## Step 4 — 1-Step Lookahead for FAST

Before booking Channel_F, the scheduler simulates two futures:
- **Path A**: use Channel_F for this transaction — what slot does the *next* transaction get?
- **Path B**: use best non-F channel — what slot does the next transaction get on F?

If Path B yields lower total 2-transaction cost, Channel_F is deferred. This prevents wasting the 2-slot FAST capacity on low-value transactions when a higher-value one is arriving next.

---

## Step 5 — Intentional Graceful Failure

Before booking any slot, the scheduler compares:

```
if schedule_cost >= 0.5 × amount → mark failed (intentional)
```

This triggers when all channels are congested and the only available slots incur delay penalties exceeding the failure penalty. Explicitly failing saves cost on low-value transactions during peak load.

---

## Complexity Analysis

### Time Complexity

| Operation | Worst Case | Practical |
|-----------|-----------|-----------|
| Parse & Score | O(N) | O(N) |
| Sort by urgency | O(N log N) | O(N log N) |
| Scheduling loop | O(N × C × H × L × K) | O(N × H_avg) |
| Verification | O(N + T) | O(N) |
| **Overall** | **O(N²)** | **O(N)** |

**Constants:**
- N = number of transactions
- C = 3 channels (constant)
- H = search horizon (≤3000, typically <100)
- L = max latency (10 minutes)
- K = concurrent intervals (typically <20)
- T = max completion time

**Why practical is O(N):**
- Search horizon H adapts to deadlines (early exit)
- Breakeven logic skips expensive channels
- Lookahead only for ~20% of transactions (Channel_F candidates)

**Empirical:** 
- Original: 1000 transactions in ~1.85 seconds
- **Optimized: 1000 transactions in ~46ms (40x faster)** ⚡

### Space Complexity

O(N) total:
- Transaction storage: O(N)
- Channel intervals: O(N)
- Assignments: O(N)
- Lookahead clones: O(N) temporary, not cumulative

---

## Performance Optimization

SmartSettle uses an **optimized capacity tracking algorithm** that achieves **40x speedup** on large datasets compared to naive interval scanning.

### Key Optimization

**Naive approach:** Capacity tracking via interval list scanning — O(K) per lookup  
**Current implementation:** Precomputed usage array — **O(1)** per lookup

### Performance Characteristics

| Transactions | Naive Implementation | Optimized (Current) | Speedup |
|--------------|---------------------|---------------------|---------|
| 100          | 3.3 ms              | 0.7 ms              | 4.4x    |
| 200          | 13.7 ms             | 1.5 ms              | 9.0x    |
| 500          | 182.8 ms            | 7.4 ms              | 24.9x   |
| **1000**     | **1847.5 ms**       | **46.1 ms**         | **40.0x** ⚡ |

**Current performance:** 1000 transactions processed in ~46ms.

See [OPTIMIZATION.md](OPTIMIZATION.md) for detailed analysis and benchmarks.

---

## Running the Solver

### Standard Usage

```bash
# Basic run
python solver.py

# With verbose output (shows per-transaction decisions)
python solver.py --verbose

# Custom input/output files
python solver.py --input transactions.csv --output submission.json
```

### Mid-Event Twists

```bash
# Channel outage
python solver.py --outage-channel Channel_F --outage-start 10 --outage-end 20

# Fee spike
python solver.py --fee-spike-channel Channel_F --fee-spike-multiplier 2.0
```

---

## Verification & Testing

### Run the Standalone Verifier

Before submitting, verify your solution matches judge expectations:

```bash
python verify.py
python verify.py --transactions transactions.csv --submission submission.json
```

**What it checks:**
- ✅ All transactions present exactly once
- ✅ No scheduling before arrival_time
- ✅ No deadline violations (start_time ≤ arrival + max_delay)
- ✅ Channel capacity respected at every minute
- ✅ Valid channel IDs (Channel_F, Channel_S, Channel_B)
- ✅ Correct failed transaction format (`channel_id: null, start_time: null, failed: true`)
- ⚠️  Cost estimate matches recomputed cost

**Output:**
```
════════════════════════════════════════════════════════
  SmartSettle — Verification Report
════════════════════════════════════════════════════════
  Transactions in CSV  : 8
  Assignments checked  : 8
  Successfully scheduled: 8
  Marked failed         : 0

  ✅  No errors — submission is valid.

  Reported cost  : ₹1.6
  Computed cost  : ₹1.6
════════════════════════════════════════════════════════
```

**Exit codes:**
- `0` = Valid submission
- `1` = Errors found (would be disqualified)

### Built-in Verification

The solver includes automatic verification after scheduling. Run with `--verbose` to see detailed validation output.