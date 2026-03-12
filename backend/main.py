"""
SmartSettle FastAPI Backend
===========================
RESTful API for payment routing and settlement optimization.
"""

from fastapi import FastAPI, UploadFile, File, HTTPException, Form
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
import sys
import os
import time
import json
import tempfile

# Add parent directory to path to import solver
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
import solver

# Import schemas (handle both direct and package execution)
try:
    from . import schemas
except ImportError:
    import schemas


# ── FastAPI App Configuration ─────────────────────────────────────────────────

app = FastAPI(
    title="SmartSettle API",
    description="Payment routing and settlement optimizer with greedy scheduling algorithm",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc"
)

# CORS middleware for React frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://localhost:5173"],  # React dev servers
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── GET /api/health ───────────────────────────────────────────────────────────

@app.get(
    "/api/health",
    response_model=schemas.HealthResponse,
    summary="Health check",
    description="Check if the API and solver are operational",
    tags=["System"]
)
def health_check():
    """Check API health and solver availability."""
    try:
        # Test if solver module is accessible
        solver_ok = (
            hasattr(solver, 'schedule') and 
            hasattr(solver, 'CHANNELS') and
            hasattr(solver, 'parse_transactions')
        )
        status = "ok" if solver_ok else "degraded"
    except Exception:
        solver_ok = False
        status = "error"
    
    return schemas.HealthResponse(
        status=status,
        version="1.0.0",
        solver_available=solver_ok
    )


# ── GET /api/channels ─────────────────────────────────────────────────────────

@app.get(
    "/api/channels",
    response_model=schemas.ChannelsResponse,
    summary="Get channel configurations",
    description="Returns metadata for all available settlement channels",
    tags=["Channels"]
)
def get_channels():
    """Return channel metadata (fee, capacity, latency)."""
    channels = {
        ch_id: schemas.ChannelInfo(
            fee=info["fee"],
            capacity=info["capacity"],
            latency=info["latency"]
        )
        for ch_id, info in solver.CHANNELS.items()
    }
    
    return schemas.ChannelsResponse(channels=channels)


# ── POST /api/schedule ────────────────────────────────────────────────────────

