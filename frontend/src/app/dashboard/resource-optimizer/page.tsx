"use client";

import { useState, useEffect } from "react";
import {
  AlertCircle,
  ArrowRight,
  Boxes,
  CheckCircle2,
  ChevronDown,
  Download,
  FileText,
  Filter,
  FolderGit2,
  Globe,
  HelpCircle,
  History,
  Layers,
  LoaderCircle,
  RefreshCw,
  Server,
  Settings2,
  Sparkles,
} from "lucide-react";
import WorkspaceHeader from "@/components/workspace-header";
import ArchitectureDiagram from "@/components/architecture-diagram";
import { API, useWorkspaceData } from "@/lib/use-workspace-data";

type ComponentItem = {
  id: string;
  name: string;
  category: string;
  status: "detected" | "inferred" | "optional";
  active: boolean;
  description: string;
  detected_tech?: string[];
};

type ArchitectureResponse = {
  workload_assumptions: Record<string, any>;
  architectures: {
    multi_cloud: any;
    single_cloud_aws: any;
    single_cloud_azure: any;
    single_cloud_gcp: any;
  };
  diagram: {
    nodes: any[];
    edges: any[];
  };
  saved: boolean;
  db_warning?: string;
};

type PastRepo = {
  id: string;
  repo_owner: string;
  repo_name: string;
  repo_url: string;
  primary_language: string;
  stars: number;
};

