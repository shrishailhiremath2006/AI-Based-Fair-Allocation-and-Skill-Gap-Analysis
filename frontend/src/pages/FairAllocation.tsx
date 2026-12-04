import { useEffect, useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import {
  CheckCircle2,
  Eye,
  EyeOff,
  Plus,
  Scale,
  ShieldCheck,
  Sparkles,
  Trash2,
  Users,
} from "lucide-react";
import { toast } from "sonner";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Checkbox } from "@/components/ui/checkbox";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { Textarea } from "@/components/ui/textarea";
import { apiGet, apiPost, ApiError } from "@/lib/api";
import type {
  AllocationResult,
  AllocationRoleInput,
  AllocationRunPayload,
  CandidateInput,
} from "@/lib/types";

const PARITY_BADGE: Record<string, { label: string; cls: string }> = {
  FAIR_PARITY: {
    label: "Fair Parity (≥ 0.80)",
    cls: "border-emerald-500/40 bg-emerald-500/10 text-emerald-600 dark:text-emerald-400",
  },
  MODERATE_GAP: {
    label: "Moderate Parity Gap",
    cls: "border-warning/40 bg-warning/10 text-warning",
  },
  DISPARATE_IMPACT_RISK: {
    label: "Disparate Impact Risk (< 0.60)",
    cls: "border-destructive/40 bg-destructive/10 text-destructive",
  },
  SINGLE_COHORT: {
    label: "Single Cohort Pool",
    cls: "border-border bg-muted text-muted-foreground",
  },
};

