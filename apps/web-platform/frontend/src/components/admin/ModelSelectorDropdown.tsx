"use client";

import React, { useEffect, useState } from "react";
import { ChevronDown, Check } from "lucide-react";
import { toast } from "sonner";
import { API_URL, adminFetch } from "@/components/api";
import { getAdminSessionToken } from "@/lib/adminSession";

export type AIModelOption = {
  id: string;
  name: string;
  provider: string;
  tier: string;
  description: string;
};

export const AI_MODELS: AIModelOption[] = [
  {
    id: "free-auto",
    name: "Free-Tier Auto Chain",
    provider: "Gemini → OpenRouter → CF → Groq → Cohere",
    tier: "FREE",
    description: "Automatic zero-cost multi-provider failover across all active free keys",
  },
  {
    id: "gemini-free",
    name: "Gemini 2.5 Flash (Free)",
    provider: "Google AI Studio",
    tier: "FREE",
    description: "Primary multimodal & Burmese reasoning on Gemini free tier",
  },
  {
    id: "openrouter-free",
    name: "OpenRouter (:free Router)",
    provider: "Nemotron / Gemma / Free",
    tier: "FREE",
    description: "Zero-priced :free models via OpenRouter auto-fallback",
  },
  {
    id: "cloudflare-free",
    name: "Cloudflare Workers AI",
    provider: "@cf/meta/llama-3.1-8b-instruct",
    tier: "FREE",
    description: "Edge serverless inference on Cloudflare free tier",
  },
  {
    id: "groq-free",
    name: "Groq LPU (Qwen / OSS)",
    provider: "qwen/qwen3.8-27b",
    tier: "FREE",
    description: "Fast LPU free-tier chat & structured planning",
  },
  {
    id: "cohere-free",
    name: "Cohere Command-A",
    provider: "command-a-03-2025",
    tier: "FREE",
    description: "Free trial multilingual & RAG-grounded synthesis",
  },
];

export function ModelSelectorDropdown() {
  const [selectedId, setSelectedId] = useState("free-auto");
  const [isOpen, setIsOpen] = useState(false);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    let cancelled = false;
    fetch(`${API_URL}/api/settings/ai`)
      .then((r) => (r.ok ? r.json() : null))
      .then((data) => {
        if (!cancelled && data?.selected_model && AI_MODELS.some((m) => m.id === data.selected_model)) {
          setSelectedId(data.selected_model);
        }
      })
      .catch(() => {
        /* keep default free-auto if backend is waking */
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const handleSelect = async (modelId: string) => {
    setIsOpen(false);
    const previous = selectedId;
    setSelectedId(modelId);
    setSaving(true);
    try {
      const token = await getAdminSessionToken();
      if (!token) {
        toast.info("Sign in as admin to persist AI route changes.");
        return;
      }
      await adminFetch("/api/settings/ai", token, {
        method: "PATCH",
        body: JSON.stringify({ selected_model: modelId }),
      });
      const label = AI_MODELS.find((m) => m.id === modelId)?.name || modelId;
      toast.success(`Active free route set to ${label}`);
    } catch {
      setSelectedId(previous);
      toast.error("Could not update backend AI route setting.");
    } finally {
      setSaving(false);
    }
  };

  const activeModel = AI_MODELS.find((m) => m.id === selectedId) || AI_MODELS[0];

  return (
    <div className="relative select-none">
      <button
        type="button"
        onClick={() => setIsOpen(!isOpen)}
        disabled={saving}
        className="flex items-center gap-2 rounded-xl border border-cyan-500/30 bg-slate-900/90 px-3 py-1.5 text-xs font-semibold text-slate-200 shadow-lg shadow-cyan-950/20 hover:border-cyan-400 hover:bg-slate-800/80 transition-all disabled:opacity-60"
      >
        <span className="flex h-2 w-2 rounded-full bg-emerald-400 animate-pulse" />
        <span className="hidden text-white sm:inline">{activeModel.name}</span>
        <span className="rounded bg-emerald-500/15 px-1.5 py-0.5 text-[10px] font-mono text-emerald-300">
          {activeModel.tier}
        </span>
        <ChevronDown className="h-3.5 w-3.5 text-slate-400" />
      </button>

      {isOpen && (
        <>
          <div className="fixed inset-0 z-40" onClick={() => setIsOpen(false)} />
          <div className="absolute right-0 top-full mt-2 w-80 rounded-2xl border border-white/10 bg-[#0d1527] p-2 shadow-2xl backdrop-blur-2xl z-50">
            <div className="px-3 py-2 border-b border-white/[0.08] mb-1">
              <span className="text-[10px] font-mono uppercase tracking-widest text-slate-400">
                100% FREE-TIER AI ROUTE POLICY
              </span>
            </div>

            <div className="space-y-1">
              {AI_MODELS.map((model) => {
                const isCurrent = model.id === selectedId;
                return (
                  <button
                    key={model.id}
                    type="button"
                    onClick={() => void handleSelect(model.id)}
                    className={`flex w-full items-start justify-between rounded-xl p-2.5 text-left transition-all ${
                      isCurrent
                        ? "bg-cyan-500/10 border border-cyan-500/30 text-white"
                        : "hover:bg-white/[0.05] border border-transparent text-slate-300"
                    }`}
                  >
                    <div>
                      <div className="flex items-center gap-1.5">
                        <span className="text-xs font-bold text-white">{model.name}</span>
                        <span className="text-[9px] font-mono text-emerald-400">({model.tier})</span>
                      </div>
                      <p className="mt-0.5 text-[10px] text-slate-400 line-clamp-1">{model.description}</p>
                    </div>

                    {isCurrent && <Check className="h-4 w-4 text-cyan-400 shrink-0 mt-0.5" />}
                  </button>
                );
              })}
            </div>
          </div>
        </>
      )}
    </div>
  );
}
