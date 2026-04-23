"""
LEC Intelligence OS — Agent State Schema
Pydantic v2. Single source of truth for all agent state.
"""
from __future__ import annotations

import uuid
from datetime import datetime
from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, Field


class QueryClassification(str, Enum):
    FACTUAL       = "factual"
    ANALYTICAL    = "analytical"
    COMPUTATIONAL = "computational"
    COMPOSITIONAL = "compositional"


class AgentStatus(str, Enum):
    RUNNING         = "running"
    SUCCESS         = "success"
    DEGRADED        = "degraded"
    BUDGET_EXCEEDED = "budget_exceeded"
    FAILED          = "failed"


class PlanStep(BaseModel):
    step_id:          int
    description:      str
    tool:             str
    input_params:     dict[str, Any]
    depends_on:       list[int] = Field(default_factory=list)
    can_parallel:     bool      = False
    estimated_tokens: int       = 500


class ToolResult(BaseModel):
    tool_name:   str
    step_id:     int
    status:      Literal["success", "error", "timeout", "budget_exceeded"]
    output:      str | None  = None
    error:       str | None  = None
    latency_ms:  float
    tokens_used: int         = 0
    cost_usd:    float       = 0.0
    retry_count: int         = 0
    metadata:    dict | None = None
    timestamp:   datetime    = Field(default_factory=datetime.utcnow)


class ReflectionResult(BaseModel):
    complete:   bool
    gaps:       list[str] = Field(default_factory=list)
    confidence: float     = 0.0
    reasoning:  str       = ""


class AgentState(BaseModel):
    # Identity
    session_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    query:      str

    # Classification
    query_classification: QueryClassification | None = None
    extracted_entities:   list[str]                  = Field(default_factory=list)

    # Planning
    plan:         list[PlanStep] = Field(default_factory=list)
    plan_summary: str            = ""

    # Execution
    tool_results:      list[ToolResult] = Field(default_factory=list)
    call_fingerprints: set[str]         = Field(default_factory=set)
    tool_result_cache: dict[str, str]   = Field(default_factory=dict)

    # Observation & Reflection
    observations:      str                     = ""
    reflection:        str                     = ""
    reflection_result: ReflectionResult | None = None

    # Output
    final_answer:     str | None = None
    confidence_score: float      = 0.0

    # Control
    iterations:      int         = 0
    max_iterations:  int         = 5
    status:          AgentStatus = AgentStatus.RUNNING
    budget_exceeded: bool        = False
    execution_mode:  str         = "sequential"   # "sequential" | "parallel" | "mixed"

    # Budget
    budget_cap_usd:       float = 0.50
    budget_remaining_usd: float = 0.50
    total_tokens:         int   = 0
    total_cost_usd:       float = 0.0

    # Timing
    created_at:   datetime        = Field(default_factory=datetime.utcnow)
    completed_at: datetime | None = None

    # Ablation
    prompt_version: str = "B"

    model_config = {"arbitrary_types_allowed": True}


class StepRecord(BaseModel):
    step_id: int
    tool:    str
    input:   str
    result:  ToolResult