export default function FairAllocation() {
  const { data: sample } = useQuery<AllocationRunPayload>({
    queryKey: ["allocation-sample"],
    queryFn: () => apiGet<AllocationRunPayload>("/allocations/sample"),
    retry: false,
  });

  const [candidates, setCandidates] = useState<CandidateInput[]>([]);
  const [roles, setRoles] = useState<AllocationRoleInput[]>([]);
  const [blindMode, setBlindMode] = useState(true);
  const [fairnessMode, setFairnessMode] = useState<"balanced_parity" | "strict_merit">(
    "balanced_parity",
  );
  const [minScore, setMinScore] = useState(25);
  const [revealNames, setRevealNames] = useState(false);

  useEffect(() => {
    if (sample && candidates.length === 0 && roles.length === 0) {
      setCandidates(sample.candidates);
      setRoles(sample.roles);
      setBlindMode(sample.blind_mode);
      setFairnessMode(sample.fairness_mode);
      setMinScore(sample.min_score);
    }
  }, [sample, candidates.length, roles.length]);

  const runMutation = useMutation({
    mutationFn: () =>
      apiPost<AllocationResult>("/allocations/run", {
        candidates,
        roles,
        blind_mode: blindMode,
        fairness_mode: fairnessMode,
        min_score: minScore,
      }),
    onSuccess: (res) => {
      toast.success(
        `Allocated ${res.assignments.length} candidates · Jain's Index ${res.fairness_metrics.jains_fairness_index}`,
      );
    },
    onError: (err) => {
      const detail = err instanceof ApiError ? (err.body as { detail?: unknown })?.detail : null;
      toast.error(typeof detail === "string" ? detail : "Could not run fair allocation");
    },
  });

  function loadSample() {
    if (!sample) return;
    setCandidates(sample.candidates);
    setRoles(sample.roles);
    setBlindMode(sample.blind_mode);
    setFairnessMode(sample.fairness_mode);
    setMinScore(sample.min_score);
    toast.info("Sample candidate & project pool loaded");
  }

  function addCandidate() {
    const next = candidates.length + 1;
    setCandidates((prev) => [
      ...prev,
      {
        id: `c-${Date.now()}-${next}`,
        name: `Candidate ${next}`,
        group: next % 2 === 0 ? "Cohort B" : "Cohort A",
        experience_years: 2,
        resume_text: "Python, SQL, REST API, Docker, Git",
      },
    ]);
  }

  function addRole() {
    const next = roles.length + 1;
    setRoles((prev) => [
      ...prev,
      {
        id: `r-${Date.now()}-${next}`,
        title: `Project Role ${next}`,
        company: "Internal Team",
        slots: 1,
        jd_text: "Requirements: Python, FastAPI, PostgreSQL, Docker, REST API.",
      },
    ]);
  }

  const result = runMutation.data;
  const assignedPairs = new Set(
    (result?.assignments ?? []).map((a) => `${a.candidate_id}::${a.role_id}`),
  );
  const uniqueMatrixCandidates = Array.from(
    new Map(
      (result?.score_matrix ?? []).map((cell) => [
        cell.candidate_id,
        {
          id: cell.candidate_id,
          label: revealNames || !result?.fairness_metrics.blind_mode ? cell.candidate_name : cell.candidate_label,
          group: cell.group,
        },
      ]),
    ).values(),
  );
  const uniqueMatrixRoles = Array.from(
    new Map(
      (result?.score_matrix ?? []).map((cell) => [cell.role_id, { id: cell.role_id, title: cell.role_title }]),
    ).values(),
  );
  const cellLookup = new Map(
    (result?.score_matrix ?? []).map((cell) => [`${cell.candidate_id}::${cell.role_id}`, cell]),
  );

  const parityInfo = result
    ? PARITY_BADGE[result.fairness_metrics.parity_status] ?? PARITY_BADGE.SINGLE_COHORT
    : null;

  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="font-mono text-[11px] tracking-[0.2em] text-primary">
            AI-BASED FAIR ALLOCATION ENGINE
          </p>
          <h1 className="font-heading text-3xl font-extrabold tracking-tight">
            Fair Allocation &amp; Skill-Gap Matching
          </h1>
          <p className="text-muted-foreground">
            Allocate candidates to roles fairly using blind skill scoring, capacity limits, and parity auditing.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Button variant="outline" onClick={loadSample} disabled={!sample} data-testid="load-sample-pool-btn">
            Load sample pool
          </Button>
          <Button
            onClick={() => runMutation.mutate()}
            disabled={candidates.length === 0 || roles.length === 0 || runMutation.isPending}
            data-testid="run-fair-allocation-btn"
          >
            <Scale className="size-4" />
            {runMutation.isPending ? "Allocating…" : "Run Fair Allocation"}
          </Button>
        </div>
      </div>

      {/* Fairness Controls */}
      <Card data-testid="allocation-controls-panel">
        <CardHeader>
          <CardTitle className="flex items-center gap-2 font-heading text-lg">
            <ShieldCheck className="size-5 text-primary" /> Fairness &amp; Allocation Constraints
          </CardTitle>
        </CardHeader>
        <CardContent className="grid gap-5 sm:grid-cols-3">
          <label className="flex cursor-pointer items-start gap-3 rounded-lg border border-border bg-secondary/30 p-3.5">
            <Checkbox
              checked={blindMode}
              onCheckedChange={(v) => setBlindMode(Boolean(v))}
              data-testid="blind-mode-checkbox"
            />
            <div className="flex flex-col gap-0.5">
              <span className="text-sm font-semibold">Blind Evaluation Mode</span>
              <span className="text-xs text-muted-foreground">
                Masks names &amp; cohort labels during scoring to eliminate identity bias.
              </span>
            </div>
          </label>

          <div className="flex flex-col gap-1.5">
            <Label htmlFor="fairness-mode">Optimization Strategy</Label>
            <Select
              value={fairnessMode}
              onValueChange={(v: string) =>
                setFairnessMode(v === "strict_merit" ? "strict_merit" : "balanced_parity")
              }
            >
              <SelectTrigger id="fairness-mode" data-testid="fairness-mode-select">
                <SelectValue>
                  {(v) =>
                    v === "strict_merit"
                      ? "Strict Blind Merit (Optimal Weight)"
                      : "Balanced Parity (Merit + Cohort Equity)"
                  }
                </SelectValue>
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="balanced_parity">Balanced Parity (Merit + Cohort Equity)</SelectItem>
                <SelectItem value="strict_merit">Strict Blind Merit (Optimal Weight)</SelectItem>
              </SelectContent>
            </Select>
          </div>

          <div className="flex flex-col gap-1.5">
            <Label htmlFor="min-score">Minimum Skill Match Threshold (%)</Label>
            <Input
              id="min-score"
              type="number"
              min={0}
              max={100}
              value={minScore}
              onChange={(e) => setMinScore(Math.max(0, Math.min(100, Number(e.target.value) || 0)))}
              data-testid="min-score-input"
            />
          </div>
        </CardContent>
      </Card>

      {/* Candidate & Role Pools */}
      <div className="grid gap-6 lg:grid-cols-2">
        <Card data-testid="candidate-pool-panel">
          <CardHeader className="flex flex-row items-center justify-between gap-2">
            <CardTitle className="flex items-center gap-2 font-heading text-lg">
              <Users className="size-4 text-primary" /> Candidates ({candidates.length})
            </CardTitle>
            <Button variant="outline" size="sm" onClick={addCandidate} data-testid="add-candidate-btn">
              <Plus className="size-3.5" /> Add
            </Button>
          </CardHeader>
          <CardContent className="flex max-h-96 flex-col gap-3 overflow-y-auto pr-1">
            {candidates.map((c, idx) => (
              <div key={c.id ?? idx} className="rounded-lg border border-border bg-secondary/20 p-3">
                <div className="flex flex-wrap items-center gap-2">
                  <Input
                    value={c.name}
                    placeholder="Candidate name"
                    className="h-8 flex-1"
                    onChange={(e) =>
                      setCandidates((prev) =>
                        prev.map((row, i) => (i === idx ? { ...row, name: e.target.value } : row)),
                      )
                    }
                  />
                  <Input
                    value={c.group}
                    placeholder="Cohort"
                    className="h-8 w-28"
                    onChange={(e) =>
                      setCandidates((prev) =>
                        prev.map((row, i) => (i === idx ? { ...row, group: e.target.value } : row)),
                      )
                    }
                  />
                  <Input
                    type="number"
                    min={0}
                    max={40}
                    value={c.experience_years}
                    className="h-8 w-16"
                    title="Years of experience"
                    onChange={(e) =>
                      setCandidates((prev) =>
                        prev.map((row, i) =>
                          i === idx ? { ...row, experience_years: Number(e.target.value) || 0 } : row,
                        ),
                      )
                    }
                  />
                  <Button
                    variant="ghost"
                    size="icon-sm"
                    onClick={() => setCandidates((prev) => prev.filter((_, i) => i !== idx))}
                    aria-label="Remove candidate"
                  >
                    <Trash2 className="size-3.5 text-muted-foreground" />
                  </Button>
                </div>
                <Textarea
                  value={c.resume_text}
                  rows={2}
                  placeholder="Resume skills or summary..."
                  className="mt-2 text-xs"
                  onChange={(e) =>
                    setCandidates((prev) =>
                      prev.map((row, i) => (i === idx ? { ...row, resume_text: e.target.value } : row)),
                    )
                  }
                />
              </div>
            ))}
          </CardContent>
        </Card>

        <Card data-testid="role-pool-panel">
          <CardHeader className="flex flex-row items-center justify-between gap-2">
            <CardTitle className="flex items-center gap-2 font-heading text-lg">
              <Sparkles className="size-4 text-primary" /> Target Roles / Projects ({roles.length})
            </CardTitle>
            <Button variant="outline" size="sm" onClick={addRole} data-testid="add-role-btn">
              <Plus className="size-3.5" /> Add
            </Button>
          </CardHeader>
          <CardContent className="flex max-h-96 flex-col gap-3 overflow-y-auto pr-1">
            {roles.map((r, idx) => (
              <div key={r.id ?? idx} className="rounded-lg border border-border bg-secondary/20 p-3">
                <div className="flex flex-wrap items-center gap-2">
                  <Input
                    value={r.title}
                    placeholder="Role title"
                    className="h-8 flex-1"
                    onChange={(e) =>
                      setRoles((prev) =>
                        prev.map((row, i) => (i === idx ? { ...row, title: e.target.value } : row)),
                      )
                    }
                  />
                  <Input
                    value={r.company}
                    placeholder="Team / Org"
                    className="h-8 w-32"
                    onChange={(e) =>
                      setRoles((prev) =>
                        prev.map((row, i) => (i === idx ? { ...row, company: e.target.value } : row)),
                      )
                    }
                  />
                  <Input
                    type="number"
                    min={1}
                    max={20}
                    value={r.slots}
                    className="h-8 w-16"
                    title="Open slots"
                    onChange={(e) =>
                      setRoles((prev) =>
                        prev.map((row, i) =>
                          i === idx ? { ...row, slots: Math.max(1, Number(e.target.value) || 1) } : row,
                        ),
                      )
                    }
                  />
                  <Button
                    variant="ghost"
                    size="icon-sm"
                    onClick={() => setRoles((prev) => prev.filter((_, i) => i !== idx))}
                    aria-label="Remove role"
                  >
                    <Trash2 className="size-3.5 text-muted-foreground" />
                  </Button>
                </div>
                <Textarea
                  value={r.jd_text}
                  rows={2}
                  placeholder="Required and nice-to-have skills..."
                  className="mt-2 text-xs"
                  onChange={(e) =>
                    setRoles((prev) =>
                      prev.map((row, i) => (i === idx ? { ...row, jd_text: e.target.value } : row)),
                    )
                  }
                />
              </div>
            ))}
          </CardContent>
        </Card>
      </div>

      {/* Results & Fairness Audit */}
      {result && (
        <>
          <Card data-testid="fairness-audit-panel">
            <CardHeader className="flex flex-wrap flex-row items-center justify-between gap-2">
              <CardTitle className="font-heading">Fairness Audit &amp; Parity Metrics</CardTitle>
              <div className="flex flex-wrap items-center gap-2">
                {parityInfo && (
                  <Badge variant="outline" className={parityInfo.cls} data-testid="parity-status-badge">
                    {parityInfo.label}
                  </Badge>
                )}
                {result.fairness_metrics.blind_mode && (
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={() => setRevealNames((v) => !v)}
                    data-testid="toggle-reveal-identities-btn"
                  >
                    {revealNames ? <EyeOff className="size-3.5" /> : <Eye className="size-3.5" />}
                    {revealNames ? "Mask Identities" : "Reveal Identities"}
                  </Button>
                )}
              </div>
            </CardHeader>
            <CardContent className="flex flex-col gap-5">
              <div className="grid gap-4 sm:grid-cols-4">
                <div className="rounded-xl border border-border bg-secondary/30 p-4">
                  <p className="font-mono text-[10px] tracking-widest text-muted-foreground">
                    JAIN&apos;S FAIRNESS INDEX
                  </p>
                  <p className="mt-1 font-mono text-2xl font-extrabold text-primary">
                    {result.fairness_metrics.jains_fairness_index.toFixed(3)}
                  </p>
                  <p className="text-xs text-muted-foreground">1.000 = perfectly equitable</p>
                </div>
                <div className="rounded-xl border border-border bg-secondary/30 p-4">
                  <p className="font-mono text-[10px] tracking-widest text-muted-foreground">
                    DISPARATE IMPACT RATIO
                  </p>
                  <p className="mt-1 font-mono text-2xl font-extrabold">
                    {result.fairness_metrics.disparate_impact_ratio.toFixed(2)}
                  </p>
                  <p className="text-xs text-muted-foreground">4/5ths threshold ≥ 0.80</p>
                </div>
                <div className="rounded-xl border border-border bg-secondary/30 p-4">
                  <p className="font-mono text-[10px] tracking-widest text-muted-foreground">
                    AVG ALLOCATED MATCH
                  </p>
                  <p className="mt-1 font-mono text-2xl font-extrabold text-emerald-600 dark:text-emerald-400">
                    {result.fairness_metrics.average_match_score}%
                  </p>
                  <p className="text-xs text-muted-foreground">
                    {result.fairness_metrics.allocation_rate}% candidates placed
                  </p>
                </div>
                <div className="rounded-xl border border-border bg-secondary/30 p-4">
                  <p className="font-mono text-[10px] tracking-widest text-muted-foreground">
                    ENVY-FREENESS CHECK
                  </p>
                  <p className="mt-1 font-mono text-2xl font-extrabold">
                    {result.fairness_metrics.envy_free ? "Envy-Free" : `${result.fairness_metrics.envy_count} Trade-off`}
                  </p>
                  <p className="text-xs text-muted-foreground">
                    {result.fairness_metrics.parity_adjusted
                      ? "Parity-rebalanced allocation"
                      : "Optimal merit assignment"}
                  </p>
                </div>
              </div>

              <p className="text-sm text-muted-foreground">{result.fairness_metrics.audit_summary}</p>

              {result.fairness_metrics.group_stats.length > 0 && (
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>Cohort / Group</TableHead>
                      <TableHead>Pool Size</TableHead>
                      <TableHead>Allocated</TableHead>
                      <TableHead>Selection Rate</TableHead>
                      <TableHead>Avg Match Score</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {result.fairness_metrics.group_stats.map((g) => (
                      <TableRow key={g.group}>
                        <TableCell className="font-medium">{g.group}</TableCell>
                        <TableCell>{g.pool_count}</TableCell>
                        <TableCell>{g.allocated_count}</TableCell>
                        <TableCell className="font-mono">{g.selection_rate}%</TableCell>
                        <TableCell className="font-mono">{g.average_match_score}%</TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              )}
            </CardContent>
          </Card>

          {/* Optimal Assignments */}
          <Card data-testid="allocation-assignments-panel">
            <CardHeader>
              <CardTitle className="font-heading">
                Fair Allocation Results ({result.assignments.length} Assigned)
              </CardTitle>
            </CardHeader>
            <CardContent className="flex flex-col gap-3">
              {result.assignments.length === 0 ? (
                <p className="text-sm text-muted-foreground">
                  No candidates met the minimum {minScore}% threshold. Try lowering the threshold.
                </p>
              ) : (
                result.assignments.map((a) => {
                  const displayCandidate =
                    revealNames || !result.fairness_metrics.blind_mode ? a.candidate_name : a.candidate_label;
                  return (
                    <div
                      key={`${a.candidate_id}-${a.role_id}`}
                      className="rounded-xl border border-border bg-secondary/30 p-4"
                      data-testid={`assignment-row-${a.candidate_id}`}
                    >
                      <div className="flex flex-wrap items-center justify-between gap-3">
                        <div className="flex flex-wrap items-center gap-2">
                          <CheckCircle2 className="size-4 text-emerald-500" />
                          <span className="font-heading text-base font-bold">{displayCandidate}</span>
                          <Badge variant="outline">{a.group}</Badge>
                          <span className="text-muted-foreground">→</span>
                          <span className="font-semibold text-primary">{a.role_title}</span>
                          {a.company && (
                            <span className="text-xs text-muted-foreground">({a.company})</span>
                          )}
                        </div>
                        <div className="flex items-center gap-2">
                          <Badge variant="secondary" className="font-mono">
                            {a.match_score}% Match
                          </Badge>
                          <Badge variant="outline" className="font-mono">
                            Readiness {a.readiness}%
                          </Badge>
                        </div>
                      </div>
                      <p className="mt-1.5 text-xs text-muted-foreground">{a.explanation}</p>
                      <div className="mt-3 flex flex-wrap gap-1.5">
                        {a.strong_skills.map((s) => (
                          <Badge
                            key={s.key}
                            variant="outline"
                            className="border-emerald-500/30 bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 text-xs"
                          >
                            ✓ {s.label}
                          </Badge>
                        ))}
                        {a.missing_skills.map((s) => (
                          <Badge
                            key={s.key}
                            variant="outline"
                            className="border-destructive/30 bg-destructive/10 text-destructive text-xs"
                          >
                            Gap: {s.label}
                          </Badge>
                        ))}
                        {a.days_to_close_gaps > 0 && (
                          <span className="ml-1 self-center font-mono text-xs text-muted-foreground">
                            (~{a.days_to_close_gaps}d upskilling)
                          </span>
                        )}
                      </div>
                    </div>
                  );
                })
              )}
            </CardContent>
          </Card>

          {/* Unassigned Candidates & Skill Gap Upskilling */}
          {result.unassigned_candidates.length > 0 && (
            <Card data-testid="unassigned-upskilling-panel">
              <CardHeader>
                <CardTitle className="font-heading">
                  Unassigned Candidates — Skill-Gap Upskilling Plan
                </CardTitle>
              </CardHeader>
              <CardContent className="flex flex-col gap-3">
                {result.unassigned_candidates.map((u) => {
                  const displayLabel =
                    revealNames || !result.fairness_metrics.blind_mode ? u.candidate_name : u.candidate_label;
                  return (
                    <div
                      key={u.candidate_id}
                      className="rounded-xl border border-warning/30 bg-warning/5 p-4"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div className="flex items-center gap-2">
                          <span className="font-semibold">{displayLabel}</span>
                          <Badge variant="outline">{u.group}</Badge>
                        </div>
                        <span className="font-mono text-xs text-muted-foreground">
                          Best fit: {u.best_role_title} ({u.best_match_score}%) · ~{u.days_to_close_gaps} days to close gaps
                        </span>
                      </div>
                      {u.top_roadmap_skills.length > 0 && (
                        <p className="mt-2 text-xs text-muted-foreground">
                          Recommended focus next: <span className="font-medium text-foreground">{u.top_roadmap_skills.join(", ")}</span>
                        </p>
                      )}
                    </div>
                  );
                })}
              </CardContent>
            </Card>
          )}

          {/* Full Score Matrix */}
          <Card data-testid="allocation-matrix-panel">
            <CardHeader>
              <CardTitle className="font-heading">Transparent Candidate × Role Score Matrix</CardTitle>
            </CardHeader>
            <CardContent className="overflow-x-auto">
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Candidate</TableHead>
                    {uniqueMatrixRoles.map((r) => (
                      <TableHead key={r.id}>{r.title}</TableHead>
                    ))}
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {uniqueMatrixCandidates.map((c) => (
                    <TableRow key={c.id}>
                      <TableCell className="font-medium">
                        {c.label} <span className="text-xs text-muted-foreground">({c.group})</span>
                      </TableCell>
                      {uniqueMatrixRoles.map((r) => {
                        const cell = cellLookup.get(`${c.id}::${r.id}`);
                        const isChosen = assignedPairs.has(`${c.id}::${r.id}`);
                        return (
                          <TableCell
                            key={r.id}
                            className={`font-mono text-xs ${
                              isChosen
                                ? "bg-emerald-500/15 font-bold text-emerald-600 dark:text-emerald-400"
                                : cell && !cell.eligible
                                  ? "text-muted-foreground/50"
                                  : ""
                            }`}
                          >
                            {cell ? `${cell.match_score}%` : "—"}
                            {isChosen ? " ★" : ""}
                          </TableCell>
                        );
                      })}
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </CardContent>
          </Card>
        </>
      )}
    </div>
  );
}
