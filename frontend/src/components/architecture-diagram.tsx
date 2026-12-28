"use client";

import React from "react";
import {
  ArrowDown,
  ArrowRight,
  Boxes,
  Cpu,
  Database,
  Globe,
  HardDrive,
  Key,
  Layers,
  MessageSquare,
  Server,
  Zap,
} from "lucide-react";

type ServiceMapping = {
  component_id: string;
  component_name: string;
  category: string;
  status: string;
  selected_service: {
    service_id: string;
    service_name: string;
    provider: string;
    monthly_cost_estimate: number;
    composite_score: number;
    operational_complexity: string;
    scalability: string;
    key_tradeoff: string;
  };
  alternatives: any[];
  rationale: string;
};

type ArchitectureDiagramProps = {
  mapping: ServiceMapping[];
  architectureTitle: string;
  totalCost: number;
};

const PROVIDER_COLORS: Record<string, { bg: string; text: string; border: string }> = {
  aws: { bg: "bg-zinc-800", text: "text-zinc-200", border: "border-zinc-700" },
  gcp: { bg: "bg-zinc-900", text: "text-white", border: "border-zinc-600" },
  azure: { bg: "bg-zinc-800", text: "text-zinc-100", border: "border-zinc-500" },
  managed: { bg: "bg-white/10", text: "text-white", border: "border-white/20" },
};

function getCategoryIcon(cat: string) {
  switch (cat) {
    case "frontend":
      return Globe;
    case "backend":
      return Server;
    case "database_sql":
    case "database_nosql":
      return Database;
    case "storage":
      return HardDrive;
    case "cache":
      return Zap;
    case "queue":
      return MessageSquare;
    case "auth":
      return Key;
    default:
      return Boxes;
  }
}

