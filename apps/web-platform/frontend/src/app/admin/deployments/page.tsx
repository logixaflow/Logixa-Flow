"use client";

import { useCallback, useEffect, useState } from "react";
import { API_URL, SystemStatus, adminFetch } from "@/components/api";
import { getAdminSessionToken } from "@/lib/adminSession";
import { AlertCircle, RefreshCw } from "lucide-react";

export default function AdminDeploymentsPage() {
  const [backendHealth, setBackendHealth] = useState<"checking" | "healthy" | "degraded">("checking");
  const [system, setSystem] = useState<SystemStatus | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setError(null);
    setBackendHealth("checking");
    try {
      const h = await fetch(`${API_URL}/health`);
      setBackendHealth(h.ok ? "healthy" : "degraded");
      const token = await getAdminSessionToken();
      if (token) {
        const res = await adminFetch("/api/admin/system/status", token);
        setSystem((await res.json()) as SystemStatus);
      }
    } catch (err) {
      setBackendHealth("degraded");
      setError(err instanceof Error ? err.message : "Unable to check deployment status.");
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const readyProviders = system?.providers?.filter((p) => p.state === "ready").length ?? 0;

  return (
    <main className="page-shell">
      <section className="agent-header flex flex-wrap items-center justify-between gap-4">
        <div>
          <p className="eyebrow">Deployments</p>
          <h1>Deployment &amp; Runtime Health</h1>
          <p className="muted">Live service health, free-tier readiness, and scheduler status from the backend API.</p>
        </div>
        <button
          type="button"
          onClick={() => void load()}
          className="inline-flex items-center gap-2 rounded-xl border border-slate-700 bg-slate-900 px-3.5 py-2 text-xs font-semibold text-slate-200 hover:bg-slate-800"
        >
          <RefreshCw className="h-3.5 w-3.5" />
          Recheck Health
        </button>
      </section>

      {error && (
        <div className="mb-4 rounded-xl border border-rose-500/30 bg-rose-500/10 p-3 text-xs text-rose-200 flex items-center gap-2 max-w-4xl">
          <AlertCircle className="h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      <div className="admin-panel max-w-4xl space-y-4">
        <div className="grid gap-4 md:grid-cols-3">
          <div className="rounded-2xl border border-emerald-500/20 bg-slate-900 p-4">
            <p className="text-xs uppercase tracking-[0.2em] text-emerald-300">Frontend Host</p>
            <p className="mt-2 text-lg font-semibold text-white">Vercel Active</p>
            <p className="mt-1 text-xs text-slate-400">API target: {API_URL}</p>
          </div>
          <div className="rounded-2xl border border-cyan-500/20 bg-slate-900 p-4">
            <p className="text-xs uppercase tracking-[0.2em] text-cyan-300">Backend API (/health)</p>
            <p className="mt-2 text-lg font-semibold text-white">
              {backendHealth === "checking" ? "Checking…" : backendHealth === "healthy" ? "Healthy" : "Degraded"}
            </p>
            <p className="mt-1 text-xs text-slate-400">
              {system ? `${readyProviders} free provider(s) ready` : "Sign in for full telemetry"}
            </p>
          </div>
          <div className="rounded-2xl border border-violet-500/20 bg-slate-900 p-4">
            <p className="text-xs uppercase tracking-[0.2em] text-violet-300">Scheduler &amp; Cache</p>
            <p className="mt-2 text-lg font-semibold text-white">
              {system ? (system.scheduler_enabled ? "Enabled" : "Disabled") : "Unknown"}
            </p>
            <p className="mt-1 text-xs text-slate-400">
              {system ? `Cache: ${system.cache_backend} · Rate: ${system.rate_limit_backend}` : "Awaiting session"}
            </p>
          </div>
        </div>

        {system?.missing_env && system.missing_env.length > 0 && (
          <div className="rounded-xl border border-amber-500/30 bg-amber-500/10 p-4 text-xs text-amber-200">
            <strong>Environment warnings ({system.missing_env.length}):</strong>{" "}
            {system.missing_env.join(", ")}
          </div>
        )}
      </div>
    </main>
  );
}