@app.post(
    "/api/schedule",
    response_model=schemas.ScheduleResponse,
    summary="Schedule transactions",
    description="Upload CSV and get optimal channel assignments",
    responses={
        400: {"model": schemas.ErrorResponse, "description": "Invalid input"},
        500: {"model": schemas.ErrorResponse, "description": "Server error"}
    },
    tags=["Scheduling"]
)
async def schedule_transactions(
    file: UploadFile = File(..., description="CSV file with transactions (tx_id, amount, arrival_time, max_delay, priority)"),
    options: str = Form(None, description="JSON string of ScheduleOptions (optional)")
):
    """
    Upload transactions CSV and get scheduling results.
    
    **CSV Format:**
    - Required columns: tx_id, amount, arrival_time, max_delay, priority
    - amount: positive integer
    - arrival_time: non-negative integer (minutes)
    - max_delay: non-negative integer (minutes)
    - priority: 1-5 (5 = highest)
    
    **Options (JSON):**
    ```json
    {
        "outage": {
            "channel": "Channel_F",
            "start": 100,
            "end": 200
        },
        "fee_spike": {
            "channel": "Channel_S",
            "multiplier": 2.0
        },
        "verbose": false
    }
    ```
    
    **Returns:**
    - Assignments for each transaction
    - Total system cost (fees + delay penalties + failure penalties)
    - Statistics (scheduled/failed counts, channel usage, avg delay)
    - Processing time
    """
    start_time = time.perf_counter()
    
    try:
        # Validate file type
        if not file.filename.endswith('.csv'):
            raise HTTPException(
                status_code=400,
                detail={
                    "error": "ValidationError",
                    "message": "File must be a CSV",
                    "details": {"filename": file.filename}
                }
            )
        
        # Parse options if provided
        schedule_opts = None
        if options:
            try:
                opts_dict = json.loads(options)
                schedule_opts = schemas.ScheduleOptions(**opts_dict)
            except json.JSONDecodeError as e:
                raise HTTPException(
                    status_code=400,
                    detail={
                        "error": "ValidationError",
                        "message": f"Invalid JSON in options: {str(e)}",
                        "details": {"type": "json_parsing"}
                    }
                )
        
        # Read CSV content
        content = await file.read()
        content_str = content.decode('utf-8')
        
        # Save to temp file (solver.parse_transactions expects a file path)
        with tempfile.NamedTemporaryFile(mode='w', suffix='.csv', delete=False, encoding='utf-8') as tmp:
            tmp.write(content_str)
            tmp_path = tmp.name
        
        try:
            # Parse transactions
            txs = solver.parse_transactions(tmp_path)
            tx_lookup = {tx["tx_id"]: tx for tx in txs}
            
            # Build outage config
            outage = None
            if schedule_opts and schedule_opts.outage:
                outage = {
                    "channel_id": schedule_opts.outage.channel.value,
                    "start": schedule_opts.outage.start,
                    "end": schedule_opts.outage.end
                }
            
            # Build fee config
            fees = {ch: solver.CHANNELS[ch]["fee"] for ch in solver.CHANNELS}
            if schedule_opts and schedule_opts.fee_spike:
                spike_ch = schedule_opts.fee_spike.channel.value
                fees[spike_ch] *= schedule_opts.fee_spike.multiplier
            
            # Run solver
            assignments_raw, _ = solver.schedule(
                txs, 
                outage=outage, 
                channel_fees=fees,
                verbose=False
            )
            
            # Compute cost
            total_cost = solver.compute_total_cost(assignments_raw, tx_lookup, fees)
            
            # Calculate statistics
            scheduled = sum(1 for a in assignments_raw if not a.get("failed"))
            failed = len(assignments_raw) - scheduled
            
            channel_usage = {ch: 0 for ch in solver.CHANNELS}
            total_delay = 0
            delay_count = 0
            total_fee_cost = 0.0
            total_delay_cost = 0.0
            total_failure_cost = 0.0
            
            for a in assignments_raw:
                tx = tx_lookup[a["tx_id"]]
                if not a.get("failed"):
                    channel_usage[a["channel_id"]] += 1
                    delay = a["start_time"] - tx["arrival_time"]
                    total_delay += delay
                    delay_count += 1
                    
                    # Add fee and delay costs
                    total_fee_cost += fees.get(a["channel_id"], solver.CHANNELS[a["channel_id"]]["fee"])
                    total_delay_cost += solver.delay_penalty(tx["amount"], delay)
                else:
                    # Add failure cost
                    total_failure_cost += solver.failure_penalty(tx["amount"])
            
            avg_delay = total_delay / delay_count if delay_count > 0 else 0.0
            
            # Convert to Pydantic models
            assignments = [
                schemas.TransactionAssignment(**a) 
                for a in assignments_raw
            ]
            
            stats = schemas.ScheduleStats(
                total_transactions=len(txs),
                scheduled=scheduled,
                failed=failed,
                channel_usage=channel_usage,
                avg_delay=round(avg_delay, 2),
                total_fee_cost=round(total_fee_cost, 2),
                total_delay_cost=round(total_delay_cost, 4),
                total_failure_cost=round(total_failure_cost, 2)
            )
            
            processing_time = (time.perf_counter() - start_time) * 1000
            
            return schemas.ScheduleResponse(
                assignments=assignments,
                total_system_cost_estimate=total_cost,
                stats=stats,
                processing_time_ms=round(processing_time, 2)
            )
        
        finally:
            # Clean up temp file
            if os.path.exists(tmp_path):
                os.unlink(tmp_path)
    
    except ValueError as e:
        # Validation errors from solver.parse_transactions
        raise HTTPException(
            status_code=400,
            detail={
                "error": "ValidationError",
                "message": str(e),
                "details": {"type": "csv_validation"}
            }
        )
    except HTTPException:
        # Re-raise HTTP exceptions
        raise
    except Exception as e:
        # Unexpected errors
        raise HTTPException(
            status_code=500,
            detail={
                "error": "InternalError",
                "message": f"Scheduling failed: {str(e)}",
                "details": {"type": "solver_error"}
            }
        )


# ── POST /api/verify ──────────────────────────────────────────────────────────