export default function ArchitectureDiagram({
  mapping,
  architectureTitle,
  totalCost,
}: ArchitectureDiagramProps) {
  const frontend = mapping.find((m) => m.category === "frontend");
  const backend = mapping.find((m) => m.category === "backend");
  const dataServices = mapping.filter(
    (m) => m.category !== "frontend" && m.category !== "backend"
  );

  return (
    <div className="relative overflow-hidden rounded-2xl border border-zinc-800 bg-black p-6">
      {/* Topology Header */}
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-zinc-800 pb-4">
        <div>
          <span className="text-[10px] font-semibold tracking-widest text-zinc-400 uppercase">
            Topological Architecture Blueprint
          </span>
          <h4 className="mt-0.5 text-base font-bold text-white">{architectureTitle}</h4>
        </div>
        <div className="flex items-center gap-2 rounded-xl border border-zinc-800 bg-zinc-900 px-3.5 py-1.5 text-xs">
          <span className="text-zinc-400">Total Blueprint Cost:</span>
          <span className="font-bold text-white tabular-nums">
            ${totalCost.toFixed(2)} / month
          </span>
        </div>
      </div>

      {/* Visual Diagram Layout */}
      <div className="mt-6 flex flex-col items-center space-y-6">
        {/* Tier 1: Client Ingress */}
        <div className="flex flex-col items-center">
          <div className="flex items-center gap-2 rounded-xl border border-zinc-700 bg-zinc-900 px-4 py-2 text-xs font-semibold text-zinc-200 shadow-lg">
            <Globe className="h-4 w-4 text-white" />
            <span>End Users / Global Client Traffic</span>
          </div>
          <ArrowDown className="my-1.5 h-4 w-4 text-zinc-600" />
        </div>

        {/* Tier 2: Frontend / Edge CDN (if present) */}
        {frontend && (
          <div className="flex w-full max-w-md flex-col items-center">
            <div className="w-full rounded-2xl border border-zinc-700 bg-zinc-900/90 p-4 shadow-xl">
              <div className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <div className="rounded-lg bg-white/10 p-1.5 text-white">
                    <Globe className="h-4 w-4" />
                  </div>
                  <div>
                    <p className="text-[11px] font-semibold text-zinc-400 uppercase">
                      {frontend.component_name}
                    </p>
                    <p className="text-sm font-bold text-white">
                      {frontend.selected_service.service_name}
                    </p>
                  </div>
                </div>
                <div className="text-right">
                  <span
                    className={`rounded-full px-2 py-0.5 text-[10px] font-bold uppercase ${
                      PROVIDER_COLORS[frontend.selected_service.provider]?.bg || "bg-zinc-800"
                    } ${
                      PROVIDER_COLORS[frontend.selected_service.provider]?.text || "text-zinc-300"
                    }`}
                  >
                    {frontend.selected_service.provider}
                  </span>
                  <p className="mt-1 text-xs font-semibold text-white">
                    ${frontend.selected_service.monthly_cost_estimate.toFixed(2)}/mo
                  </p>
                </div>
              </div>
            </div>
            {backend && <ArrowDown className="my-1.5 h-4 w-4 text-zinc-600" />}
          </div>
        )}

        {/* Tier 3: Backend Compute (if present) */}
        {backend && (
          <div className="flex w-full max-w-md flex-col items-center">
            <div className="w-full rounded-2xl border border-zinc-700 bg-zinc-900/90 p-4 shadow-xl">
              <div className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <div className="rounded-lg bg-zinc-800 p-1.5 text-zinc-200">
                    <Server className="h-4 w-4" />
                  </div>
                  <div>
                    <p className="text-[11px] font-semibold text-slate-400 uppercase">
                      {backend.component_name}
                    </p>
                    <p className="text-sm font-bold text-white">
                      {backend.selected_service.service_name}
                    </p>
                  </div>
                </div>
                <div className="text-right">
                  <span
                    className={`rounded-full px-2 py-0.5 text-[10px] font-bold uppercase ${
                      PROVIDER_COLORS[backend.selected_service.provider]?.bg || "bg-slate-800"
                    } ${
                      PROVIDER_COLORS[backend.selected_service.provider]?.text || "text-slate-300"
                    }`}
                  >
                    {backend.selected_service.provider}
                  </span>
                  <p className="mt-1 text-xs font-semibold text-white">
                    ${backend.selected_service.monthly_cost_estimate.toFixed(2)}/mo
                  </p>
                </div>
              </div>
            </div>
            {dataServices.length > 0 && <ArrowDown className="my-1.5 h-4 w-4 text-slate-600" />}
          </div>
        )}

        {/* Tier 4: Downstream Data, Storage, Auth & Queues Grid */}
        {dataServices.length > 0 && (
          <div className="w-full pt-1">
            <div className="mb-3 text-center">
              <span className="text-[10px] font-semibold tracking-wider text-slate-500 uppercase">
                Integrated Data, Storage & Platform Services
              </span>
            </div>
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
              {dataServices.map((item) => {
                const Icon = getCategoryIcon(item.category);
                const srv = item.selected_service;
                const colors = PROVIDER_COLORS[srv.provider] || {
                  bg: "bg-slate-800",
                  text: "text-slate-300",
                  border: "border-slate-700",
                };

                return (
                  <div
                    key={item.component_id}
                    className="flex flex-col justify-between rounded-xl border border-slate-800 bg-slate-950 p-3.5 transition hover:border-slate-700"
                  >
                    <div>
                      <div className="flex items-center justify-between gap-1">
                        <span className="text-[10px] font-medium text-slate-500 uppercase tracking-wider">
                          {item.component_name}
                        </span>
                        <span
                          className={`rounded px-1.5 py-0.5 text-[9px] font-bold uppercase ${colors.bg} ${colors.text}`}
                        >
                          {srv.provider}
                        </span>
                      </div>
                      <div className="mt-2 flex items-center gap-2">
                        <Icon className="h-4 w-4 shrink-0 text-white" />
                        <p className="truncate text-xs font-bold text-zinc-200">
                          {srv.service_name}
                        </p>
                      </div>
                    </div>

                    <div className="mt-3 flex items-center justify-between border-t border-zinc-800 pt-2 text-[11px]">
                      <span className="text-zinc-500 capitalize">
                        {srv.operational_complexity} complexity
                      </span>
                      <span className="font-semibold text-white tabular-nums">
                        ${srv.monthly_cost_estimate.toFixed(2)}/mo
                      </span>
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
        )}
      </div>

      {/* Diagram Footer */}
      <div className="mt-6 flex flex-wrap items-center justify-between gap-2 border-t border-zinc-800 pt-3 text-[11px] text-zinc-500">
        <div className="flex items-center gap-4">
          <span className="flex items-center gap-1.5">
            <span className="h-2 w-2 rounded-full bg-zinc-400" /> AWS
          </span>
          <span className="flex items-center gap-1.5">
            <span className="h-2 w-2 rounded-full bg-zinc-200" /> GCP
          </span>
          <span className="flex items-center gap-1.5">
            <span className="h-2 w-2 rounded-full bg-white" /> Azure
          </span>
          <span className="flex items-center gap-1.5">
            <span className="h-2 w-2 rounded-full bg-zinc-600" /> Managed Platform
          </span>
        </div>
        <span>Logical topology generated from analyzed repo components</span>
      </div>
    </div>
  );
}
