"use client";

import React, { useEffect, useState, useCallback } from "react";
import { API_URL, adminFetch } from "@/components/api";
import { getAdminSessionToken } from "@/lib/adminSession";
import {
  AlertCircle,
  CheckCircle2,
  FileText,
  Key,
  RefreshCw,
  ShieldCheck,
  Sparkles,
  TrendingUp,
  Zap,
} from "lucide-react";

interface BrainStatus {
  soul_file_entries: number;
  total_syntheses: number;
  latest_synthesis_period: string | null;
  latest_synthesis_at: string | null;
  latest_synthesis_snippet: string | null;
  approved_memories: number;
  synthesis_tokens_today: number;
  feed_last_pulled_at: string | null;
}

interface ProviderStat {
  configured: boolean;
  status: string;
  calls_today: number;
  total_calls: number;
  errors_today: number;
  last_used: string | null;
}

interface AiUsagePayload {
  project: string;
  timestamp: string;
  date: string;
  total_calls_today: number;
  active_chains?: {
    chat_priority?: string[];
    rag_priority?: string[];
  };
  providers: Record<string, ProviderStat>;
}

interface DailyPoint {
  date: string;
  tokens: number;
  cost: number;
  calls: number;
}

interface UsageByKey {
  provider: string;
  api_key_name: string;
  tokens: number;
  cost: number;
  calls: number;
}