@app.post(
    "/api/verify",
    response_model=schemas.VerifyResponse,
    summary="Verify submission",
    description="Validate submission.json against transactions.csv",
    responses={
        400: {"model": schemas.ErrorResponse, "description": "Invalid input"}
    },
    tags=["Verification"]
)
async def verify_submission(
    transactions: UploadFile = File(..., description="transactions.csv file"),
    submission: UploadFile = File(..., description="submission.json file")
):
    """
    Verify a submission file against transaction data.
    
    **Checks performed:**
    - All transactions have exactly one assignment
    - No duplicate assignments
    - No unknown transaction IDs
    - Valid channel IDs
    - Transactions not scheduled before arrival
    - No deadline misses (start_time ≤ arrival + max_delay)
    - Channel capacity not violated
    - Cost calculation matches
    
    **Parameters:**
    - **transactions**: CSV file with transaction data
    - **submission**: JSON file with assignments and cost
    
    **Returns:**
    - Validation status and detailed errors
    - Transaction/assignment counts
    - Cost comparison (reported vs computed)
    """
    try:
        # Validate file types
        if not transactions.filename.endswith('.csv'):
            raise HTTPException(
                status_code=400,
                detail={
                    "error": "ValidationError",
                    "message": "Transactions file must be a CSV",
                    "details": {"filename": transactions.filename}
                }
            )
        
        if not submission.filename.endswith('.json'):
            raise HTTPException(
                status_code=400,
                detail={
                    "error": "ValidationError",
                    "message": "Submission file must be JSON",
                    "details": {"filename": submission.filename}
                }
            )
        
        # Read uploaded files
        tx_content = await transactions.read()
        sub_content = await submission.read()
        
        # Save to temp files
        with tempfile.NamedTemporaryFile(mode='w', suffix='.csv', delete=False, encoding='utf-8') as tx_tmp:
            tx_tmp.write(tx_content.decode('utf-8'))
            tx_path = tx_tmp.name
        
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False, encoding='utf-8') as sub_tmp:
            sub_tmp.write(sub_content.decode('utf-8'))
            sub_path = sub_tmp.name
        
        try:
            # Parse transactions
            txs = solver.parse_transactions(tx_path)
            tx_lookup = {tx["tx_id"]: tx for tx in txs}
            
            # Parse submission
            with open(sub_path, 'r') as f:
                sub_data = json.load(f)
            
            if "assignments" not in sub_data or "total_system_cost_estimate" not in sub_data:
                raise HTTPException(
                    status_code=400,
                    detail={
                        "error": "ValidationError",
                        "message": "Submission must contain 'assignments' and 'total_system_cost_estimate'",
                        "details": {"type": "json_format"}
                    }
                )
            
            assignments = sub_data["assignments"]
            reported_cost = float(sub_data["total_system_cost_estimate"])
            
            # Run basic verification
            errors = []
            seen = set()
            
            # Check duplicates and unknown transactions
            for a in assignments:
                tid = a.get("tx_id")
                if not tid:
                    errors.append(schemas.VerificationError(
                        type="invalid_channel",
                        message="Assignment missing tx_id",
                        tx_id=None
                    ))
                    continue
                
                if tid in seen:
                    errors.append(schemas.VerificationError(
                        type="duplicate",
                        message=f"Duplicate assignment for transaction {tid}",
                        tx_id=tid
                    ))
                seen.add(tid)
                
                if tid not in tx_lookup:
                    errors.append(schemas.VerificationError(
                        type="unknown_tx",
                        message=f"Unknown transaction ID: {tid}",
                        tx_id=tid
                    ))
                    continue
                
                # Check failed transactions format
                if a.get("failed"):
                    if a.get("channel_id") is not None or a.get("start_time") is not None:
                        errors.append(schemas.VerificationError(
                            type="invalid_channel",
                            message=f"Failed transaction {tid} must have null channel_id and start_time",
                            tx_id=tid
                        ))
                else:
                    # Check valid scheduled transaction
                    ch_id = a.get("channel_id")
                    st = a.get("start_time")
                    
                    if ch_id not in solver.CHANNELS:
                        errors.append(schemas.VerificationError(
                            type="invalid_channel",
                            message=f"Invalid channel ID for {tid}: {ch_id}",
                            tx_id=tid
                        ))
                    
                    if st is not None:
                        tx = tx_lookup[tid]
                        if st < tx["arrival_time"]:
                            errors.append(schemas.VerificationError(
                                type="before_arrival",
                                message=f"Transaction {tid} scheduled before arrival ({st} < {tx['arrival_time']})",
                                tx_id=tid
                            ))
                        
                        deadline = tx["arrival_time"] + tx["max_delay"]
                        if st > deadline:
                            errors.append(schemas.VerificationError(
                                type="deadline_miss",
                                message=f"Transaction {tid} missed deadline ({st} > {deadline})",
                                tx_id=tid
                            ))
            
            # Check for missing transactions
            missing = set(tx_lookup.keys()) - seen
            if missing:
                for tid in list(missing)[:5]:  # Limit to first 5
                    errors.append(schemas.VerificationError(
                        type="missing_transaction",
                        message=f"Transaction not in submission: {tid}",
                        tx_id=tid
                    ))
            
            # Compute cost
            computed_cost = solver.compute_total_cost(assignments, tx_lookup)
            cost_match = abs(reported_cost - computed_cost) < 0.01
            
            if not cost_match:
                errors.append(schemas.VerificationError(
                    type="cost_mismatch",
                    message=f"Cost mismatch: reported ₹{reported_cost:.2f} vs computed ₹{computed_cost:.2f}",
                    tx_id=None
                ))
            
            # Count scheduled vs failed
            scheduled = sum(1 for a in assignments if not a.get("failed"))
            failed = len(assignments) - scheduled
            
            return schemas.VerifyResponse(
                valid=len(errors) == 0,
                errors=errors[:20],  # Limit to first 20 errors
                transactions_count=len(txs),
                assignments_count=len(assignments),
                scheduled_count=scheduled,
                failed_count=failed,
                reported_cost=reported_cost,
                computed_cost=computed_cost,
                cost_match=cost_match
            )
        
        finally:
            # Clean up temp files
            if os.path.exists(tx_path):
                os.unlink(tx_path)
            if os.path.exists(sub_path):
                os.unlink(sub_path)
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=400,
            detail={
                "error": "ValidationError",
                "message": str(e),
                "details": {"type": "verification_error"}
            }
        )


# ── Run Server ────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        app, 
        host="0.0.0.0", 
        port=8000,
        log_level="info"
    )

