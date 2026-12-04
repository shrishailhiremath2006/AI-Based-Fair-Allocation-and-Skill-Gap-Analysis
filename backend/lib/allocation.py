"""Fair candidate-to-role allocation engine with blind scoring and equity auditing.

Combines deterministic skill-gap analysis with capacity-constrained bipartite
matching, demographic/cohort parity auditing, and Jain's Fairness Index.
"""

from __future__ import annotations

from collections import Counter, defaultdict

from lib.engine import analyze, extract_skills


def _max_weight_bipartite_match(weights: list[list[float]]) -> list[tuple[int, int]]:
    """Optimal max-weight bipartite matching via rectangular Hungarian algorithm.

    Rows = candidates (n), Cols = expanded role slots (m).
    Negative weights (-1e9) represent disallowed edges (e.g., below min_score).
    Returns matched (row_idx, col_idx) pairs with positive/valid edge weight.
    """
    n = len(weights)
    m = len(weights[0]) if n > 0 else 0
    if n == 0 or m == 0:
        return []

    transposed = False
    if n > m:
        # Ensure rows <= cols for standard O(n^2 * m) Hungarian formulation
        weights = [[weights[r][c] for r in range(n)] for c in range(m)]
        n, m = m, n
        transposed = True

    # Convert to minimization over non-negative costs; disallow invalid edges via huge penalty
    INF = 10**9
    max_w = max((w for row in weights for w in row if w > -INF / 2), default=0.0)
    cost = [
        [(max_w - w) if w > -INF / 2 else INF for w in row]
        for row in weights
    ]

    # 1-indexed Hungarian algorithm (Jonker-Volgenant / Kuhn-Munkres style)
    u = [0.0] * (n + 1)
    v = [0.0] * (m + 1)
    p = [0] * (m + 1)
    way = [0] * (m + 1)

    for i in range(1, n + 1):
        p[0] = i
        j0 = 0
        minv = [float("inf")] * (m + 1)
        used = [False] * (m + 1)
        while True:
            used[j0] = True
            i0 = p[j0]
            delta = float("inf")
            j1 = 0
            for j in range(1, m + 1):
                if not used[j]:
                    cur = cost[i0 - 1][j - 1] - u[i0] - v[j]
                    if cur < minv[j]:
                        minv[j] = cur
                        way[j] = j0
                    if minv[j] < delta:
                        delta = minv[j]
                        j1 = j
            for j in range(m + 1):
                if used[j]:
                    u[p[j]] += delta
                    v[j] -= delta
                else:
                    minv[j] -= delta
            j0 = j1
            if p[j0] == 0:
                break
        while True:
            j1 = way[j0]
            p[j0] = p[j1]
            j0 = j1
            if j0 == 0:
                break

    pairs: list[tuple[int, int]] = []
    for j in range(1, m + 1):
        if p[j] > 0:
            r_idx, c_idx = p[j] - 1, j - 1
            if weights[r_idx][c_idx] > -INF / 2:
                pairs.append((c_idx, r_idx) if transposed else (r_idx, c_idx))
    return pairs


def jains_fairness_index(values: list[float]) -> float:
    """Compute Jain's Fairness Index in [0.0, 1.0]; 1.0 means perfectly equal."""
    if not values:
        return 1.0
    total = sum(values)
    sq_sum = sum(v * v for v in values)
    if sq_sum == 0:
        return 1.0
    return round((total * total) / (len(values) * sq_sum), 3)