function fmt(iso: string | null | undefined) {
  if (!iso) return "—";
  return new Date(iso).toLocaleString("en-US", {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

function BrainSection() {
  const [data, setData] = useState<{ project: string; brain: BrainStatus } | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [synthesizing, setSynthesizing] = useState(false);
  const [drafting, setDrafting] = useState(false);
  const [actionMsg, setActionMsg] = useState<string | null>(null);
  const [actionErr, setActionErr] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const token = await getAdminSessionToken();
      if (!token) {
        throw new Error("Sign in as admin to load live Logistics Memory Brain telemetry.");
      }
      const res = await adminFetch("/api/admin/usage/brain-dashboard", token);
      const json = await res.json();
      setData(json);
    } catch (err) {
      setData(null);
      setError(err instanceof Error ? err.message : "Brain dashboard unavailable.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  async function synthesizeNow() {
    setSynthesizing(true);
    setActionMsg(null);
    setActionErr(null);
    try {
      const token = await getAdminSessionToken();
      if (!token) throw new Error("Admin session required.");
      const res = await adminFetch("/api/admin/brain/synthesize?force=true", token, { method: "POST" });
      const payload = await res.json();
      setActionMsg(`Weekly synthesis generated (ID: ${payload.synthesis_id}, category: ${payload.category}).`);
      await load();
    } catch (err) {
      setActionErr(err instanceof Error ? err.message : "Could not run synthesis.");
    } finally {
      setSynthesizing(false);
    }
  }

  async function draftBlog() {
    setDrafting(true);
    setActionMsg(null);
    setActionErr(null);
    try {
      const token = await getAdminSessionToken();
      if (!token) throw new Error("Admin session required.");
      const res = await adminFetch("/api/admin/brain/draft-blog", token, { method: "POST" });
      const payload = await res.json();
      setActionMsg(`Private CMS draft created${payload.draft_id ? ` (#${payload.draft_id})` : ""}: ${payload.title}`);
      await load();
    } catch (err) {
      setActionErr(err instanceof Error ? err.message : "Could not generate intelligence draft.");
    } finally {
      setDrafting(false);
    }
  }

  const b = data?.brain;

  return (
    <section className="rounded-2xl border border-slate-800/80 bg-slate-900/60 p-5 sm:p-6 shadow-xl backdrop-blur-md">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between border-b border-slate-800/80 pb-5 mb-5">
        <div>
          <span className="rounded-full bg-violet-500/10 border border-violet-500/20 px-2.5 py-0.5 text-[11px] font-bold uppercase tracking-wider text-violet-400">
            Brain Soul Layer
          </span>
          <h2 className="mt-1 text-xl sm:text-2xl font-bold text-white">Logistics Memory Brain</h2>
          <p className="mt-0.5 text-xs sm:text-sm text-slate-400">
            Live context synthesis · Long-term soul memory · Multi-feed knowledge ingestion
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={() => void synthesizeNow()}
            disabled={synthesizing}
            className="inline-flex items-center gap-1.5 rounded-xl border border-emerald-500/30 bg-emerald-500/10 px-3.5 py-2 text-xs font-semibold text-emerald-300 hover:bg-emerald-500/20 active:scale-95 transition disabled:opacity-50"
          >
            <Sparkles className="h-3.5 w-3.5" />
            {synthesizing ? "Running…" : "Synthesize Now"}
          </button>
          <button
            type="button"
            onClick={() => void draftBlog()}
            disabled={drafting}
            className="inline-flex items-center gap-1.5 rounded-xl border border-orange-500/30 bg-orange-500/10 px-3.5 py-2 text-xs font-semibold text-orange-300 hover:bg-orange-500/20 active:scale-95 transition disabled:opacity-50"
          >
            <FileText className="h-3.5 w-3.5" />
            {drafting ? "Drafting…" : "Generate Intelligence Draft"}
          </button>
        </div>
      </div>

      {actionMsg && (
        <div className="mb-5 rounded-xl border border-emerald-500/30 bg-emerald-500/10 p-3 text-xs font-medium text-emerald-300">
          {actionMsg}
        </div>
      )}
      {actionErr && (
        <div className="mb-5 rounded-xl border border-rose-500/30 bg-rose-500/10 p-3 text-xs font-medium text-rose-300">
          {actionErr}
        </div>
      )}

      {loading ? (
        <div className="py-8 text-center text-xs sm:text-sm text-slate-400">Loading live brain status…</div>
      ) : error ? (
        <div className="rounded-xl border border-amber-500/30 bg-amber-500/10 p-4 text-xs text-amber-200 flex items-center gap-2">
          <AlertCircle className="h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      ) : b ? (
        <div className="space-y-5">
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-3 sm:gap-4">
            <div className="rounded-xl border border-slate-800 bg-slate-950/60 p-3.5 sm:p-4">
              <span className="text-[11px] font-bold uppercase tracking-wider text-slate-400">Soul Entries</span>
              <p className="mt-1 text-2xl font-extrabold text-orange-400">{b.soul_file_entries}</p>
              <p className="mt-0.5 text-[11px] text-slate-500">Core memory nodes</p>
            </div>
            <div className="rounded-xl border border-slate-800 bg-slate-950/60 p-3.5 sm:p-4">
              <span className="text-[11px] font-bold uppercase tracking-wider text-slate-400">Total Syntheses</span>
              <p className="mt-1 text-2xl font-extrabold text-emerald-400">{b.total_syntheses}</p>
              <p className="mt-0.5 text-[11px] text-slate-500">Knowledge cycles run</p>
            </div>
            <div className="rounded-xl border border-slate-800 bg-slate-950/60 p-3.5 sm:p-4">
              <span className="text-[11px] font-bold uppercase tracking-wider text-slate-400">Approved Memories</span>
              <p className="mt-1 text-2xl font-extrabold text-violet-400">{b.approved_memories}</p>
              <p className="mt-0.5 text-[11px] text-slate-500">Passed human review</p>
            </div>
            <div className="rounded-xl border border-slate-800 bg-slate-950/60 p-3.5 sm:p-4">
              <span className="text-[11px] font-bold uppercase tracking-wider text-slate-400">Tokens Today</span>
              <p className="mt-1 text-2xl font-extrabold text-amber-400">{b.synthesis_tokens_today.toLocaleString()}</p>
              <p className="mt-0.5 text-[11px] text-slate-500">AI tokens processed</p>
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 p-3.5 rounded-xl bg-slate-950/40 border border-slate-800/60 text-xs text-slate-300">
            <div>
              <span className="font-semibold text-orange-400 block mb-0.5">Latest Synthesis Period:</span>
              <span className="font-mono">{b.latest_synthesis_period ?? "—"}</span>
            </div>
            <div>
              <span className="font-semibold text-emerald-400 block mb-0.5">Synthesized At:</span>
              <span className="font-mono">{fmt(b.latest_synthesis_at)}</span>
            </div>
            <div>
              <span className="font-semibold text-amber-400 block mb-0.5">Feed Last Ingested:</span>
              <span className="font-mono">{fmt(b.feed_last_pulled_at)}</span>
            </div>
          </div>

          {b.latest_synthesis_snippet && (
            <div className="rounded-xl border border-slate-800/80 bg-slate-950/80 p-4 border-l-4 border-l-orange-500 text-xs sm:text-sm text-slate-300 leading-relaxed">
              <strong className="block text-orange-300 text-xs font-semibold uppercase tracking-wider mb-1">
                Latest Logistics Synthesis Insight:
              </strong>
              {b.latest_synthesis_snippet}
            </div>
          )}
        </div>
      ) : null}
    </section>
  );
}

export default function UsagePage() {
  const [aiUsage, setAiUsage] = useState<AiUsagePayload | null>(null);
  const [dailyTrend, setDailyTrend] = useState<DailyPoint[]>([]);
  const [usageByKey, setUsageByKey] = useState<UsageByKey[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [isSyncing, setIsSyncing] = useState(false);

  const loadTelemetry = useCallback(async () => {
    setError(null);
    try {
      const publicRes = await fetch(`${API_URL}/api/ai/usage`);
      if (publicRes.ok) {
        setAiUsage((await publicRes.json()) as AiUsagePayload);
      }

      const token = await getAdminSessionToken();
      if (token) {
        const [trendRes, byKeyRes] = await Promise.all([
          adminFetch("/api/admin/usage/trend", token).catch(() => null),
          adminFetch("/api/admin/usage", token).catch(() => null),
        ]);
        if (trendRes?.ok) {
          const tj = await trendRes.json();
          setDailyTrend(Array.isArray(tj.daily) ? tj.daily : []);
        }
        if (byKeyRes?.ok) {
          const bk = await byKeyRes.json();
          setUsageByKey(Array.isArray(bk.usage_by_key) ? bk.usage_by_key : []);
        }
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to fetch live AI usage telemetry.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadTelemetry();
  }, [loadTelemetry]);

  const handleSync = async () => {
    setIsSyncing(true);
    await loadTelemetry();
    setIsSyncing(false);
  };

  const providerEntries = Object.entries(aiUsage?.providers || {});
  const activeCount = providerEntries.filter(([, s]) => s.configured && s.status === "active").length;
  const totalConfigured = providerEntries.filter(([, s]) => s.configured).length;
  const chatChain = aiUsage?.active_chains?.chat_priority ?? ["gemini", "openrouter", "cloudflare", "groq", "cohere"];
  const totalErrorsToday = providerEntries.reduce((sum, [, s]) => sum + (s.errors_today || 0), 0);

  return (
    <div className="space-y-6 pb-12">
      <header className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between border-b border-slate-800/80 pb-5">
        <div>
          <div className="flex items-center gap-2">
            <span className="rounded-full bg-orange-500/10 border border-orange-500/20 px-2.5 py-0.5 text-[11px] font-bold uppercase tracking-wider text-orange-400">
              Operations &amp; Economics
            </span>
            <span className="rounded-full bg-emerald-500/10 border border-emerald-500/20 px-2.5 py-0.5 text-[11px] font-semibold text-emerald-300">
              100% Free-Tier Policy
            </span>
          </div>
          <h1 className="mt-1 text-2xl sm:text-3xl font-extrabold text-white tracking-tight">
            AI Quota &amp; Telemetry Intelligence
          </h1>
          <p className="mt-1 text-xs sm:text-sm text-slate-400">
            Live backend telemetry from /api/ai/usage · Failover chain: {chatChain.join(" → ")}
          </p>
        </div>

        <button
          type="button"
          onClick={() => void handleSync()}
          disabled={isSyncing}
          className="inline-flex items-center gap-2 rounded-xl border border-slate-700 bg-slate-900/80 px-4 py-2 text-xs font-semibold text-slate-200 hover:bg-slate-800 hover:text-white transition active:scale-95 disabled:opacity-50"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${isSyncing ? "animate-spin text-orange-400" : ""}`} />
          {isSyncing ? "Refreshing…" : "Refresh Live Telemetry"}
        </button>
      </header>

      {error && (
        <div className="rounded-xl border border-rose-500/30 bg-rose-500/10 p-4 text-xs text-rose-200 flex items-center gap-2">
          <AlertCircle className="h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <div className="rounded-2xl border border-slate-800/80 bg-slate-900/60 p-5 shadow-lg backdrop-blur-md">
          <div className="flex items-center justify-between">
            <span className="text-[11px] font-bold uppercase tracking-wider text-slate-400">
              Total Invocations Today
            </span>
            <span className="inline-flex items-center gap-1 rounded-full bg-emerald-500/10 border border-emerald-500/20 px-2 py-0.5 text-[11px] font-semibold text-emerald-400">
              <TrendingUp className="h-3 w-3" />
              {aiUsage?.date || "UTC Today"}
            </span>
          </div>
          <p className="mt-2 text-3xl font-extrabold text-white">
            {loading ? "…" : (aiUsage?.total_calls_today ?? 0).toLocaleString()}
          </p>
          <p className="mt-1 text-xs text-slate-500">Live runtime calls recorded across free-tier providers</p>
        </div>

        <div className="rounded-2xl border border-slate-800/80 bg-slate-900/60 p-5 shadow-lg backdrop-blur-md">
          <div className="flex items-center justify-between">
            <span className="text-[11px] font-bold uppercase tracking-wider text-slate-400">
              Active Free Providers
            </span>
            <span className="inline-flex items-center gap-1 rounded-full bg-orange-500/10 border border-orange-500/20 px-2 py-0.5 text-[11px] font-semibold text-orange-400">
              <Zap className="h-3 w-3" />
              Zero Cost
            </span>
          </div>
          <p className="mt-2 text-3xl font-extrabold text-white">
            {loading ? "…" : `${activeCount} / ${totalConfigured || providerEntries.length}`}
          </p>
          <p className="mt-1 text-xs text-slate-500">Gemini, OpenRouter (:free), Cloudflare AI, Groq, Cohere</p>
        </div>

        <div className="rounded-2xl border border-slate-800/80 bg-slate-900/60 p-5 shadow-lg backdrop-blur-md">
          <div className="flex items-center justify-between">
            <span className="text-[11px] font-bold uppercase tracking-wider text-slate-400">
              Errors Recorded Today
            </span>
            <span className="inline-flex items-center gap-1 rounded-full bg-emerald-500/10 border border-emerald-500/20 px-2 py-0.5 text-[11px] font-semibold text-emerald-400">
              <ShieldCheck className="h-3 w-3" />
              Auto-Failover
            </span>
          </div>
          <p className="mt-2 text-3xl font-extrabold text-white">{loading ? "…" : totalErrorsToday}</p>
          <p className="mt-1 text-xs text-slate-500">429/timeout events trigger automatic free-tier fallback</p>
        </div>
      </div>

      {/* Live Provider Statuses (redacted — never renders key material client-side) */}
      <div className="rounded-2xl border border-slate-800/80 bg-slate-900/60 p-5 sm:p-6 shadow-xl backdrop-blur-md">
        <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between pb-4 border-b border-slate-800/80 mb-4">
          <div>
            <span className="text-[11px] font-bold uppercase tracking-wider text-orange-400">
              Live Provider Status
            </span>
            <h3 className="text-base font-bold text-white mt-1">Configured Free-Stack Runtime Telemetry</h3>
          </div>
          <span className="text-xs text-slate-500 font-mono">Keys remain strictly server-side</span>
        </div>

        {providerEntries.length === 0 ? (
          <p className="text-xs text-slate-400 py-4">
            {loading ? "Loading provider telemetry…" : "No provider telemetry returned from backend."}
          </p>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            {providerEntries.map(([name, stat]) => (
              <div
                key={name}
                className="flex items-center justify-between gap-3 rounded-xl border border-slate-800 bg-slate-950/60 p-3.5"
              >
                <div className="min-w-0">
                  <div className="flex items-center gap-2">
                    <Key className="h-3.5 w-3.5 text-orange-400 shrink-0" />
                    <span className="font-bold text-sm text-white uppercase">{name}</span>
                    <span
                      className={`rounded-full px-2 py-0.5 text-[10px] font-semibold ${
                        stat.status === "active"
                          ? "bg-emerald-500/15 text-emerald-300"
                          : stat.configured
                            ? "bg-amber-500/15 text-amber-300"
                            : "bg-slate-800 text-slate-400"
                      }`}
                    >
                      {stat.status}
                    </span>
                  </div>
                  <p className="mt-1 text-[11px] text-slate-500 font-mono">
                    Last used: {fmt(stat.last_used)}
                  </p>
                </div>
                <div className="text-right font-mono text-xs">
                  <div className="text-slate-200">{stat.calls_today} calls today</div>
                  <div className="text-[11px] text-slate-500">{stat.errors_today} errors</div>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Persisted Usage Trend & By-Key Log */}
      <div className="rounded-2xl border border-slate-800/80 bg-slate-900/60 p-5 sm:p-6 shadow-xl backdrop-blur-md">
        <h3 className="text-base font-bold text-white mb-4">Database Logged Usage Trend &amp; Key Breakdown</h3>
        {dailyTrend.length === 0 && usageByKey.length === 0 ? (
          <p className="text-xs text-slate-400">
            No persisted token rows found yet (calls made in the current worker uptime appear above).
          </p>
        ) : (
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4 text-xs">
            <div className="overflow-x-auto rounded-xl border border-slate-800 bg-slate-950/60 p-3">
              <p className="text-[11px] font-bold uppercase tracking-wider text-slate-400 mb-2">Daily Trend</p>
              <table className="w-full text-left">
                <thead>
                  <tr className="border-b border-slate-800 text-slate-400">
                    <th className="py-1.5 px-2">Date</th>
                    <th className="py-1.5 px-2">Calls</th>
                    <th className="py-1.5 px-2">Tokens</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/60">
                  {dailyTrend.slice(-7).map((d) => (
                    <tr key={d.date}>
                      <td className="py-1.5 px-2 font-mono text-slate-300">{d.date}</td>
                      <td className="py-1.5 px-2 font-mono text-emerald-300">{d.calls}</td>
                      <td className="py-1.5 px-2 font-mono text-slate-200">{d.tokens.toLocaleString()}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <div className="overflow-x-auto rounded-xl border border-slate-800 bg-slate-950/60 p-3">
              <p className="text-[11px] font-bold uppercase tracking-wider text-slate-400 mb-2">By Provider Key</p>
              <table className="w-full text-left">
                <thead>
                  <tr className="border-b border-slate-800 text-slate-400">
                    <th className="py-1.5 px-2">Key Route</th>
                    <th className="py-1.5 px-2">Calls</th>
                    <th className="py-1.5 px-2">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/60">
                  {usageByKey.map((u, idx) => (
                    <tr key={`${u.provider}-${idx}`}>
                      <td className="py-1.5 px-2 font-semibold text-white">{u.api_key_name}</td>
                      <td className="py-1.5 px-2 font-mono text-slate-200">{u.calls}</td>
                      <td className="py-1.5 px-2 text-emerald-400 inline-flex items-center gap-1">
                        <CheckCircle2 className="h-3 w-3" /> Free
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </div>

      <BrainSection />
    </div>
  );
}
