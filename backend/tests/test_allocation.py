"""Unit tests for the Fair Candidate-to-Role Allocation engine."""

from lib.allocation import (
    SAMPLE_ALLOCATION_INPUT,
    jains_fairness_index,
    run_fair_allocation,
)


def test_jains_fairness_index_bounds():
    assert jains_fairness_index([80.0, 80.0, 80.0]) == 1.0
    assert jains_fairness_index([]) == 1.0
    unequal = jains_fairness_index([100.0, 0.0])
    assert 0.49 <= unequal <= 0.51


def test_fair_allocation_optimal_matching_and_blind_labels():
    result = run_fair_allocation(
        candidates=SAMPLE_ALLOCATION_INPUT["candidates"],
        roles=SAMPLE_ALLOCATION_INPUT["roles"],
        blind_mode=True,
        fairness_mode="balanced_parity",
        min_score=25,
    )
    assignments = result["assignments"]
    metrics = result["fairness_metrics"]

    # 4 total open slots across 4 roles, 6 candidates
    assert len(assignments) == 4
    assert len(result["unassigned_candidates"]) == 2
    assert len(result["unfilled_roles"]) == 0

    # Blind mode masks labels as CAND-XX
    assert all(a["candidate_label"].startswith("CAND-") for a in assignments)
    assert metrics["blind_mode"] is True
    assert 0.9 <= metrics["jains_fairness_index"] <= 1.0
    assert metrics["disparate_impact_ratio"] >= 0.8
    assert metrics["parity_status"] == "FAIR_PARITY"

    # AI / RAG role should be allocated to Ananya Iyer (Python, LangChain, Vector DB, RAG)
    ai_assignment = next(a for a in assignments if a["role_id"] == "r1")
    assert ai_assignment["candidate_id"] == "c4"


def test_min_score_threshold_filters_unqualified():
    result = run_fair_allocation(
        candidates=[
            {"id": "c1", "name": "Alice", "group": "A", "experience_years": 1, "resume_text": "HTML CSS"},
        ],
        roles=[
            {"id": "r1", "title": "Kubernetes Architect", "slots": 1, "jd_text": "Kubernetes, Terraform, AWS, Go"},
        ],
        blind_mode=False,
        fairness_mode="strict_merit",
        min_score=50,
    )
    assert len(result["assignments"]) == 0
    assert len(result["unassigned_candidates"]) == 1
    assert len(result["unfilled_roles"]) == 1
    assert result["unfilled_roles"][0]["remaining_slots"] == 1


def test_balanced_parity_protects_underrepresented_cohort():
    # Group B candidate has slightly lower score (missing Docker) than Group A candidates
    candidates = [
        {"id": "a1", "name": "A1", "group": "Group A", "experience_years": 3, "resume_text": "Python, FastAPI, Docker"},
        {"id": "a2", "name": "A2", "group": "Group A", "experience_years": 3, "resume_text": "Python, FastAPI, Docker"},
        {"id": "b1", "name": "B1", "group": "Group B", "experience_years": 2, "resume_text": "Python, FastAPI"},
        {"id": "b2", "name": "B2", "group": "Group B", "experience_years": 1, "resume_text": "HTML, CSS"},
    ]
    roles = [
        {"id": "r1", "title": "Backend 1", "slots": 1, "jd_text": "Requirements: Python, FastAPI, Docker"},
        {"id": "r2", "title": "Backend 2", "slots": 1, "jd_text": "Requirements: Python, FastAPI, Docker"},
    ]
    merit_res = run_fair_allocation(candidates, roles, blind_mode=True, fairness_mode="strict_merit", min_score=40)
    assert {a["group"] for a in merit_res["assignments"]} == {"Group A"}

    parity_res = run_fair_allocation(candidates, roles, blind_mode=True, fairness_mode="balanced_parity", min_score=40)
    assigned_groups = {a["group"] for a in parity_res["assignments"]}
    assert assigned_groups == {"Group A", "Group B"}
    assert parity_res["fairness_metrics"]["parity_adjusted"] is True
    assert parity_res["fairness_metrics"]["parity_status"] == "FAIR_PARITY"