def run_fair_allocation(
    candidates: list[dict],
    roles: list[dict],
    blind_mode: bool = True,
    fairness_mode: str = "balanced_parity",
    min_score: int = 0,
) -> dict:
    """Allocate candidates to roles fairly using blind skill-gap evaluation.

    Args:
        candidates: List of {id, name, group, experience_years, resume_text, skills}.
        roles: List of {id, title, company, slots, jd_text}.
        blind_mode: Mask candidate names/groups in labels & exclude identity from scoring.
        fairness_mode: "strict_merit" or "balanced_parity".
        min_score: Minimum match_score [0..100] required to be eligible for a role.
    """
    # Normalize candidate skills from provided keys + resume text
    norm_candidates = []
    for idx, c in enumerate(candidates):
        raw_skills = list(c.get("skills") or [])
        resume = c.get("resume_text") or ""
        extracted = extract_skills(resume) if resume.strip() else []
        merged_skills = list(dict.fromkeys([*raw_skills, *extracted]))
        cid = c.get("id") or f"cand-{idx + 1}"
        group = (c.get("group") or "General").strip() or "General"
        norm_candidates.append(
            {
                "id": cid,
                "name": c.get("name") or f"Candidate {idx + 1}",
                "blind_label": f"CAND-{idx + 1:02d}",
                "group": group,
                "experience_years": float(c.get("experience_years") or 0),
                "skills": merged_skills,
            }
        )

    # Expand roles into individual slots for optimal matching
    norm_roles = []
    slots: list[dict] = []
    for r_idx, r in enumerate(roles):
        rid = r.get("id") or f"role-{r_idx + 1}"
        cap = max(1, int(r.get("slots") or 1))
        role_obj = {
            "id": rid,
            "title": r.get("title") or f"Role {r_idx + 1}",
            "company": r.get("company") or "",
            "slots": cap,
            "jd_text": r.get("jd_text") or "",
        }
        norm_roles.append(role_obj)
        for s_num in range(cap):
            slots.append({"role_idx": r_idx, "role": role_obj, "slot_num": s_num + 1})

    # Compute full blind skill-gap evaluation matrix
    eval_matrix: list[list[dict]] = []
    score_matrix: list[dict] = []
    for c_idx, cand in enumerate(norm_candidates):
        row_evals = []
        for r_idx, role in enumerate(norm_roles):
            res = analyze(
                role["jd_text"],
                role["title"],
                cand["skills"],
                cand["experience_years"],
            )
            composite = round(res["match_score"] * 0.7 + res["readiness"] * 0.3, 2)
            row_evals.append({"analysis": res, "composite": composite})
            score_matrix.append(
                {
                    "candidate_id": cand["id"],
                    "candidate_label": cand["blind_label"] if blind_mode else cand["name"],
                    "candidate_name": cand["name"],
                    "group": cand["group"],
                    "role_id": role["id"],
                    "role_title": role["title"],
                    "match_score": res["match_score"],
                    "readiness": res["readiness"],
                    "composite_score": composite,
                    "eligible": res["match_score"] >= min_score,
                }
            )
        eval_matrix.append(row_evals)

    INF = 10**9
    n_cand = len(norm_candidates)
    n_slots = len(slots)

    def _build_weights(group_bonuses: dict[str, float] | None = None) -> list[list[float]]:
        bonuses = group_bonuses or {}
        mat: list[list[float]] = []
        for c_idx, cand in enumerate(norm_candidates):
            bonus = bonuses.get(cand["group"], 0.0)
            row: list[float] = []
            for slot in slots:
                r_idx = slot["role_idx"]
                ev = eval_matrix[c_idx][r_idx]
                if ev["analysis"]["match_score"] < min_score:
                    row.append(-float(INF))
                else:
                    row.append(ev["composite"] + bonus)
            mat.append(row)
        return mat

    # Step 1: Pure blind merit optimal matching
    matched_pairs = _max_weight_bipartite_match(_build_weights())

    # Step 2: If balanced_parity is active and multiple groups exist, rebalance under-represented
    # groups using proportional parity priority (up to +20 pts for zero-represented groups)
    # among candidates who already meet `min_score`.
    groups_present = sorted({c["group"] for c in norm_candidates})
    parity_adjusted = False
    if fairness_mode == "balanced_parity" and len(groups_present) > 1 and n_cand > 0 and n_slots > 0:
        pool_counts = Counter(c["group"] for c in norm_candidates)
        total_assigned = len(matched_pairs)
        if total_assigned > 0:
            assigned_groups = Counter(norm_candidates[c_i]["group"] for c_i, _ in matched_pairs)
            bonuses: dict[str, float] = {}
            for g in groups_present:
                expected_share = pool_counts[g] / n_cand
                actual_share = assigned_groups[g] / total_assigned
                if actual_share < expected_share * 0.8:
                    deficit_ratio = (expected_share - actual_share) / expected_share
                    bonuses[g] = round(20.0 * deficit_ratio, 2)
            if bonuses:
                rebalanced = _max_weight_bipartite_match(_build_weights(bonuses))
                # Keep rebalanced assignment if it achieves at least the same slot utilization
                if len(rebalanced) >= len(matched_pairs):
                    matched_pairs = rebalanced
                    parity_adjusted = True

    assigned_cand_map: dict[int, int] = {c_i: s_i for c_i, s_i in matched_pairs}
    filled_role_counts: dict[int, int] = defaultdict(int)

    assignments = []
    for c_i, s_i in sorted(matched_pairs, key=lambda p: (slots[p[1]]["role_idx"], -eval_matrix[p[0]][slots[p[1]]["role_idx"]]["composite"])):
        cand = norm_candidates[c_i]
        slot = slots[s_i]
        r_idx = slot["role_idx"]
        role = slot["role"]
        filled_role_counts[r_idx] += 1
        ev = eval_matrix[c_i][r_idx]
        res = ev["analysis"]
        days_to_close = sum(step["days"] for step in res["roadmap"])

        reason_parts = [
            f"Matched {len(res['strong_skills'])}/{len(res['required_skills'])} required skills",
            f"Readiness {res['readiness']}%",
        ]
        if blind_mode:
            reason_parts.append("Scored blindly (identity hidden)")
        if parity_adjusted:
            reason_parts.append("Parity-balanced allocation")

        assignments.append(
            {
                "role_id": role["id"],
                "role_title": role["title"],
                "company": role["company"],
                "candidate_id": cand["id"],
                "candidate_label": cand["blind_label"] if blind_mode else cand["name"],
                "candidate_name": cand["name"],
                "group": cand["group"],
                "match_score": res["match_score"],
                "readiness": res["readiness"],
                "composite_score": ev["composite"],
                "verdict": res["verdict"],
                "strong_skills": res["strong_skills"],
                "partial_skills": res["partial_skills"],
                "missing_skills": res["missing_skills"],
                "days_to_close_gaps": days_to_close,
                "explanation": " · ".join(reason_parts),
            }
        )

    unassigned_candidates = []
    for c_i, cand in enumerate(norm_candidates):
        if c_i in assigned_cand_map:
            continue
        best_r_idx = max(range(len(norm_roles)), key=lambda ri: eval_matrix[c_i][ri]["composite"]) if norm_roles else None
        if best_r_idx is not None:
            best_role = norm_roles[best_r_idx]
            best_res = eval_matrix[c_i][best_r_idx]["analysis"]
            days_needed = sum(step["days"] for step in best_res["roadmap"])
            unassigned_candidates.append(
                {
                    "candidate_id": cand["id"],
                    "candidate_label": cand["blind_label"] if blind_mode else cand["name"],
                    "candidate_name": cand["name"],
                    "group": cand["group"],
                    "best_role_title": best_role["title"],
                    "best_match_score": best_res["match_score"],
                    "missing_skills": best_res["missing_skills"],
                    "top_roadmap_skills": [step["skill"] for step in best_res["roadmap"][:4]],
                    "days_to_close_gaps": days_needed,
                }
            )

    unfilled_roles = []
    for r_idx, role in enumerate(norm_roles):
        remaining = role["slots"] - filled_role_counts[r_idx]
        if remaining > 0:
            unfilled_roles.append(
                {
                    "role_id": role["id"],
                    "role_title": role["title"],
                    "remaining_slots": remaining,
                }
            )

    # Fairness Audit Metrics
    pool_by_group = Counter(c["group"] for c in norm_candidates)
    selected_by_group = Counter(norm_candidates[c_i]["group"] for c_i, _ in matched_pairs)

    group_stats = []
    selection_rates = []
    for g in groups_present:
        total_g = pool_by_group[g]
        sel_g = selected_by_group[g]
        rate = round(sel_g / total_g, 3) if total_g else 0.0
        selection_rates.append(rate)
        group_scores = [
            eval_matrix[c_i][slots[assigned_cand_map[c_i]]["role_idx"]]["analysis"]["match_score"]
            for c_i, c in enumerate(norm_candidates)
            if c["group"] == g and c_i in assigned_cand_map
        ]
        avg_g_score = round(sum(group_scores) / len(group_scores), 1) if group_scores else 0.0
        group_stats.append(
            {
                "group": g,
                "pool_count": total_g,
                "allocated_count": sel_g,
                "selection_rate": round(rate * 100, 1),
                "average_match_score": avg_g_score,
            }
        )

    max_rate = max(selection_rates) if selection_rates else 0.0
    min_rate = min(selection_rates) if selection_rates else 0.0
    if len(groups_present) <= 1 or max_rate == 0:
        disparate_impact = 1.0
    else:
        disparate_impact = round(min_rate / max_rate, 3)

    if len(groups_present) <= 1:
        parity_status = "SINGLE_COHORT"
    elif disparate_impact >= 0.8:
        parity_status = "FAIR_PARITY"
    elif disparate_impact >= 0.6:
        parity_status = "MODERATE_GAP"
    else:
        parity_status = "DISPARATE_IMPACT_RISK"

    # Envy-freeness check: does any unassigned candidate strictly beat an assigned candidate for a role?
    envy_count = 0
    assigned_by_role: dict[int, list[int]] = defaultdict(list)
    for c_i, s_i in matched_pairs:
        assigned_by_role[slots[s_i]["role_idx"]].append(c_i)

    for c_i in range(n_cand):
        if c_i in assigned_cand_map:
            continue
        for r_idx, assigned_list in assigned_by_role.items():
            cand_score = eval_matrix[c_i][r_idx]["composite"]
            if eval_matrix[c_i][r_idx]["analysis"]["match_score"] < min_score:
                continue
            if any(cand_score > eval_matrix[a_i][r_idx]["composite"] + 1e-6 for a_i in assigned_list):
                envy_count += 1
                break

    assigned_scores = [float(a["match_score"]) for a in assignments]
    avg_match = round(sum(assigned_scores) / len(assigned_scores), 1) if assigned_scores else 0.0
    jfi = jains_fairness_index(assigned_scores)
    alloc_rate = round((len(assignments) / n_cand) * 100, 1) if n_cand else 0.0

    audit_summary = (
        f"Allocated {len(assignments)} of {n_cand} candidates across {n_slots} available slots "
        f"(avg match {avg_match}%, Jain's Fairness Index {jfi}). "
        + (
            "Blind scoring hid candidate identities during evaluation."
            if blind_mode
            else "Evaluated with candidate names visible."
        )
    )

    return {
        "assignments": assignments,
        "unassigned_candidates": unassigned_candidates,
        "unfilled_roles": unfilled_roles,
        "score_matrix": score_matrix,
        "fairness_metrics": {
            "blind_mode": blind_mode,
            "fairness_mode": fairness_mode,
            "parity_adjusted": parity_adjusted,
            "jains_fairness_index": jfi,
            "average_match_score": avg_match,
            "allocation_rate": alloc_rate,
            "disparate_impact_ratio": disparate_impact,
            "parity_status": parity_status,
            "envy_free": envy_count == 0,
            "envy_count": envy_count,
            "group_stats": group_stats,
            "audit_summary": audit_summary,
        },
    }


