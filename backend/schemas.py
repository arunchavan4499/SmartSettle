"""
Pydantic schemas for SmartSettle API

Defines request/response models for all endpoints.
"""

from pydantic import BaseModel, Field, field_validator
from typing import Optional, Dict, List, Literal
from enum import Enum


# ── Enums ─────────────────────────────────────────────────────────────────────

class ChannelID(str, Enum):
    """Valid channel identifiers."""
    CHANNEL_F = "Channel_F"
    CHANNEL_S = "Channel_S"
    CHANNEL_B = "Channel_B"


# ── Channel Metadata Schemas ──────────────────────────────────────────────────

class ChannelInfo(BaseModel):
    """Channel configuration details."""
    fee: float = Field(..., description="Transaction fee in currency units", ge=0)
    capacity: int = Field(..., description="Maximum concurrent transactions", ge=1)
    latency: int = Field(..., description="Settlement time in minutes", ge=1)
    
    model_config = {
        "json_schema_extra": {
            "example": {
                "fee": 5.00,
                "capacity": 2,
                "latency": 1
            }
        }
    }


class ChannelsResponse(BaseModel):
    """Response for GET /api/channels."""
    channels: Dict[str, ChannelInfo] = Field(
        ..., 
        description="Map of channel IDs to their configurations"
    )
    
    model_config = {
        "json_schema_extra": {
            "example": {
                "channels": {
                    "Channel_F": {"fee": 5.00, "capacity": 2, "latency": 1},
                    "Channel_S": {"fee": 1.00, "capacity": 4, "latency": 3},
                    "Channel_B": {"fee": 0.20, "capacity": 10, "latency": 10}
                }
            }
        }
    }


# ── Schedule Request/Response Schemas ─────────────────────────────────────────

class OutageConfig(BaseModel):
    """Channel outage configuration."""
    channel: ChannelID = Field(..., description="Channel experiencing outage")
    start: int = Field(..., description="Outage start time (minutes)", ge=0)
    end: int = Field(..., description="Outage end time (minutes)", ge=0)
    
    @field_validator('end')
    @classmethod
    def end_after_start(cls, v: int, info) -> int:
        if 'start' in info.data and v <= info.data['start']:
            raise ValueError('end must be greater than start')
        return v
    
    model_config = {
        "json_schema_extra": {
            "example": {
                "channel": "Channel_F",
                "start": 100,
                "end": 200
            }
        }
    }


class FeeSpikeConfig(BaseModel):
    """Fee spike configuration."""
    channel: ChannelID = Field(..., description="Channel with fee spike")
    multiplier: float = Field(..., description="Fee multiplier", gt=0, le=100)
    
    model_config = {
        "json_schema_extra": {
            "example": {
                "channel": "Channel_F",
                "multiplier": 3.0
            }
        }
    }


class ScheduleOptions(BaseModel):
    """Optional configuration for scheduling."""
    outage: Optional[OutageConfig] = Field(
        None, 
        description="Channel outage configuration"
    )
    fee_spike: Optional[FeeSpikeConfig] = Field(
        None, 
        description="Fee spike configuration"
    )
    verbose: bool = Field(
        False, 
        description="Include detailed scheduling decisions in response"
    )
    
    model_config = {
        "json_schema_extra": {
            "example": {
                "outage": {
                    "channel": "Channel_F",
                    "start": 100,
                    "end": 200
                },
                "fee_spike": {
                    "channel": "Channel_S",
                    "multiplier": 2.0
                },
                "verbose": False
            }
        }
    }


class TransactionAssignment(BaseModel):
    """Assignment of a transaction to a channel."""
    tx_id: str = Field(..., description="Transaction ID")
    channel_id: Optional[str] = Field(
        None, 
        description="Assigned channel ID (null if failed)"
    )
    start_time: Optional[int] = Field(
        None, 
        description="Scheduled start time in minutes (null if failed)"
    )
    failed: Optional[bool] = Field(
        None, 
        description="True if transaction failed (intentional or deadline miss)"
    )
    
    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "tx_id": "T1",
                    "channel_id": "Channel_B",
                    "start_time": 0
                },
                {
                    "tx_id": "T9",
                    "channel_id": None,
                    "start_time": None,
                    "failed": True
                }
            ]
        }
    }


