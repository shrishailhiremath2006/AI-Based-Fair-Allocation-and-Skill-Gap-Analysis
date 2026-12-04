"""API routes for Fair Candidate-to-Role Allocation and Fairness Auditing."""

from fastapi import APIRouter, Depends, HTTPException

from lib.allocation import SAMPLE_ALLOCATION_INPUT, run_fair_allocation
from lib.auth import current_user
from lib.db import db
from models.schemas import (
    AllocationOut,
    AllocationRunRequest,
    AllocationRunSummary,
    _now,
    _uid,
)

router = APIRouter(prefix="/allocations", tags=["allocations"])


@router.get("/sample")
async def get_sample_allocation():
    """Return a realistic multi-cohort candidate & role pool for instant fair-allocation testing."""
    return SAMPLE_ALLOCATION_INPUT


@router.post("/run", response_model=AllocationOut)
async def run_allocation(payload: AllocationRunRequest, user: dict = Depends(current_user)):
    """Execute blind skill-gap evaluation + capacity-constrained fair matching + parity audit."""
    if payload.fairness_mode not in ("strict_merit", "balanced_parity"):
        raise HTTPException(status_code=422, detail="fairness_mode must be 'strict_merit' or 'balanced_parity'")

    result = run_fair_allocation(
        candidates=[c.model_dump() for c in payload.candidates],
        roles=[r.model_dump() for r in payload.roles],
        blind_mode=payload.blind_mode,
        fairness_mode=payload.fairness_mode,
        min_score=payload.min_score,
    )

    doc = AllocationOut(id=_uid(), created_at=_now(), **result)
    record = doc.model_dump()
    record["user_id"] = user["id"]
    record["candidate_count"] = len(payload.candidates)
    record["role_count"] = len(payload.roles)
    await db.allocations.insert_one(record)
    return doc


@router.get("", response_model=list[AllocationRunSummary])
async def list_allocations(user: dict = Depends(current_user)):
    """List saved fair allocation runs for the current user, newest first."""
    docs = await db.allocations.find({"user_id": user["id"]}).sort("created_at", -1).to_list(50)
    out = []
    for d in docs:
        fm = d.get("fairness_metrics", {})
        out.append(
            AllocationRunSummary(
                id=d["id"],
                created_at=d["created_at"],
                candidate_count=d.get("candidate_count", 0),
                role_count=d.get("role_count", 0),
                assigned_count=len(d.get("assignments", [])),
                average_match_score=fm.get("average_match_score", 0.0),
                jains_fairness_index=fm.get("jains_fairness_index", 1.0),
                parity_status=fm.get("parity_status", "SINGLE_COHORT"),
                fairness_mode=fm.get("fairness_mode", "balanced_parity"),
                blind_mode=fm.get("blind_mode", True),
            )
        )
    return out


@router.get("/{allocation_id}", response_model=AllocationOut)
async def get_allocation(allocation_id: str, user: dict = Depends(current_user)):
    doc = await db.allocations.find_one({"id": allocation_id, "user_id": user["id"]})
    if not doc:
        raise HTTPException(status_code=404, detail="Allocation run not found")
    return AllocationOut(**doc)