SAMPLE_ALLOCATION_INPUT = {
    "blind_mode": True,
    "fairness_mode": "balanced_parity",
    "min_score": 25,
    "candidates": [
        {
            "id": "c1",
            "name": "Aarav Sharma",
            "group": "Cohort A",
            "experience_years": 3,
            "resume_text": "Backend Engineer proficient in Java, Spring Boot, Microservices, PostgreSQL, Docker, AWS, and REST API.",
        },
        {
            "id": "c2",
            "name": "Priya Nair",
            "group": "Cohort B",
            "experience_years": 2,
            "resume_text": "Full Stack Developer skilled in Python, FastAPI, React, TypeScript, PostgreSQL, Docker, and Git.",
        },
        {
            "id": "c3",
            "name": "Rohan Verma",
            "group": "Cohort A",
            "experience_years": 4,
            "resume_text": "Cloud DevOps Engineer with AWS, Kubernetes, Docker, Terraform, CI/CD, Linux, Python, and Prometheus.",
        },
        {
            "id": "c4",
            "name": "Ananya Iyer",
            "group": "Cohort B",
            "experience_years": 2,
            "resume_text": "AI Engineer experienced in Python, LangChain, Vector Databases, PyTorch, FastAPI, and RAG.",
        },
        {
            "id": "c5",
            "name": "Kabir Mehta",
            "group": "Cohort A",
            "experience_years": 1,
            "resume_text": "Frontend Developer skilled in HTML, CSS, JavaScript, React, Tailwind CSS, and Jest.",
        },
        {
            "id": "c6",
            "name": "Meera Reddy",
            "group": "Cohort B",
            "experience_years": 3,
            "resume_text": "Software Engineer experienced in Java, Spring Boot, SQL, MySQL, JUnit, and Git.",
        },
    ],
    "roles": [
        {
            "id": "r1",
            "title": "AI / RAG Systems Engineer",
            "company": "NeuralStack Labs",
            "slots": 1,
            "jd_text": "Requirements: Python, FastAPI, LangChain, Vector Databases, RAG, Docker. Nice to have: Kubernetes.",
        },
        {
            "id": "r2",
            "title": "Java Backend Developer",
            "company": "FinCore Systems",
            "slots": 1,
            "jd_text": "Requirements: Java, Spring Boot, SQL, REST API, Docker, JUnit. Nice to have: AWS, Microservices.",
        },
        {
            "id": "r3",
            "title": "Cloud DevOps Lead",
            "company": "SkyScale Cloud",
            "slots": 1,
            "jd_text": "Requirements: AWS, Docker, Kubernetes, Terraform, CI/CD, Linux, Prometheus.",
        },
        {
            "id": "r4",
            "title": "Full Stack Product Engineer",
            "company": "Vertex Web",
            "slots": 1,
            "jd_text": "Requirements: React, TypeScript, JavaScript, Python, FastAPI, PostgreSQL.",
        },
    ],
}
