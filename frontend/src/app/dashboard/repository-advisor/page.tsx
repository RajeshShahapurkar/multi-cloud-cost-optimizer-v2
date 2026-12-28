"use client";

import { useState, useEffect } from "react";
import {
  AlertCircle,
  ArrowRight,
  CheckCircle2,
  ChevronRight,
  Clock,
  Compass,
  Cpu,
  Database,
  ExternalLink,
  FolderGit2,
  HelpCircle,
  History,
  Layers,
  LoaderCircle,
  Network,
  Scale,
  Server,
  ShieldCheck,
  SlidersHorizontal,
  Sparkles,
  Star,
  Zap,
} from "lucide-react";
import WorkspaceHeader from "@/components/workspace-header";
import { API, useWorkspaceData } from "@/lib/use-workspace-data";

type RecommendedService = {
  category: string;
  service: string;
  tier: string;
};

type AlternativeProvider = {
  provider: string;
  provider_name: string;
  primary_services: string[];
  suitability_score: number;
  ml_confidence?: number;
  estimated_monthly_cost_range: string;
  deployment_complexity: "low" | "medium" | "high";
  scalability: "low" | "medium" | "high";
  pros: string[];
  cons: string[];
};

type AnalysisResponse = {
  repository: {
    name: string;
    full_name: string;
    owner: string;
    html_url: string;
    description: string;
    default_branch: string;
    stars: number;
    forks: number;
    primary_language: string;
    license: string;
    size_kb: number;
    updated_at: string;
  };
  inspected_files: string[];
  detected_technologies: {
    languages: string[];
    frameworks: string[];
    databases: string[];
    libraries: string[];
    containerization: {
      is_dockerized: boolean;
      ports: string[];
      base_image: string | null;
    };
  };
  classification: {
    archetype: string;
    label: string;
    description: string;
    has_frontend: boolean;
    has_backend: boolean;
    has_database: boolean;
    is_containerized: boolean;
  };
  recommendation: {
    recommended_provider: string;
    recommended_provider_name: string;
    badge: string;
    composite_score?: number;
    deployment_complexity: "low" | "medium" | "high";
    scalability: "low" | "medium" | "high";
    estimated_monthly_cost: {
      min: number;
      max: number;
      currency: string;
      formatted_range: string;
      breakdown?: {
        compute: number;
        database: number;
        storage: number;
        network: number;
        pricing_source?: string;
        retrieval_timestamp?: string;
      };
    };
    recommended_services: RecommendedService[];
    reasons: string[];
    influencing_repo_characteristics?: string[];
    advantages?: string[];
    disadvantages?: string[];
    key_tradeoff?: string;
    alternatives: AlternativeProvider[];
    evidence_vs_inference_matrix?: {
      detected_facts: string[];
      ml_inferences: string[];
      operational_assumptions: string[];
    };
    assumptions: string[];
    missing_workload_questions: {
      id: string;
      question: string;
      options: string[];
    }[];
    ml_insights?: {
      predicted_workload_class?: string;
      confidence_score?: number;
      class_probabilities?: Record<string, number>;
      top_features?: { feature: string; importance: number }[];
      model_version?: string;
    };
    ai_insights?: {
      architectural_pattern?: string;
      architectural_summary?: string;
      component_relationships?: {
        source_component: string;
        target_component: string;
        interaction_type: string;
        description: string;
      }[];
      infrastructure_requirements?: {
        resource_category: string;
        requirement_summary: string;
        confidence: string;
        evidence: string;
      }[];
      deployment_considerations?: string[];
      technical_tradeoffs?: string[];
      missing_or_unknown_aspects?: string[];
      ai_provider_used?: string;
      is_fallback?: boolean;
    };
    optimization_goal?: string;
  };
  saved: boolean;
  db_warning?: string;
};

type PastRepo = {
  id: string;
  repo_owner: string;
  repo_name: string;
  repo_url: string;
  description: string;
  stars: number;
  primary_language: string;
  created_at: string;
};

const SAMPLE_REPOS = [
  { label: "Next.js Web App", url: "https://github.com/vercel/next.js" },
  { label: "FastAPI Backend", url: "https://github.com/tiangolo/fastapi" },
  { label: "Express API", url: "https://github.com/expressjs/express" },
];

