"""Evaluate the SkillGap AI rule engine and fair-allocation module, enforce quality gates,
log step-series metrics, plots, artifacts, and MLflow traces to MLflow.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import mlflow  # noqa: E402
import yaml  # noqa: E402
from mlflow.entities import SpanType  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
BACKEND = ROOT / "backend"
DATA_DIR = ROOT / "data"
METRICS_DIR = ROOT / "metrics"
REPORTS_DIR = ROOT / "reports"
PLOTS_DIR = REPORTS_DIR / "plots"

if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

from lib.allocation import run_fair_allocation  # noqa: E402
from lib.engine import analyze, extract_skills  # noqa: E402
from lib.skills import CATEGORY_WEIGHTS, SKILLS  # noqa: E402

EXPERIMENT_NAME = "skillgap-engine-evaluation"
SWEEP_THRESHOLDS = [0, 10, 20, 30, 40, 50, 60, 70, 80, 85, 90, 100]


def engine_version() -> str:
    payload = json.dumps(
        {"skills": SKILLS, "weights": CATEGORY_WEIGHTS},
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()[:12]


def git_sha() -> str:
    try:
        out = subprocess.check_output(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=ROOT,
            stderr=subprocess.DEVNULL,
            text=True,
        ).strip()
        return out or "unknown"
    except Exception:
        return "unversioned"


@mlflow.trace(name="check_quality_gates", span_type=SpanType.TOOL)
def check_gates(metrics: dict, gates: dict) -> list[str]:
    failures = []
    if metrics["avg_match_score"] < gates["min_avg_match"]:
        failures.append(
            f"avg_match_score {metrics['avg_match_score']} < {gates['min_avg_match']}"
        )
    if (
        metrics["jains_index"] is not None
        and metrics["jains_index"] < gates["min_jains_index"]
    ):
        failures.append(
            f"jains_index {metrics['jains_index']} < {gates['min_jains_index']}"
        )
    di = metrics["disparate_impact"]
    if di is not None and di < gates["min_disparate_impact"]:
        failures.append(f"disparate_impact {di} < {gates['min_disparate_impact']}")
    if metrics["avg_latency_ms"] > gates["max_latency_ms"]:
        failures.append(
            f"avg_latency_ms {metrics['avg_latency_ms']} > {gates['max_latency_ms']}"
        )
    return failures


@mlflow.trace(name="extract_resume_skills", span_type=SpanType.TOOL)
def traced_extract_resume_skills(resume_text: str) -> list[str]:
    return extract_skills(resume_text)


@mlflow.trace(name="analyze_job_description", span_type=SpanType.TOOL)
def traced_analyze_jd(
    jd_text: str, role_title: str, profile_skills: list[str], exp_years: int
) -> dict:
    t0 = time.perf_counter()
    res = analyze(jd_text, role_title, profile_skills, exp_years)
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    q_count = (
        sum(len(v) for v in res["questions"].values())
        if isinstance(res["questions"], dict)
        else len(res["questions"])
    )
    return {
        "title": role_title,
        "match_score": res["match_score"],
        "readiness": res["readiness"],
        "verdict": res["verdict"],
        "strong": len(res["strong_skills"]),
        "partial": len(res["partial_skills"]),
        "missing": len(res["missing_skills"]),
        "roadmap_days": sum(s["days"] for s in res["roadmap"]),
        "questions": q_count,
        "latency_ms": round(elapsed_ms, 3),
    }


@mlflow.trace(name="run_fair_allocation", span_type=SpanType.CHAIN)
def traced_allocation(
    candidates: list[dict],
    roles: list[dict],
    blind_mode: bool,
    fairness_mode: str,
    min_score: int,
) -> dict:
    return run_fair_allocation(
        candidates=candidates,
        roles=roles,
        blind_mode=blind_mode,
        fairness_mode=fairness_mode,
        min_score=min_score,
    )


@mlflow.trace(name="skillgap_evaluation_pipeline", span_type=SpanType.CHAIN)
def traced_pipeline(
    resume_text: str,
    jds: list[dict],
    alloc_input: dict,
    exp_years: int,
    alloc_cfg: dict,
    gates: dict,
) -> dict:
    profile_skills = traced_extract_resume_skills(resume_text)
    role_results = []
    for jd in jds:
        r = traced_analyze_jd(jd["jd_text"], jd["title"], profile_skills, exp_years)
        r["company"] = jd["company"]
        role_results.append(r)

    alloc = traced_allocation(
        candidates=alloc_input["candidates"],
        roles=alloc_input["roles"],
        blind_mode=bool(alloc_cfg["blind_mode"]),
        fairness_mode=str(alloc_cfg["fairness_mode"]),
        min_score=int(alloc_cfg["min_score"]),
    )
    fm = alloc["fairness_metrics"]
    match_scores = [r["match_score"] for r in role_results]
    readiness_scores = [r["readiness"] for r in role_results]
    latencies = [r["latency_ms"] for r in role_results]

    metrics = {
        "profile_skills": len(profile_skills),
        "avg_match_score": round(sum(match_scores) / len(match_scores), 2),
        "avg_readiness": round(sum(readiness_scores) / len(readiness_scores), 2),
        "min_match_score": min(match_scores),
        "max_match_score": max(match_scores),
        "avg_latency_ms": round(sum(latencies) / len(latencies), 3),
        "max_latency_ms": round(max(latencies), 3),
        "allocated_candidates": len(alloc["assignments"]),
        "jains_index": fm["jains_fairness_index"],
        "disparate_impact": fm["disparate_impact_ratio"],
        "avg_allocation_match": fm["average_match_score"],
    }
    failures = check_gates(metrics, gates)
    return {
        "profile_skills": profile_skills,
        "role_results": role_results,
        "fairness_metrics": fm,
        "metrics": metrics,
        "failures": failures,
    }


def save_plots(role_results: list[dict], sweep_rows: list[dict], gates: dict) -> list[Path]:
    PLOTS_DIR.mkdir(parents=True, exist_ok=True)
    paths: list[Path] = []

    # 1. Role Match vs Readiness bar chart
    labels = [r["title"].replace(" (", "\n(") for r in role_results]
    match_vals = [r["match_score"] for r in role_results]
    ready_vals = [r["readiness"] for r in role_results]
    x = range(len(labels))
    fig, ax = plt.subplots(figsize=(9, 4.5))
    ax.bar([i - 0.18 for i in x], match_vals, width=0.36, label="Match %", color="#2563eb")
    ax.bar([i + 0.18 for i in x], ready_vals, width=0.36, label="Readiness %", color="#10b981")
    ax.axhline(gates["min_avg_match"], color="#ef4444", linestyle="--", linewidth=1.2, label=f"Min avg gate ({gates['min_avg_match']})")
    ax.set_xticks(list(x))
    ax.set_xticklabels(labels, fontsize=8)
    ax.set_ylim(0, 100)
    ax.set_ylabel("Score (%)")
    ax.set_title("SkillGap AI — Role Match vs Readiness Scores")
    ax.legend()
    ax.grid(axis="y", alpha=0.25)
    fig.tight_layout()
    role_plot = PLOTS_DIR / "role_scores.png"
    fig.savefig(role_plot, dpi=140)
    plt.close(fig)
    paths.append(role_plot)

    # 2. Fairness threshold sweep line chart
    xs = [r["min_score"] for r in sweep_rows]
    di_vals = [r["disparate_impact"] for r in sweep_rows]
    jains_vals = [r["jains_index"] for r in sweep_rows]
    alloc_vals = [r["allocated_candidates"] for r in sweep_rows]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.5, 4.2))
    ax1.plot(xs, jains_vals, marker="o", label="Jain's Index", color="#2563eb")
    ax1.plot(xs, di_vals, marker="s", label="Disparate Impact", color="#f59e0b")
    ax1.axhline(gates["min_disparate_impact"], color="#ef4444", linestyle="--", linewidth=1, label=f"DI gate ({gates['min_disparate_impact']})")
    ax1.set_xlabel("min_score threshold")
    ax1.set_ylabel("Ratio")
    ax1.set_ylim(-0.05, 1.1)
    ax1.set_title("Fairness Metrics vs min_score")
    ax1.legend(fontsize=8)
    ax1.grid(alpha=0.25)

    ax2.plot(xs, alloc_vals, marker="o", color="#10b981", label="Allocated Candidates")
    ax2.set_xlabel("min_score threshold")
    ax2.set_ylabel("Candidates Allocated (of 4 slots)")
    ax2.set_ylim(0, 4.5)
    ax2.set_title("Allocated Candidates vs min_score")
    ax2.legend(fontsize=8)
    ax2.grid(alpha=0.25)

    fig.tight_layout()
    sweep_plot = PLOTS_DIR / "fairness_sweep.png"
    fig.savefig(sweep_plot, dpi=140)
    plt.close(fig)
    paths.append(sweep_plot)

    return paths


def default_tracking_uri() -> str:
    env_uri = os.environ.get("MLFLOW_TRACKING_URI")
    if env_uri:
        return env_uri
    backend_db = BACKEND / "mlflow.db"
    if backend_db.exists():
        return f"sqlite:///{backend_db.as_posix()}"
    return f"sqlite:///{(ROOT / 'mlflow.db').as_posix()}"


def run_evaluation(
    fairness_mode: str | None = None,
    min_score: int | None = None,
    blind_mode: bool | None = None,
    run_name: str | None = None,
    enforce_gates: bool = True,
    with_sweep: bool = True,
) -> int:
    params = yaml.safe_load((ROOT / "params.yaml").read_text(encoding="utf-8"))
    exp_years = int(params["experience_years"])
    alloc_cfg = dict(params["allocation"])
    if fairness_mode is not None:
        alloc_cfg["fairness_mode"] = fairness_mode
    if min_score is not None:
        alloc_cfg["min_score"] = min_score
    if blind_mode is not None:
        alloc_cfg["blind_mode"] = blind_mode
    gates = params["quality_gates"]

    resume_text = (DATA_DIR / "resume.txt").read_text(encoding="utf-8")
    jds = json.loads((DATA_DIR / "job_descriptions.json").read_text(encoding="utf-8"))
    alloc_input = json.loads(
        (DATA_DIR / "allocation_sample.json").read_text(encoding="utf-8")
    )

    tracking_uri = default_tracking_uri()
    mlflow.set_tracking_uri(tracking_uri)
    mlflow.set_experiment(EXPERIMENT_NAME)

    effective_name = (
        run_name or f"{alloc_cfg['fairness_mode']}-min{alloc_cfg['min_score']}"
    )
    with mlflow.start_run(run_name=effective_name) as run:
        result = traced_pipeline(
            resume_text=resume_text,
            jds=jds,
            alloc_input=alloc_input,
            exp_years=exp_years,
            alloc_cfg=alloc_cfg,
            gates=gates,
        )
        trace_id = mlflow.get_last_active_trace_id()

        metrics = result["metrics"]
        failures = result["failures"]
        gates_passed = len(failures) == 0
        role_results = result["role_results"]
        fm = result["fairness_metrics"]

        METRICS_DIR.mkdir(parents=True, exist_ok=True)
        REPORTS_DIR.mkdir(parents=True, exist_ok=True)
        (METRICS_DIR / "metrics.json").write_text(
            json.dumps(metrics, indent=2), encoding="utf-8"
        )
        details = {
            "engine_version": engine_version(),
            "parameters": {"experience_years": exp_years, "allocation": alloc_cfg},
            "metrics": metrics,
            "quality_gates": gates,
            "quality_gates_passed": gates_passed,
            "gate_failures": failures,
            "roles": role_results,
            "fairness_metrics": fm,
            "trace_id": trace_id,
        }
        details_path = REPORTS_DIR / "evaluation_details.json"
        details_path.write_text(json.dumps(details, indent=2), encoding="utf-8")

        log_params = {
            "experience_years": exp_years,
            "fairness_mode": alloc_cfg["fairness_mode"],
            "blind_mode": alloc_cfg["blind_mode"],
            "min_score": alloc_cfg["min_score"],
            "catalogue_skills": len(SKILLS),
            **{f"weight_{k}": v for k, v in CATEGORY_WEIGHTS.items()},
        }
        mlflow.log_params(log_params)
        mlflow.log_metrics(metrics)

        # Log per-role metrics as step series (renders line charts in Model metrics tab)
        for step, r in enumerate(role_results, start=1):
            mlflow.log_metrics(
                {
                    "role_match_score": r["match_score"],
                    "role_readiness": r["readiness"],
                    "role_latency_ms": r["latency_ms"],
                },
                step=step,
            )

        plot_paths: list[Path] = []
        if with_sweep:
            sweep_rows = []
            for threshold in SWEEP_THRESHOLDS:
                sw = run_fair_allocation(
                    candidates=alloc_input["candidates"],
                    roles=alloc_input["roles"],
                    blind_mode=bool(alloc_cfg["blind_mode"]),
                    fairness_mode=str(alloc_cfg["fairness_mode"]),
                    min_score=threshold,
                )
                sw_fm = sw["fairness_metrics"]
                row = {
                    "min_score": threshold,
                    "allocated_candidates": len(sw["assignments"]),
                    "jains_index": sw_fm["jains_fairness_index"],
                    "disparate_impact": sw_fm["disparate_impact_ratio"],
                    "avg_allocation_match": sw_fm["average_match_score"],
                }
                sweep_rows.append(row)
                mlflow.log_metrics(
                    {
                        "sweep_allocated_candidates": row["allocated_candidates"],
                        "sweep_jains_index": row["jains_index"],
                        "sweep_disparate_impact": row["disparate_impact"],
                        "sweep_avg_allocation_match": row["avg_allocation_match"],
                    },
                    step=threshold,
                )
            plot_paths = save_plots(role_results, sweep_rows, gates)

        mlflow.set_tags(
            {
                "engine_version": details["engine_version"],
                "git_sha": git_sha(),
                "quality_gates_passed": str(gates_passed),
            }
        )
        mlflow.log_artifact(str(details_path))
        mlflow.log_artifact(str(DATA_DIR / "job_descriptions.json"), artifact_path="dataset")
        mlflow.log_artifact(str(ROOT / "params.yaml"))
        for p in plot_paths:
            mlflow.log_artifact(str(p), artifact_path="plots")

        print(
            f"Logged MLflow run {run.info.run_id[:8]} ({effective_name}) "
            f"| trace_id={trace_id} | gates_passed={gates_passed}"
        )

    mlflow.flush_trace_async_logging()
    if trace_id:
        persisted = mlflow.get_trace(trace_id)
        span_names = [s.name for s in persisted.data.spans] if persisted and persisted.data else []
        print(f"Verified persisted trace {trace_id} with {len(span_names)} spans: {span_names}")

    if failures:
        print("Quality gate failures:", "; ".join(failures), file=sys.stderr)
        if enforce_gates:
            return 1
    return 0


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--fairness-mode", choices=["balanced_parity", "strict_merit"])
    parser.add_argument("--min-score", type=int)
    parser.add_argument("--run-name")
    parser.add_argument("--no-fail", action="store_true")
    parser.add_argument("--no-sweep", action="store_true")
    args = parser.parse_args()

    raise SystemExit(
        run_evaluation(
            fairness_mode=args.fairness_mode,
            min_score=args.min_score,
            run_name=args.run_name,
            enforce_gates=not args.no_fail,
            with_sweep=not args.no_sweep,
        )
    )


if __name__ == "__main__":
    main()