export default function ResourceOptimizerPage() {
  const { session, data, loading, refresh } = useWorkspaceData();

  const [repoUrl, setRepoUrl] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [history, setHistory] = useState<PastRepo[]>([]);
  const [showHistory, setShowHistory] = useState(false);

  // Components state
  const [components, setComponents] = useState<ComponentItem[]>([]);
  const [repoMeta, setRepoMeta] = useState<any>(null);

  // Workload assumptions
  const [requests, setRequests] = useState("100000");
  const [vcpu, setVcpu] = useState("1");
  const [memory, setMemory] = useState("2");
  const [dbStorage, setDbStorage] = useState("10");
  const [fileStorage, setFileStorage] = useState("20");

  // Selected architecture tab
  const [activeTab, setActiveTab] = useState<
    "multi_cloud" | "single_cloud_aws" | "single_cloud_azure" | "single_cloud_gcp"
  >("multi_cloud");

  // Recommendation result
  const [result, setResult] = useState<ArchitectureResponse | null>(null);

  // Load past analyzed repositories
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
  }, [session]);

  // Handle repository breakdown
  async function decomposeRepo(targetUrl?: string) {
    const url = (targetUrl ?? repoUrl).trim();
    if (!url) {
      setError("Please enter a GitHub repository URL.");
      return;
    }

    setBusy(true);
    setError("");
    setResult(null);

    try {
      const headers: Record<string, string> = { "Content-Type": "application/json" };
      if (session?.access_token) {
        headers["Authorization"] = "Bearer " + session.access_token;
      }

      const res = await fetch(API + "/api/resource-optimizer/decompose", {
        method: "POST",
        headers,
        body: JSON.stringify({ repo_url: url }),
      });

      const payload = await res.json();
      if (!res.ok) {
        throw new Error(payload.detail ?? "Could not decompose repository components.");
      }

      setComponents(payload.components);
      setRepoMeta(payload.repository);
      if (payload.repository?.html_url) {
        setRepoUrl(payload.repository.html_url);
      }

      // Automatically generate architecture
      await generateArchitecture(payload.components, payload.repository);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Component decomposition failed.");
    } finally {
      setBusy(false);
    }
  }

  // Generate architecture based on components & workload
  async function generateArchitecture(
    compsToUse: ComponentItem[],
    meta?: any
  ) {
    setBusy(true);
    setError("");

    try {
      const headers: Record<string, string> = { "Content-Type": "application/json" };
      if (session?.access_token) {
        headers["Authorization"] = "Bearer " + session.access_token;
      }

      const workloadPayload = {
        monthly_requests: Number(requests) || 100000,
        active_hours_per_month: 730,
        backend_vcpu: Number(vcpu) || 1.0,
        backend_memory_gb: Number(memory) || 2.0,
        database_storage_gb: Number(dbStorage) || 10.0,
        object_storage_gb: Number(fileStorage) || 20.0,
      };

      const res = await fetch(API + "/api/resource-optimizer/recommend", {
        method: "POST",
        headers,
        body: JSON.stringify({
          components: compsToUse,
          workload: workloadPayload,
          repo_meta: meta ?? repoMeta,
        }),
      });

      const payload = await res.json();
      if (!res.ok) {
        throw new Error(payload.detail ?? "Architecture generation failed.");
      }

      setResult(payload);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Architecture generation failed.");
    } finally {
      setBusy(false);
    }
  }

  function toggleComponent(id: string) {
    const updated = components.map((c) => (c.id === id ? { ...c, active: !c.active } : c));
    setComponents(updated);
    generateArchitecture(updated);
  }

  // Export Architecture Blueprint Report
  function exportReport(format: "json" | "markdown") {
    if (!result) return;
    const currentArch = result.architectures[activeTab];

    let content = "";
    let mimeType = "application/json";
    let filename = `architecture-report-${activeTab}.json`;

    if (format === "json") {
      content = JSON.stringify(
        {
          project: repoMeta?.full_name || "Application",
          architecture_mode: activeTab,
          total_estimated_monthly_cost: currentArch.total_monthly_cost,
          currency: "USD",
          workload_assumptions: result.workload_assumptions,
          components: currentArch.mapping,
        },
        null,
        2
      );
    } else {
      mimeType = "text/markdown";
      filename = `architecture-report-${activeTab}.md`;
      content = [
        `# Cloud Architecture Blueprint: ${currentArch.title}`,
        `**Project**: ${repoMeta?.full_name || "Application Architecture"}`,
        `**Estimated Monthly Spend**: $${currentArch.total_monthly_cost.toFixed(2)} USD`,
        "",
        "## Component Services Breakdown",
        "| Component | Selected Service | Provider | Complexity | Monthly Estimate | Rationale |",
        "|---|---|---|---|---|---|",
        ...currentArch.mapping.map(
          (m: any) =>
            `| ${m.component_name} | ${m.selected_service.service_name} | ${m.selected_service.provider.toUpperCase()} | ${m.selected_service.operational_complexity} | $${m.selected_service.monthly_cost_estimate.toFixed(2)} | ${m.rationale} |`
        ),
        "",
        "## Workload Assumptions",
        `- Monthly Requests: ${result.workload_assumptions.monthly_requests?.toLocaleString()}`,
        `- Backend Compute: ${result.workload_assumptions.backend_vcpu} vCPU / ${result.workload_assumptions.backend_memory_gb} GB RAM`,
        `- Database Storage: ${result.workload_assumptions.database_storage_gb} GB`,
        `- Object Storage: ${result.workload_assumptions.object_storage_gb} GB`,
        "",
        "*Advisory FinOps Blueprint generated by Multi-Cloud Cost Optimizer v2.*",
      ].join("\n");
    }

    const blob = new Blob([content], { type: mimeType });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = filename;
    link.click();
    URL.revokeObjectURL(url);
  }

  if (loading) {
    return <div className="p-8 text-slate-400">Loading Resource Architecture Optimizer…</div>;
  }

  const currentArch = result ? result.architectures[activeTab] : null;

  return (
    <div>
      <WorkspaceHeader
        title="Resource Architecture Optimizer"
        description="Decompose applications into discrete tiers and design single-cloud or best-of-breed multi-cloud architectures."
        email={data?.user.email}
        onRefresh={refresh}
      />

      <main className="mx-auto max-w-7xl space-y-6 px-5 py-7">
        {/* Intro */}
        <section className="flex flex-col justify-between gap-4 md:flex-row md:items-end">
          <div>
            <div className="flex items-center gap-2">
              <span className="rounded-full border border-zinc-700 bg-zinc-900 px-3 py-1 text-xs font-semibold tracking-wider text-zinc-300">
                RESOURCE ARCHITECTURE OPTIMIZER
              </span>
              <span className="text-xs text-zinc-500">Component-Level Cloud Sizing</span>
            </div>
            <h2 className="mt-2 text-2xl font-bold tracking-tight text-white">
              Map and optimize every tier of your application
            </h2>
            <p className="mt-1.5 max-w-3xl text-sm leading-6 text-slate-400">
              Select or analyze a GitHub repository. We inspect every tier (Frontend, API, Database, Storage, Cache, Auth, Queues) and match each component to the optimal service on AWS, Azure, GCP, or managed platforms.
            </p>
          </div>

          {history.length > 0 && (
            <button
              onClick={() => setShowHistory(!showHistory)}
              className="flex shrink-0 items-center gap-2 rounded-xl border border-zinc-700 bg-zinc-900/60 px-4 py-2 text-xs font-medium text-zinc-300 transition hover:border-zinc-500 hover:text-white"
            >
              <History className="h-4 w-4 text-white" />
              <span>{showHistory ? "Hide Analyzed Projects" : `Choose Analyzed Project (${history.length})`}</span>
            </button>
          )}
        </section>

        {/* History drawer */}
        {showHistory && history.length > 0 && (
          <section className="rounded-2xl border border-slate-800 bg-slate-900/70 p-5">
            <h3 className="text-sm font-semibold text-slate-200">Pick an Analyzed Repository</h3>
            <div className="mt-3 grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
              {history.map((h) => (
                <button
                  key={h.id}
                  onClick={() => {
                    setShowHistory(false);
                    setRepoUrl(h.repo_url);
                    decomposeRepo(h.repo_url);
                  }}
                  className="flex items-start justify-between rounded-xl border border-zinc-800 bg-zinc-950 p-3 text-left transition hover:border-zinc-500 hover:bg-zinc-900"
                >
                  <div className="min-w-0">
                    <p className="truncate text-xs font-semibold text-slate-200">
                      {h.repo_owner}/{h.repo_name}
                    </p>
                    <p className="mt-1 text-[11px] text-slate-500">
                      {h.primary_language} · {h.stars} ★
                    </p>
                  </div>
                  <ArrowRight className="h-4 w-4 shrink-0 text-slate-600" />
                </button>
              ))}
            </div>
          </section>
        )}

        {/* Repository URL Input */}
        <section className="rounded-2xl border border-slate-800 bg-slate-900/60 p-5 sm:p-6">
          <label htmlFor="res-repo-url" className="block text-xs font-medium text-slate-300">
            Submit a GitHub repository URL for component decomposition
          </label>
          <div className="mt-2 flex flex-col gap-3 sm:flex-row">
            <div className="relative flex-1">
              <FolderGit2 className="absolute left-3.5 top-3.5 h-4 w-4 text-slate-500" />
              <input
                id="res-repo-url"
                type="text"
                placeholder="https://github.com/owner/repository"
                value={repoUrl}
                onChange={(e) => setRepoUrl(e.target.value)}
                onKeyDown={(e) => e.key === "Enter" && !busy && decomposeRepo()}
                className="w-full rounded-xl border border-zinc-700 bg-zinc-950 py-3 pl-10 pr-4 text-sm text-white placeholder-zinc-500 outline-none transition focus:border-white"
              />
            </div>
            <button
              onClick={() => decomposeRepo()}
              disabled={busy || !repoUrl.trim()}
              className="flex shrink-0 items-center justify-center gap-2 rounded-xl bg-white px-6 py-3 text-sm font-semibold text-black transition hover:bg-zinc-200 disabled:opacity-50"
            >
              {busy ? <LoaderCircle className="h-4 w-4 animate-spin text-black" /> : <Boxes className="h-4 w-4" />}
              <span>{busy ? "Decomposing…" : "Decompose Architecture"}</span>
            </button>
          </div>

          {error && (
            <div className="mt-4 flex items-start gap-2.5 rounded-xl border border-zinc-700 bg-zinc-900 p-3.5 text-xs text-zinc-200">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-white" />
              <div>
                <p className="font-semibold">Action Failed</p>
                <p className="mt-0.5">{error}</p>
              </div>
            </div>
          )}
        </section>

        {/* If components are available */}
        {components.length > 0 && (
          <div className="space-y-6">
            {/* Component Filter / Toggles & Workload Parameters */}
            <div className="grid gap-6 lg:grid-cols-[1.2fr_.8fr]">
              {/* Active Application Components */}
              <section className="rounded-2xl border border-slate-800 bg-slate-900/60 p-5 sm:p-6">
                <div className="flex items-center justify-between gap-2 border-b border-slate-800 pb-3">
                  <div>
                    <h3 className="font-semibold text-white">Application Components</h3>
                    <p className="mt-0.5 text-xs text-slate-400">
                      Toggle components to include or exclude from your cloud architecture:
                    </p>
                  </div>
                  <span className="text-xs text-slate-500">
                    {components.filter((c) => c.active).length} of {components.length} Active
                  </span>
                </div>

                <div className="mt-4 grid gap-2.5 sm:grid-cols-2">
                  {components.map((comp) => (
                    <div
                      key={comp.id}
                      onClick={() => toggleComponent(comp.id)}
                      className={`cursor-pointer rounded-xl border p-3 transition ${
                        comp.active
                          ? "border-white bg-zinc-950 text-white shadow-sm ring-1 ring-white/20"
                          : "border-zinc-800 bg-zinc-950/40 text-zinc-500 opacity-60"
                      }`}
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-xs font-bold">{comp.name}</span>
                        <span
                          className={`rounded px-1.5 py-0.5 text-[9px] font-bold uppercase ${
                            comp.status === "detected"
                              ? "border border-zinc-600 bg-zinc-800 text-white"
                              : comp.status === "inferred"
                              ? "border border-zinc-700 bg-zinc-900 text-zinc-300"
                              : "bg-zinc-800 text-zinc-400"
                          }`}
                        >
                          {comp.status}
                        </span>
                      </div>
                      <p className="mt-1 text-[11px] leading-4 text-zinc-400">
                        {comp.description}
                      </p>
                    </div>
                  ))}
                </div>
              </section>

              {/* Workload Sizing Assumptions */}
              <section className="rounded-2xl border border-zinc-800 bg-zinc-900/60 p-5 sm:p-6">
                <div className="flex items-center justify-between border-b border-zinc-800 pb-3">
                  <div className="flex items-center gap-2">
                    <Settings2 className="h-4 w-4 text-white" />
                    <h3 className="font-semibold text-white">Workload Parameters</h3>
                  </div>
                  <button
                    onClick={() => generateArchitecture(components)}
                    disabled={busy}
                    className="flex items-center gap-1.5 rounded-lg border border-zinc-700 bg-zinc-800 px-2.5 py-1 text-xs font-semibold text-white transition hover:bg-zinc-700"
                  >
                    <RefreshCw className={`h-3 w-3 ${busy ? "animate-spin" : ""}`} />
                    <span>Recalculate</span>
                  </button>
                </div>

                <div className="mt-4 grid gap-3 sm:grid-cols-2 text-xs">
                  <label className="block text-slate-400">
                    Monthly Traffic (Requests)
                    <input
                      type="number"
                      step="10000"
                      value={requests}
                      onChange={(e) => setRequests(e.target.value)}
                      className="mt-1 w-full rounded-lg border border-zinc-700 bg-zinc-950 px-3 py-2 text-white outline-none focus:border-white"
                    />
                  </label>
                  <label className="block text-zinc-400">
                    Backend vCPU Allocation
                    <input
                      type="number"
                      step="0.5"
                      min="0.25"
                      max="16"
                      value={vcpu}
                      onChange={(e) => setVcpu(e.target.value)}
                      className="mt-1 w-full rounded-lg border border-zinc-700 bg-zinc-950 px-3 py-2 text-white outline-none focus:border-white"
                    />
                  </label>
                  <label className="block text-zinc-400">
                    Backend Memory (GB RAM)
                    <input
                      type="number"
                      step="1"
                      min="0.5"
                      max="64"
                      value={memory}
                      onChange={(e) => setMemory(e.target.value)}
                      className="mt-1 w-full rounded-lg border border-zinc-700 bg-zinc-950 px-3 py-2 text-white outline-none focus:border-white"
                    />
                  </label>
                  <label className="block text-zinc-400">
                    Database Storage (GB)
                    <input
                      type="number"
                      step="5"
                      min="1"
                      value={dbStorage}
                      onChange={(e) => setDbStorage(e.target.value)}
                      className="mt-1 w-full rounded-lg border border-zinc-700 bg-zinc-950 px-3 py-2 text-white outline-none focus:border-white"
                    />
                  </label>
                  <label className="block text-zinc-400 sm:col-span-2">
                    Object File Storage (GB)
                    <input
                      type="number"
                      step="10"
                      min="0"
                      value={fileStorage}
                      onChange={(e) => setFileStorage(e.target.value)}
                      className="mt-1 w-full rounded-lg border border-zinc-700 bg-zinc-950 px-3 py-2 text-white outline-none focus:border-white"
                    />
                  </label>
                </div>
              </section>
            </div>

            {/* Architecture Mode Selector */}
            {result && currentArch && (
              <div className="space-y-6">
                <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-center">
                  <div className="flex flex-wrap gap-2">
                    {[
                      { key: "multi_cloud", label: "Multi-Cloud (Best-of-Breed)" },
                      { key: "single_cloud_aws", label: "Single-Cloud AWS" },
                      { key: "single_cloud_azure", label: "Single-Cloud Azure" },
                      { key: "single_cloud_gcp", label: "Single-Cloud GCP" },
                    ].map((tab) => (
                      <button
                        key={tab.key}
                        onClick={() => setActiveTab(tab.key as any)}
                        className={`rounded-xl px-4 py-2.5 text-xs font-semibold transition ${
                          activeTab === tab.key
                            ? "bg-white text-black font-semibold shadow-md"
                            : "border border-zinc-800 bg-zinc-900/60 text-zinc-400 hover:border-zinc-700 hover:text-white"
                        }`}
                      >
                        {tab.label}
                      </button>
                    ))}
                  </div>

                  {/* Export actions */}
                  <div className="flex shrink-0 items-center gap-2">
                    <button
                      onClick={() => exportReport("json")}
                      className="flex items-center gap-1.5 rounded-xl border border-slate-700 bg-slate-900/80 px-3 py-2 text-xs font-medium text-slate-300 transition hover:border-slate-600 hover:text-white"
                    >
                      <Download className="h-3.5 w-3.5" />
                      <span>Export JSON</span>
                    </button>
                    <button
                      onClick={() => exportReport("markdown")}
                      className="flex items-center gap-1.5 rounded-xl border border-slate-700 bg-slate-900/80 px-3 py-2 text-xs font-medium text-slate-300 transition hover:border-slate-600 hover:text-white"
                    >
                      <FileText className="h-3.5 w-3.5" />
                      <span>Export Markdown</span>
                    </button>
                  </div>
                </div>

                {/* Visual Architecture Diagram */}
                <ArchitectureDiagram
                  mapping={currentArch.mapping}
                  architectureTitle={currentArch.title}
                  totalCost={currentArch.total_monthly_cost}
                />

                {/* Granular Component Mapping Table */}
                <section className="rounded-2xl border border-slate-800 bg-slate-900/60 p-5 sm:p-6">
                  <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-800 pb-4">
                    <div>
                      <h3 className="font-semibold text-white">Component Service Recommendations</h3>
                      <p className="mt-0.5 text-xs text-slate-400">
                        Service selection, compatibility scoring, and cost breakdown for {currentArch.title}:
                      </p>
                    </div>
                    <div className="text-right">
                      <span className="text-xs text-zinc-500">Estimated Architecture Total:</span>
                      <p className="text-xl font-bold text-white tabular-nums">
                        ${currentArch.total_monthly_cost.toFixed(2)} / mo
                      </p>
                    </div>
                  </div>

                  <div className="mt-4 overflow-x-auto">
                    <table className="w-full min-w-[750px] text-left text-xs">
                      <thead className="border-b border-zinc-800 text-[11px] uppercase tracking-wider text-zinc-500">
                        <tr>
                          <th className="py-3 pr-4">Component</th>
                          <th className="pr-4">Recommended Service</th>
                          <th className="pr-4">Provider</th>
                          <th className="pr-4">Score</th>
                          <th className="pr-4">Estimated Spend</th>
                          <th className="pr-4">Complexity</th>
                          <th>Recommendation Rationale</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-zinc-800/60">
                        {currentArch.mapping.map((m: any) => (
                          <tr key={m.component_id} className="text-zinc-300">
                            <td className="py-3.5 pr-4 font-semibold text-white">
                              {m.component_name}
                              <span
                                className={`ml-2 rounded px-1.5 py-0.5 text-[9px] uppercase font-bold ${
                                  m.status === "detected"
                                    ? "border border-zinc-600 bg-zinc-800 text-white"
                                    : "border border-zinc-700 bg-zinc-900 text-zinc-300"
                                }`}
                              >
                                {m.status}
                              </span>
                            </td>
                            <td className="pr-4 font-bold text-white">
                              {m.selected_service.service_name}
                            </td>
                            <td className="pr-4 uppercase text-zinc-400 font-semibold">
                              {m.selected_service.provider}
                            </td>
                            <td className="pr-4">
                              <span className="rounded bg-zinc-800 px-2 py-0.5 font-bold text-white">
                                {m.selected_service.composite_score} / 100
                              </span>
                            </td>
                            <td className="pr-4 font-bold text-white tabular-nums">
                              ${m.selected_service.monthly_cost_estimate.toFixed(2)}/mo
                            </td>
                            <td className="pr-4 capitalize">
                              <span
                                className={
                                  m.selected_service.operational_complexity === "low"
                                    ? "text-white font-medium"
                                    : "text-zinc-300"
                                }
                              >
                                {m.selected_service.operational_complexity}
                              </span>
                            </td>
                            <td className="text-zinc-400 text-[11px] max-w-xs">{m.rationale}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </section>

                {/* Trade-Offs & Architectural Considerations */}
                <section className="rounded-2xl border border-zinc-800 bg-zinc-900/60 p-5 sm:p-6">
                  <h3 className="font-semibold text-white">Architectural Trade-Offs</h3>
                  <div className="mt-4 grid gap-4 sm:grid-cols-2">
                    <div className="rounded-xl border border-zinc-700 bg-zinc-900/60 p-4 text-xs">
                      <p className="font-bold text-white uppercase tracking-wider">
                        Advantages & Key Strengths
                      </p>
                      <ul className="mt-2 space-y-1.5 text-zinc-300">
                        {currentArch.trade_offs.pros.map((pro: string, i: number) => (
                          <li key={i} className="flex items-start gap-2">
                            <span className="text-zinc-400">✓</span>
                            <span>{pro}</span>
                          </li>
                        ))}
                      </ul>
                    </div>

                    <div className="rounded-xl border border-zinc-800 bg-zinc-900/60 p-4 text-xs">
                      <p className="font-bold text-zinc-300 uppercase tracking-wider">
                        Trade-Offs & Operational Overhead
                      </p>
                      <ul className="mt-2 space-y-1.5 text-zinc-300">
                        {currentArch.trade_offs.cons.map((con: string, i: number) => (
                          <li key={i} className="flex items-start gap-2">
                            <span className="text-zinc-400">!</span>
                            <span>{con}</span>
                          </li>
                        ))}
                      </ul>
                    </div>
                  </div>
                </section>
              </div>
            )}
          </div>
        )}
      </main>
    </div>
  );
}