const OPTIMIZATION_GOALS = [
  { id: "balanced", label: "Balanced", desc: "Best mix of cost, performance & scale", icon: Scale },
  { id: "lowest_cost", label: "Lowest Cost", desc: "Prioritize free tiers & low monthly costs", icon: Zap },
  { id: "highest_scalability", label: "High Scale", desc: "Maximum throughput & elastic capacity", icon: Cpu },
  { id: "simplicity", label: "Simplicity", desc: "Zero-ops management & fast Git deploy", icon: Sparkles },
  { id: "enterprise", label: "Enterprise", desc: "Compliance, private VPCs & security", icon: ShieldCheck },
] as const;

export default function RepositoryAdvisorPage() {
  const { session, data, loading, refresh } = useWorkspaceData();
  const [repoUrl, setRepoUrl] = useState("");
  const [optimizationGoal, setOptimizationGoal] = useState<string>("balanced");
  const [busy, setBusy] = useState(false);
  const [progressStep, setProgressStep] = useState("");
  const [error, setError] = useState("");
  const [result, setResult] = useState<AnalysisResponse | null>(null);
  const [history, setHistory] = useState<PastRepo[]>([]);
  const [showHistory, setShowHistory] = useState(false);
  const [activeTab, setActiveTab] = useState<"overview" | "evidence" | "matrix">("overview");

  // Load past analyzed repositories if authenticated
  useEffect(() => {
    if (!session?.access_token) return;
    fetch(API + "/api/repository-advisor/history", {
      headers: { Authorization: "Bearer " + session.access_token },
    })
      .then((res) => (res.ok ? res.json() : null))
      .then((payload) => {
        if (payload?.repositories) {
          setHistory(payload.repositories);
        }
      })
      .catch(() => {});
  }, [session, result]);

  async function handleAnalyze(urlToAnalyze?: string) {
    const target = (urlToAnalyze ?? repoUrl).trim();
    if (!target) {
      setError("Please enter a valid GitHub repository URL.");
      return;
    }

    setBusy(true);
    setError("");
    setResult(null);
    setProgressStep("Connecting to GitHub API & inspecting repository structure...");

    const stepTimer1 = setTimeout(() => {
      setProgressStep("Executing ML Workload Classifier & AI Intelligence layer...");
    }, 1200);

    const stepTimer2 = setTimeout(() => {
      setProgressStep("Evaluating 9 multi-cloud providers & dynamic pricing catalogs...");
    }, 2800);

    try {
      const headers: Record<string, string> = { "Content-Type": "application/json" };
      if (session?.access_token) {
        headers["Authorization"] = "Bearer " + session.access_token;
      }

      const response = await fetch(API + "/api/repository-advisor/analyze", {
        method: "POST",
        headers,
        body: JSON.stringify({
          repo_url: target,
          optimization_goal: optimizationGoal,
        }),
      });

      const payload = await response.json();
      if (!response.ok) {
        throw new Error(payload.detail ?? "Failed to analyze repository.");
      }

      setResult(payload);
      if (payload.repository?.html_url) {
        setRepoUrl(payload.repository.html_url);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Repository analysis failed.");
    } finally {
      clearTimeout(stepTimer1);
      clearTimeout(stepTimer2);
      setBusy(false);
      setProgressStep("");
    }
  }

  if (loading) {
    return <div className="p-8 text-slate-400">Loading Repository Cloud Advisor…</div>;
  }

  return (
    <div>
      <WorkspaceHeader
        title="Repository Cloud Advisor"
        description="AI + Machine Learning Multi-Cloud Architecture Recommendation Engine evaluating AWS, Azure, GCP, OCI, IBM, DigitalOcean, Cloudflare, Render, and Vercel."
        email={data?.user.email}
        onRefresh={refresh}
      />

      <main className="mx-auto max-w-7xl space-y-6 px-5 py-7">
        {/* Intro Banner */}
        <section className="flex flex-col justify-between gap-4 md:flex-row md:items-end">
          <div>
            <div className="flex items-center gap-2">
              <span className="rounded-full border border-zinc-700 bg-zinc-900 px-3 py-1 text-xs font-semibold tracking-wider text-zinc-300">
                AI + ML MULTI-CLOUD ADVISOR
              </span>
              <span className="text-xs text-zinc-500">9 Cloud Platforms Evaluated</span>
            </div>
            <h2 className="mt-2 text-2xl font-bold tracking-tight text-white">
              Which cloud should host your project?
            </h2>
            <p className="mt-1.5 max-w-3xl text-sm leading-6 text-slate-400">
              Enter any public GitHub repository. Our engine extracts component relationships, runs a trained Machine Learning suitability model, calculates real catalog pricing, and ranks the optimal cloud architecture.
            </p>
          </div>

          {history.length > 0 && (
            <button
              onClick={() => setShowHistory(!showHistory)}
              className="flex shrink-0 items-center gap-2 rounded-xl border border-zinc-700 bg-zinc-900/60 px-4 py-2 text-xs font-medium text-zinc-300 transition hover:border-zinc-500 hover:text-white"
            >
              <History className="h-4 w-4 text-white" />
              <span>{showHistory ? "Hide Past Analyses" : `Past Analyses (${history.length})`}</span>
            </button>
          )}
        </section>

        {/* History Drawer */}
        {showHistory && history.length > 0 && (
          <section className="rounded-2xl border border-slate-800 bg-slate-900/70 p-5">
            <h3 className="text-sm font-semibold text-slate-200">Previously Analyzed Repositories</h3>
            <div className="mt-3 grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
              {history.map((h) => (
                <button
                  key={h.id}
                  onClick={() => {
                    setShowHistory(false);
                    setRepoUrl(h.repo_url);
                    handleAnalyze(h.repo_url);
                  }}
                  className="flex items-start justify-between rounded-xl border border-zinc-800 bg-slate-950 p-3 text-left transition hover:border-zinc-500 hover:bg-zinc-900"
                >
                  <div className="min-w-0">
                    <p className="truncate text-xs font-semibold text-slate-200">
                      {h.repo_owner}/{h.repo_name}
                    </p>
                    <p className="mt-1 text-[11px] text-slate-500">
                      {h.primary_language || "Multi-language"} · {h.stars} ★
                    </p>
                  </div>
                  <ChevronRight className="h-4 w-4 shrink-0 text-slate-600" />
                </button>
              ))}
            </div>
          </section>
        )}

        {/* Input Card */}
        <section className="rounded-2xl border border-slate-800 bg-slate-900/60 p-5 sm:p-6 space-y-4">
          <div>
            <label htmlFor="repo-url-input" className="block text-xs font-medium text-slate-300">
              GitHub Repository URL or shorthand
            </label>
            <div className="mt-2 flex flex-col gap-3 sm:flex-row">
              <div className="relative flex-1">
                <FolderGit2 className="absolute left-3.5 top-3.5 h-4 w-4 text-slate-500" />
                <input
                  id="repo-url-input"
                  type="text"
                  placeholder="https://github.com/owner/repository or owner/repository"
                  value={repoUrl}
                  onChange={(e) => setRepoUrl(e.target.value)}
                  onKeyDown={(e) => e.key === "Enter" && !busy && handleAnalyze()}
                  className="w-full rounded-xl border border-zinc-700 bg-zinc-950 py-3 pl-10 pr-4 text-sm text-white placeholder-zinc-500 outline-none transition focus:border-white"
                />
              </div>
              <button
                onClick={() => handleAnalyze()}
                disabled={busy || !repoUrl.trim()}
                className="flex shrink-0 items-center justify-center gap-2 rounded-xl bg-white px-6 py-3 text-sm font-semibold text-black transition hover:bg-zinc-200 disabled:opacity-50"
              >
                {busy ? <LoaderCircle className="h-4 w-4 animate-spin text-black" /> : <Compass className="h-4 w-4" />}
                <span>{busy ? "Analyzing…" : "Analyze Architecture"}</span>
              </button>
            </div>
          </div>

          {/* Optimization Goal Selector */}
          <div>
            <div className="flex items-center gap-2 text-xs font-medium text-zinc-300">
              <SlidersHorizontal className="h-3.5 w-3.5 text-white" />
              <span>Optimization Preference:</span>
            </div>
            <div className="mt-2 grid grid-cols-2 gap-2 sm:grid-cols-3 lg:grid-cols-5">
              {OPTIMIZATION_GOALS.map((goal) => {
                const Icon = goal.icon;
                const isSelected = optimizationGoal === goal.id;
                return (
                  <button
                    key={goal.id}
                    type="button"
                    onClick={() => setOptimizationGoal(goal.id)}
                    className={`flex flex-col items-start rounded-xl border p-2.5 text-left transition ${
                      isSelected
                        ? "border-white bg-white/10 text-white ring-1 ring-white/20"
                        : "border-zinc-800 bg-zinc-950/70 text-zinc-400 hover:border-zinc-700 hover:text-zinc-200"
                    }`}
                  >
                    <div className="flex items-center gap-1.5">
                      <Icon className={`h-3.5 w-3.5 ${isSelected ? "text-white" : "text-zinc-500"}`} />
                      <span className="text-xs font-bold">{goal.label}</span>
                    </div>
                    <span className="mt-1 text-[10px] leading-tight text-zinc-500">{goal.desc}</span>
                  </button>
                );
              })}
            </div>
          </div>

          {/* Quick picks */}
          <div className="flex flex-wrap items-center gap-2 text-xs text-slate-500 pt-1">
            <span>Quick try:</span>
            {SAMPLE_REPOS.map((sample) => (
              <button
                key={sample.label}
                onClick={() => {
                  setRepoUrl(sample.url);
                  handleAnalyze(sample.url);
                }}
                disabled={busy}
                className="rounded-lg border border-slate-800 bg-slate-950 px-2.5 py-1 text-slate-400 transition hover:border-slate-700 hover:text-slate-200"
              >
                {sample.label}
              </button>
            ))}
          </div>

          {/* Progress state */}
          {busy && (
            <div className="flex items-center gap-3 rounded-xl border border-zinc-700 bg-zinc-900 p-3 text-xs text-zinc-200">
              <LoaderCircle className="h-4 w-4 animate-spin text-white" />
              <span>{progressStep || "Analyzing repository architecture..."}</span>
            </div>
          )}

          {error && (
            <div className="flex items-start gap-2.5 rounded-xl border border-zinc-700 bg-zinc-900 p-3.5 text-xs text-zinc-200">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-white" />
              <div>
                <p className="font-semibold">Analysis Failed</p>
                <p className="mt-0.5">{error}</p>
              </div>
            </div>
          )}
        </section>

        {/* Results Area */}
        {result && (
          <div className="space-y-6">
            {/* Top Recommended Provider Card */}
            <section className="relative overflow-hidden rounded-2xl border border-zinc-700 bg-gradient-to-br from-zinc-900 via-zinc-950 to-black p-6 sm:p-7">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div className="flex items-center gap-2 text-white">
                  <CheckCircle2 className="h-5 w-5" />
                  <span className="text-xs font-bold tracking-widest uppercase">
                    Ranked #1 Cloud Deployment Architecture
                  </span>
                </div>
                <div className="flex items-center gap-2">
                  {result.recommendation.ml_insights && (
                    <span className="rounded-full border border-zinc-700 bg-zinc-800 px-3 py-1 text-xs font-semibold text-zinc-200">
                      ML Confidence: {Math.round((result.recommendation.ml_insights.confidence_score ?? 0.88) * 100)}%
                    </span>
                  )}
                  <span className="rounded-full border border-zinc-600 bg-zinc-800 px-3 py-1 text-xs font-semibold text-white">
                    {result.recommendation.badge}
                  </span>
                </div>
              </div>

              <div className="mt-4 flex flex-col justify-between gap-6 lg:flex-row lg:items-center">
                <div>
                  <h3 className="text-3xl font-extrabold text-white sm:text-4xl">
                    {result.recommendation.recommended_provider_name}
                  </h3>
                  <p className="mt-1 text-sm text-zinc-300">
                    Highest multi-objective score for your detected{" "}
                    <span className="font-medium text-white">{result.classification.label}</span>.
                  </p>
                </div>

                <div className="flex shrink-0 flex-wrap items-center gap-3">
                  <div className="rounded-xl border border-zinc-800 bg-zinc-950/80 px-4 py-3">
                    <p className="text-[11px] text-zinc-400">Dynamic Cost Range</p>
                    <p className="mt-0.5 text-xl font-bold text-white tabular-nums">
                      {result.recommendation.estimated_monthly_cost.formatted_range}
                    </p>
                  </div>
                  <div className="rounded-xl border border-slate-800 bg-slate-950/80 px-4 py-3">
                    <p className="text-[11px] text-slate-400">Complexity</p>
                    <p className="mt-0.5 text-base font-bold capitalize text-slate-100">
                      {result.recommendation.deployment_complexity}
                    </p>
                  </div>
                  <div className="rounded-xl border border-slate-800 bg-slate-950/80 px-4 py-3">
                    <p className="text-[11px] text-slate-400">Scalability</p>
                    <p className="mt-0.5 text-base font-bold capitalize text-slate-100">
                      {result.recommendation.scalability}
                    </p>
                  </div>
                </div>
              </div>

              {/* Workload Profile Pill Bar */}
              {result.recommendation.ml_insights && (
                <div className="mt-5 flex flex-wrap items-center gap-2 border-t border-slate-800/80 pt-4 text-xs">
                  <span className="text-slate-400">ML Workload Profile:</span>
                  <span className="rounded-lg bg-zinc-800 px-2.5 py-1 font-semibold text-white">
                    {result.recommendation.ml_insights.predicted_workload_class?.replace(/_/g, " ").toUpperCase()}
                  </span>
                  <span className="text-slate-500">·</span>
                  <span className="text-slate-400">Model Version:</span>
                  <span className="font-mono text-slate-300">{result.recommendation.ml_insights.model_version}</span>
                  {result.recommendation.estimated_monthly_cost.breakdown && (
                    <>
                      <span className="text-slate-500">·</span>
                      <span className="text-slate-400">Rate Source:</span>
                      <span className="text-slate-300">{result.recommendation.estimated_monthly_cost.breakdown.pricing_source}</span>
                    </>
                  )}
                </div>
              )}

              {/* Rationale bullet points */}
              <div className="mt-5 border-t border-slate-800/80 pt-4">
                <p className="text-xs font-semibold tracking-wider text-slate-400 uppercase">
                  Why this architecture fits your repository:
                </p>
                <ul className="mt-2.5 grid gap-2 text-sm text-slate-300 sm:grid-cols-2">
                  {result.recommendation.reasons.map((reason, idx) => (
                    <li key={idx} className="flex items-start gap-2">
                      <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-white" />
                      <span>{reason}</span>
                    </li>
                  ))}
                </ul>
              </div>
            </section>

            {/* AI Architecture & Component Topology Card */}
            {result.recommendation.ai_insights && (
              <section className="rounded-2xl border border-zinc-800 bg-zinc-900/60 p-5 sm:p-6">
                <div className="flex items-center gap-2 text-white">
                  <Network className="h-4 w-4" />
                  <h3 className="font-semibold text-white">AI-Inferred Component Topology & Architecture Pattern</h3>
                </div>
                <p className="mt-1 text-sm font-medium text-slate-200">
                  {result.recommendation.ai_insights.architectural_pattern}
                </p>
                <p className="mt-1 text-xs text-slate-400 leading-relaxed">
                  {result.recommendation.ai_insights.architectural_summary}
                </p>

                {/* Component Relationships */}
                {result.recommendation.ai_insights.component_relationships &&
                  result.recommendation.ai_insights.component_relationships.length > 0 && (
                    <div className="mt-4 border-t border-slate-800 pt-3">
                      <p className="text-xs font-semibold text-slate-400">Component Interactions:</p>
                      <div className="mt-2 grid gap-2 sm:grid-cols-2">
                        {result.recommendation.ai_insights.component_relationships.map((rel, idx) => (
                          <div key={idx} className="rounded-xl border border-zinc-800 bg-zinc-950 p-3 text-xs">
                            <div className="flex items-center gap-2 text-white font-semibold">
                              <span>{rel.source_component}</span>
                              <ArrowRight className="h-3.5 w-3.5 shrink-0 text-zinc-500" />
                              <span>{rel.target_component}</span>
                            </div>
                            <p className="mt-1 text-zinc-400 leading-normal">{rel.description}</p>
                          </div>
                        ))}
                      </div>
                    </div>
                  )}
              </section>
            )}

            {/* Repository Info & Detected Tech */}
            <div className="grid gap-6 lg:grid-cols-2">
              <section className="rounded-2xl border border-zinc-800 bg-zinc-900/60 p-5 sm:p-6">
                <div className="flex items-center justify-between gap-2">
                  <h3 className="font-semibold text-white">Repository Overview</h3>
                  <a
                    href={result.repository.html_url}
                    target="_blank"
                    rel="noreferrer"
                    className="flex items-center gap-1 text-xs text-white hover:underline"
                  >
                    <span>View on GitHub</span>
                    <ExternalLink className="h-3 w-3" />
                  </a>
                </div>

                <div className="mt-4 space-y-3 text-xs">
                  <div>
                    <span className="text-slate-500">Repository Name:</span>
                    <p className="mt-0.5 text-sm font-semibold text-slate-200">
                      {result.repository.full_name}
                    </p>
                  </div>
                  <div>
                    <span className="text-slate-500">Description:</span>
                    <p className="mt-0.5 text-slate-300">{result.repository.description || "No description provided."}</p>
                  </div>
                  <div className="grid grid-cols-2 gap-3 pt-2 sm:grid-cols-4">
                    <div className="rounded-xl bg-slate-950 p-2.5">
                      <span className="text-[10px] text-slate-500">Stars</span>
                      <p className="mt-0.5 font-bold text-slate-200">★ {result.repository.stars.toLocaleString()}</p>
                    </div>
                    <div className="rounded-xl bg-slate-950 p-2.5">
                      <span className="text-[10px] text-slate-500">Primary Language</span>
                      <p className="mt-0.5 font-bold text-slate-200">{result.repository.primary_language}</p>
                    </div>
                    <div className="rounded-xl bg-slate-950 p-2.5">
                      <span className="text-[10px] text-slate-500">Default Branch</span>
                      <p className="mt-0.5 font-bold text-slate-200">{result.repository.default_branch}</p>
                    </div>
                    <div className="rounded-xl bg-slate-950 p-2.5">
                      <span className="text-[10px] text-slate-500">License</span>
                      <p className="mt-0.5 font-bold text-slate-200">{result.repository.license}</p>
                    </div>
                  </div>
                </div>

                <div className="mt-5 border-t border-slate-800 pt-4">
                  <span className="text-xs text-slate-500">Inspected Configuration Files:</span>
                  <div className="mt-2 flex flex-wrap gap-1.5">
                    {result.inspected_files.map((file) => (
                      <span
                        key={file}
                        className="rounded-lg border border-zinc-800 bg-zinc-950 px-2 py-1 text-[11px] font-mono text-zinc-200"
                      >
                        {file}
                      </span>
                    ))}
                  </div>
                </div>
              </section>

              {/* Detected Tech Breakdown */}
              <section className="rounded-2xl border border-slate-800 bg-slate-900/60 p-5 sm:p-6">
                <h3 className="font-semibold text-white">Detected Architecture & Tech Stack</h3>

                <div className="mt-4 space-y-4 text-xs">
                  <div>
                    <span className="text-slate-500">Application Classification:</span>
                    <div className="mt-1.5 flex items-center gap-2">
                      <span className="rounded-full border border-zinc-700 bg-zinc-800 px-3 py-1 font-semibold text-white">
                        {result.classification.label}
                      </span>
                    </div>
                    <p className="mt-1 text-slate-400">{result.classification.description}</p>
                  </div>

                  <div>
                    <span className="text-slate-500">Frameworks:</span>
                    <div className="mt-1.5 flex flex-wrap gap-1.5">
                      {result.detected_technologies.frameworks.length > 0 ? (
                        result.detected_technologies.frameworks.map((f) => (
                          <span
                            key={f}
                            className="rounded-lg bg-slate-800 px-2.5 py-1 text-xs font-medium text-slate-200"
                          >
                            {f}
                          </span>
                        ))
                      ) : (
                        <span className="text-slate-500">None explicitly identified</span>
                      )}
                    </div>
                  </div>

                  <div>
                    <span className="text-slate-500">Databases & Storage:</span>
                    <div className="mt-1.5 flex flex-wrap gap-1.5">
                      {result.detected_technologies.databases.length > 0 ? (
                        result.detected_technologies.databases.map((db) => (
                          <span
                            key={db}
                            className="rounded-lg bg-zinc-800 px-2.5 py-1 text-xs font-medium text-white"
                          >
                            {db}
                          </span>
                        ))
                      ) : (
                        <span className="text-slate-500">No database client detected in dependencies</span>
                      )}
                    </div>
                  </div>

                  <div>
                    <span className="text-slate-500">Containerization:</span>
                    <p className="mt-1 text-slate-300">
                      {result.detected_technologies.containerization.is_dockerized
                        ? `Dockerfile detected${
                            result.detected_technologies.containerization.base_image
                              ? ` (Base: ${result.detected_technologies.containerization.base_image})`
                              : ""
                          }${
                            result.detected_technologies.containerization.ports.length > 0
                              ? ` · Exposed Ports: ${result.detected_technologies.containerization.ports.join(", ")}`
                              : ""
                          }`
                        : "No Dockerfile found (standard code deployment)."}
                    </p>
                  </div>
                </div>
              </section>
            </div>

            {/* Recommended Services Breakdown */}
            <section className="rounded-2xl border border-slate-800 bg-slate-900/60 p-5 sm:p-6">
              <h3 className="font-semibold text-white">Recommended Deployment Services</h3>
              <p className="mt-1 text-xs text-slate-400">
                Components suggested on {result.recommendation.recommended_provider_name} to run this project:
              </p>

              <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
                {result.recommendation.recommended_services.map((item, idx) => (
                  <div key={idx} className="rounded-xl border border-slate-800 bg-slate-950 p-4">
                    <p className="text-[11px] font-medium text-slate-500 uppercase tracking-wider">
                      {item.category}
                    </p>
                    <p className="mt-1.5 text-sm font-semibold text-slate-100">{item.service}</p>
                    <p className="mt-1 text-xs text-zinc-400">{item.tier}</p>
                  </div>
                ))}
              </div>
            </section>

            {/* Evidence vs Inference vs Operational Assumptions Matrix */}
            {result.recommendation.evidence_vs_inference_matrix && (
              <section className="rounded-2xl border border-zinc-800 bg-zinc-900/60 p-5 sm:p-6">
                <div className="flex items-center gap-2 text-white">
                  <ShieldCheck className="h-4 w-4" />
                  <h3 className="font-semibold text-white">Evidence & Prediction Transparency Matrix</h3>
                </div>
                <p className="mt-1 text-xs text-zinc-400">
                  Clear separation between detected repository facts, machine learning predictions, and operational assumptions:
                </p>

                <div className="mt-4 grid gap-4 lg:grid-cols-3 text-xs">
                  <div className="rounded-xl border border-zinc-800 bg-zinc-950 p-4">
                    <div className="flex items-center gap-2 text-white font-semibold mb-2">
                      <FolderGit2 className="h-3.5 w-3.5" />
                      <span>1. Scanned Repository Facts</span>
                    </div>
                    <ul className="space-y-1.5 text-zinc-300">
                      {result.recommendation.evidence_vs_inference_matrix.detected_facts.map((fact, idx) => (
                        <li key={idx} className="flex items-start gap-1.5">
                          <span className="text-zinc-500">•</span>
                          <span>{fact}</span>
                        </li>
                      ))}
                    </ul>
                  </div>

                  <div className="rounded-xl border border-zinc-800 bg-zinc-950 p-4">
                    <div className="flex items-center gap-2 text-white font-semibold mb-2">
                      <Cpu className="h-3.5 w-3.5" />
                      <span>2. Machine Learning Predictions</span>
                    </div>
                    <ul className="space-y-1.5 text-zinc-300">
                      {result.recommendation.evidence_vs_inference_matrix.ml_inferences.map((inf, idx) => (
                        <li key={idx} className="flex items-start gap-1.5">
                          <span className="text-zinc-500">•</span>
                          <span>{inf}</span>
                        </li>
                      ))}
                    </ul>
                  </div>

                  <div className="rounded-xl border border-zinc-800 bg-zinc-950 p-4">
                    <div className="flex items-center gap-2 text-white font-semibold mb-2">
                      <Clock className="h-3.5 w-3.5" />
                      <span>3. Operational Assumptions</span>
                    </div>
                    <ul className="space-y-1.5 text-zinc-300">
                      {result.recommendation.evidence_vs_inference_matrix.operational_assumptions.map((assump, idx) => (
                        <li key={idx} className="flex items-start gap-1.5">
                          <span className="text-zinc-500">•</span>
                          <span>{assump}</span>
                        </li>
                      ))}
                    </ul>
                  </div>
                </div>
              </section>
            )}

            {/* Alternatives Comparison Table (9 Providers) */}
            <section className="rounded-2xl border border-slate-800 bg-slate-900/60 p-5 sm:p-6">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h3 className="font-semibold text-white">9-Cloud Provider Comparison Matrix</h3>
                  <p className="mt-1 text-xs text-slate-400">
                    Ranked deployment architectures using multi-objective optimization for goal:{" "}
                    <span className="font-semibold text-white">
                      {result.recommendation.optimization_goal?.replace(/_/g, " ").toUpperCase()}
                    </span>
                  </p>
                </div>
              </div>

              <div className="mt-4 overflow-x-auto">
                <table className="w-full min-w-[760px] text-left text-xs">
                  <thead className="border-b border-slate-800 text-[11px] uppercase tracking-wider text-slate-500">
                    <tr>
                      <th className="py-3 pr-4">Provider</th>
                      <th className="pr-4">Composite Score</th>
                      <th className="pr-4">Dynamic Cost Range</th>
                      <th className="pr-4">Complexity</th>
                      <th className="pr-4">Primary Services</th>
                      <th>Key Trade-Off</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-800/60">
                    {result.recommendation.alternatives.map((alt) => {
                      const isTop = alt.provider === result.recommendation.recommended_provider;
                      return (
                        <tr
                          key={alt.provider}
                          className={isTop ? "bg-zinc-800/40 font-medium" : "text-zinc-300"}
                        >
                          <td className="py-3.5 pr-4">
                            <div className="flex items-center gap-2">
                              <span className="font-semibold text-white">{alt.provider_name}</span>
                              {isTop && (
                                <span className="rounded border border-zinc-600 bg-zinc-800 px-1.5 py-0.5 text-[10px] font-bold text-white">
                                  #1 FIT
                                </span>
                              )}
                            </div>
                          </td>
                          <td className="pr-4">
                            <div className="flex items-center gap-1.5">
                              <span className="rounded-md bg-zinc-800 px-2 py-1 font-bold text-white">
                                {alt.suitability_score.toFixed(1)} / 100
                              </span>
                            </div>
                          </td>
                          <td className="pr-4 font-semibold text-white tabular-nums">
                            {alt.estimated_monthly_cost_range}
                          </td>
                          <td className="pr-4 capitalize">
                            <span
                              className={
                                alt.deployment_complexity === "low"
                                  ? "text-white font-medium"
                                  : alt.deployment_complexity === "medium"
                                  ? "text-zinc-300"
                                  : "text-zinc-400"
                              }
                            >
                              {alt.deployment_complexity}
                            </span>
                          </td>
                          <td className="pr-4 text-slate-400">
                            {alt.primary_services.slice(0, 2).join(", ")}
                          </td>
                          <td className="text-slate-400">
                            {alt.cons[0] || "Standard cloud maintenance requirements"}
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            </section>

            {/* Assumptions & Next Steps */}
            <div className="grid gap-6 lg:grid-cols-2">
              <section className="rounded-2xl border border-zinc-800 bg-zinc-900/60 p-5">
                <div className="flex items-center gap-2 text-zinc-300">
                  <HelpCircle className="h-4 w-4 text-white" />
                  <h3 className="font-semibold text-sm text-white">Transparent Cost & Sizing Assumptions</h3>
                </div>
                <ul className="mt-3 space-y-2 text-xs leading-5 text-zinc-400">
                  {result.recommendation.assumptions.map((item, idx) => (
                    <li key={idx} className="flex items-start gap-2">
                      <span className="text-zinc-500">•</span>
                      <span>{item}</span>
                    </li>
                  ))}
                </ul>
              </section>

              <section className="rounded-2xl border border-zinc-800 bg-zinc-900/60 p-5">
                <div className="flex items-center gap-2 text-zinc-300">
                  <Sparkles className="h-4 w-4 text-white" />
                  <h3 className="font-semibold text-sm text-white">Refine with Your Workload Parameters</h3>
                </div>
                <p className="mt-1 text-xs text-zinc-400">
                  Need a granular component-by-component breakdown or specific single/multi-cloud architecture blueprint?
                </p>
                <div className="mt-4 rounded-xl border border-zinc-800 bg-zinc-950 p-4">
                  <p className="text-xs text-zinc-300">
                    Use the <span className="font-semibold text-white">Resource Architecture Optimizer</span> to map individual components (Frontend, Backend, Database, Storage) across AWS, Azure, and GCP.
                  </p>
                  <a
                    href="/dashboard/resource-optimizer"
                    className="mt-3 inline-flex items-center gap-1.5 text-xs font-semibold text-white hover:text-zinc-300 hover:underline"
                  >
                    <span>Launch Resource Architecture Optimizer</span>
                    <ArrowRight className="h-3.5 w-3.5" />
                  </a>
                </div>
              </section>
            </div>
          </div>
        )}
      </main>
    </div>
  );
}