class ScheduleStats(BaseModel):
    """Statistics about the scheduling result."""
    total_transactions: int = Field(..., description="Total number of transactions", ge=0)
    scheduled: int = Field(..., description="Successfully scheduled transactions", ge=0)
    failed: int = Field(..., description="Failed transactions", ge=0)
    channel_usage: Dict[str, int] = Field(
        ..., 
        description="Number of transactions per channel"
    )
    avg_delay: float = Field(
        ..., 
        description="Average delay (start_time - arrival_time) in minutes",
        ge=0
    )
    total_fee_cost: float = Field(
        ...,
        description="Total channel fees",
        ge=0
    )
    total_delay_cost: float = Field(
        ...,
        description="Total delay penalties",
        ge=0
    )
    total_failure_cost: float = Field(
        ...,
        description="Total failure penalties",
        ge=0
    )
    
    model_config = {
        "json_schema_extra": {
            "example": {
                "total_transactions": 8,
                "scheduled": 8,
                "failed": 0,
                "channel_usage": {
                    "Channel_F": 0,
                    "Channel_S": 0,
                    "Channel_B": 8
                },
                "avg_delay": 0.0,
                "total_fee_cost": 1.60,
                "total_delay_cost": 0.0,
                "total_failure_cost": 0.0
            }
        }
    }


class ScheduleResponse(BaseModel):
    """Response for POST /api/schedule."""
    assignments: List[TransactionAssignment] = Field(
        ..., 
        description="List of transaction assignments"
    )
    total_system_cost_estimate: float = Field(
        ..., 
        description="Total system cost (fees + delay penalties + failure penalties)",
        ge=0
    )
    stats: ScheduleStats = Field(
        ..., 
        description="Summary statistics"
    )
    processing_time_ms: Optional[float] = Field(
        None,
        description="Time taken to process (milliseconds)",
        ge=0
    )
    
    model_config = {
        "json_schema_extra": {
            "example": {
                "assignments": [
                    {"tx_id": "T1", "channel_id": "Channel_B", "start_time": 0},
                    {"tx_id": "T2", "channel_id": "Channel_B", "start_time": 1}
                ],
                "total_system_cost_estimate": 1.6,
                "stats": {
                    "total_transactions": 8,
                    "scheduled": 8,
                    "failed": 0,
                    "channel_usage": {"Channel_F": 0, "Channel_S": 0, "Channel_B": 8},
                    "avg_delay": 0.0
                },
                "processing_time_ms": 2.5
            }
        }
    }


# ── Verify Request/Response Schemas ───────────────────────────────────────────

class VerificationError(BaseModel):
    """Single verification error."""
    type: Literal[
        "duplicate", 
        "unknown_tx", 
        "invalid_channel", 
        "before_arrival", 
        "deadline_miss", 
        "capacity_violation",
        "missing_transaction",
        "cost_mismatch"
    ] = Field(..., description="Error type")
    message: str = Field(..., description="Human-readable error message")
    tx_id: Optional[str] = Field(None, description="Related transaction ID")
    
    model_config = {
        "json_schema_extra": {
            "example": {
                "type": "capacity_violation",
                "message": "Channel_F capacity violated at t=50: 3 > 2",
                "tx_id": "T42"
            }
        }
    }


class VerifyResponse(BaseModel):
    """Response for POST /api/verify."""
    valid: bool = Field(..., description="True if submission is valid")
    errors: List[VerificationError] = Field(
        ..., 
        description="List of validation errors (empty if valid)"
    )
    transactions_count: int = Field(..., description="Total transactions in CSV", ge=0)
    assignments_count: int = Field(..., description="Total assignments in JSON", ge=0)
    scheduled_count: int = Field(..., description="Successfully scheduled", ge=0)
    failed_count: int = Field(..., description="Failed transactions", ge=0)
    reported_cost: float = Field(..., description="Cost from submission.json", ge=0)
    computed_cost: float = Field(..., description="Recomputed cost", ge=0)
    cost_match: bool = Field(..., description="True if costs match within tolerance")
    
    model_config = {
        "json_schema_extra": {
            "example": {
                "valid": True,
                "errors": [],
                "transactions_count": 8,
                "assignments_count": 8,
                "scheduled_count": 8,
                "failed_count": 0,
                "reported_cost": 1.6,
                "computed_cost": 1.6,
                "cost_match": True
            }
        }
    }


# ── Health Check Schema ───────────────────────────────────────────────────────

class HealthResponse(BaseModel):
    """Response for GET /api/health."""
    status: Literal["ok", "degraded", "error"] = Field(
        ..., 
        description="Service health status"
    )
    version: str = Field(..., description="API version")
    solver_available: bool = Field(
        ..., 
        description="Whether solver module is loaded successfully"
    )
    
    model_config = {
        "json_schema_extra": {
            "example": {
                "status": "ok",
                "version": "1.0.0",
                "solver_available": True
            }
        }
    }


# ── Error Response Schema ─────────────────────────────────────────────────────

class ErrorResponse(BaseModel):
    """Standard error response."""
    error: str = Field(..., description="Error type")
    message: str = Field(..., description="Human-readable error message")
    details: Optional[Dict] = Field(None, description="Additional error context")
    
    model_config = {
        "json_schema_extra": {
            "example": {
                "error": "ValidationError",
                "message": "Invalid CSV format: missing required column 'tx_id'",
                "details": {"missing_columns": ["tx_id"]}
            }
        }
    }
