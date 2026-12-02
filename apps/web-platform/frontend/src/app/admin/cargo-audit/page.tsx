"use client";

import React, { useEffect, useState } from "react";
import { API_URL } from "@/components/api";
import {
  ShieldAlert,
  Compass,
  Camera,
  Leaf,
  RefreshCw,
  FileText,
  AlertCircle,
  CheckCircle2,
} from "lucide-react";

interface DefectItem {
  defect_type: string;
  severity: string;
  confidence: number;
  affected_area_cm2: number;
  description: string;
}

interface InspectionResult {
  inspection_id: string;
  tracking_number: string;
  pre_transit_integrity_score: number;
  post_transit_integrity_score: number;
  integrity_loss_percent: number;
  claim_recommended: boolean;
  estimated_damage_usd: number;
  defects_detected: DefectItem[];
  verification_hash: string;
}

interface RouteItem {
  plan_id: string;
  route_name: string;
  strategy: string;
  total_distance_km: number;
  total_duration_hours: number;
  estimated_fuel_liters: number;
  estimated_fuel_cost_usd: number;
  estimated_toll_cost_usd: number;
  co2_emissions_kg: number;
  risk_score: number;
}

export default function CargoAuditAdminPage() {
  const [activeTab, setActiveTab] = useState<"inspection" | "routes">("inspection");

  const [trackingId, setTrackingId] = useState("LGF-MM-2026-9921");
  const [declaredValue, setDeclaredValue] = useState(25000);
  const [tamperSeal, setTamperSeal] = useState(false);
  const [incidentNotes, setIncidentNotes] = useState(
    "Lateral surface dent and heavy forklift abrasion on lower tier pallet.",
  );
  const [inspectionResult, setInspectionResult] = useState<InspectionResult | null>(null);
  const [inspectLoading, setInspectLoading] = useState(false);
  const [inspectError, setInspectError] = useState<string | null>(null);

  const [origin, setOrigin] = useState("Yangon Port (MITT)");
  const [destination, setDestination] = useState("Mandalay Logistics Hub");
  const [vehicleType, setVehicleType] = useState("container_hauler");
  const [weatherAlert, setWeatherAlert] = useState(false);
  const [routes, setRoutes] = useState<RouteItem[]>([]);
  const [routesLoading, setRoutesLoading] = useState(false);
  const [routesError, setRoutesError] = useState<string | null>(null);
  const [dispatchedPlanId, setDispatchedPlanId] = useState<string | null>(null);

  const runInspection = async () => {
    setInspectLoading(true);
    setInspectError(null);
    try {
      const res = await fetch(`${API_URL}/api/cargo/damage-inspection`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          tracking_number: trackingId.trim() || "LGF-MM-2026-9921",
          cargo_type: "General Dry Container",
          declared_value_usd: Number(declaredValue) || 25000,
          tamper_seal_flag: tamperSeal,
          reported_incident_notes: incidentNotes,
        }),
      });
      if (!res.ok) throw new Error(`Inspection API returned HTTP ${res.status}`);
      setInspectionResult((await res.json()) as InspectionResult);
    } catch (err) {
      setInspectError(err instanceof Error ? err.message : "Failed to run cargo inspection.");
    } finally {
      setInspectLoading(false);
    }
  };

  const optimizeRoutes = async () => {
    setRoutesLoading(true);
    setRoutesError(null);
    setDispatchedPlanId(null);
    try {
      const res = await fetch(`${API_URL}/api/cargo/route-optimize`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          origin,
          destination,
          vehicle_type: vehicleType,
          prioritize: "FUEL_EFFICIENT",
          weather_alert: weatherAlert,
        }),
      });
      if (!res.ok) throw new Error(`Route optimizer API returned HTTP ${res.status}`);
      const data = await res.json();
      setRoutes(Array.isArray(data) ? (data as RouteItem[]) : []);
    } catch (err) {
      setRoutesError(err instanceof Error ? err.message : "Failed to optimize freight routes.");
    } finally {
      setRoutesLoading(false);
    }
  };

  useEffect(() => {
    void runInspection();
    void optimizeRoutes();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const handleExportClaimPack = () => {
    if (!inspectionResult) return;
    const blob = new Blob([JSON.stringify(inspectionResult, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `claim-pack-${inspectionResult.tracking_number}.json`;
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="space-y-6 text-slate-100 p-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-slate-800 pb-5">
        <div>
          <div className="flex items-center gap-2.5">
            <h1 className="text-xl font-bold tracking-tight text-white">Cargo Intelligence &amp; Fleet Routing</h1>
            <span className="text-[10px] font-semibold px-2.5 py-0.5 rounded-full bg-cyan-500/10 text-cyan-300 border border-cyan-500/30">
              Live Backend Audit &amp; Route Engine
            </span>
          </div>
          <p className="text-xs text-slate-400 mt-1">
            Transit damage comparison, cryptographic claim pack export, and multi-modal fuel route optimization.
          </p>
        </div>

        <div className="flex items-center gap-1.5 bg-slate-900 border border-slate-800 p-1 rounded-xl">
          <button
            type="button"
            onClick={() => setActiveTab("inspection")}
            className={`px-3 py-1.5 rounded-lg text-xs font-semibold flex items-center gap-1.5 transition-all ${
              activeTab === "inspection"
                ? "bg-cyan-600 text-white shadow-sm shadow-cyan-600/30"
                : "text-slate-400 hover:text-slate-200"
            }`}
          >
            <ShieldAlert className="w-3.5 h-3.5" />
            Damage Inspection
          </button>
          <button
            type="button"
            onClick={() => setActiveTab("routes")}
            className={`px-3 py-1.5 rounded-lg text-xs font-semibold flex items-center gap-1.5 transition-all ${
              activeTab === "routes"
                ? "bg-cyan-600 text-white shadow-sm shadow-cyan-600/30"
                : "text-slate-400 hover:text-slate-200"
            }`}
          >
            <Compass className="w-3.5 h-3.5" />
            Route &amp; Fuel Optimizer
          </button>
        </div>
      </div>

      {activeTab === "inspection" && (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
          <div className="lg:col-span-5 space-y-4 bg-[#0A0F1E] border border-slate-800 p-5 rounded-2xl shadow-sm">
            <h2 className="text-xs font-bold text-slate-400 uppercase tracking-wider flex items-center gap-2">
              <Camera className="w-4 h-4 text-cyan-400" />
              Inspection Input &amp; Tamper Detection
            </h2>

            <div className="space-y-3 text-xs">
              <div>
                <label className="block text-slate-400 mb-1">Tracking Number</label>
                <input
                  type="text"
                  value={trackingId}
                  onChange={(e) => setTrackingId(e.target.value)}
                  className="w-full bg-[#050812] border border-slate-800 rounded-xl px-3 py-2 text-slate-200 font-mono focus:outline-none focus:border-cyan-500"
                />
              </div>

              <div>
                <label className="block text-slate-400 mb-1">Declared Value (USD)</label>
                <input
                  type="number"
                  min={100}
                  value={declaredValue}
                  onChange={(e) => setDeclaredValue(Number(e.target.value))}
                  className="w-full bg-[#050812] border border-slate-800 rounded-xl px-3 py-2 text-slate-200 font-mono focus:outline-none focus:border-cyan-500"
                />
              </div>

              <div>
                <label className="block text-slate-400 mb-1">Incident Report / Surveyor Notes</label>
                <textarea
                  rows={3}
                  value={incidentNotes}
                  onChange={(e) => setIncidentNotes(e.target.value)}
                  className="w-full bg-[#050812] border border-slate-800 rounded-xl p-3 text-slate-200 focus:outline-none focus:border-cyan-500"
                />
              </div>

              <div className="flex items-center gap-2 pt-1">
                <input
                  type="checkbox"
                  id="sealTamper"
                  checked={tamperSeal}
                  onChange={(e) => setTamperSeal(e.target.checked)}
                  className="rounded border-slate-800 bg-[#050812] text-cyan-600 focus:ring-0"
                />
                <label htmlFor="sealTamper" className="text-slate-300 font-medium cursor-pointer">
                  Flag Security Bolt Seal Tampered
                </label>
              </div>

              <button
                type="button"
                onClick={() => void runInspection()}
                disabled={inspectLoading}
                className="w-full py-2.5 bg-cyan-600 hover:bg-cyan-500 text-white font-semibold rounded-xl flex items-center justify-center gap-2 transition-all shadow-md shadow-cyan-600/30 disabled:opacity-60"
              >
                <RefreshCw className={`w-4 h-4 ${inspectLoading ? "animate-spin" : ""}`} />
                <span>{inspectLoading ? "Auditing…" : "Run Cargo Damage Audit"}</span>
              </button>
            </div>
          </div>

          <div className="lg:col-span-7 space-y-4 bg-[#0A0F1E] border border-slate-800 p-5 rounded-2xl shadow-sm">
            {inspectError ? (
              <div className="p-4 rounded-xl border border-rose-500/30 bg-rose-500/10 text-xs text-rose-200 flex items-center gap-2">
                <AlertCircle className="w-4 h-4 shrink-0" />
                <span>{inspectError}</span>
              </div>
            ) : !inspectionResult ? (
              <div className="py-12 text-center text-xs text-slate-400">Running cargo audit…</div>
            ) : (
              <>
                <div className="flex items-center justify-between pb-3 border-b border-slate-800">
                  <div>
                    <h2 className="text-xs font-bold text-slate-400 uppercase tracking-wider">
                      Insurance Claim Audit Pack ({inspectionResult.inspection_id})
                    </h2>
                    <p className="text-[11px] font-mono text-slate-500 mt-0.5">
                      Hash: {inspectionResult.verification_hash}
                    </p>
                  </div>
                  <span
                    className={`px-2.5 py-0.5 rounded-full text-[10px] font-semibold ${
                      inspectionResult.claim_recommended
                        ? "bg-rose-500/10 text-rose-300 border border-rose-500/30"
                        : "bg-emerald-500/10 text-emerald-300 border border-emerald-500/30"
                    }`}
                  >
                    {inspectionResult.claim_recommended ? "Insurance Claim Recommended" : "Clean Bill of Health"}
                  </span>
                </div>

                <div className="grid grid-cols-3 gap-3 text-xs">
                  <div className="bg-[#050812] p-3 rounded-xl border border-slate-800">
                    <span className="text-[10px] text-slate-400 block mb-1">Post-Transit Score</span>
                    <span className="text-base font-bold text-cyan-300 font-mono">
                      {inspectionResult.post_transit_integrity_score}%
                    </span>
                  </div>
                  <div className="bg-[#050812] p-3 rounded-xl border border-slate-800">
                    <span className="text-[10px] text-slate-400 block mb-1">Integrity Loss</span>
                    <span className="text-base font-bold text-rose-400 font-mono">
                      -{inspectionResult.integrity_loss_percent}%
                    </span>
                  </div>
                  <div className="bg-[#050812] p-3 rounded-xl border border-slate-800">
                    <span className="text-[10px] text-slate-400 block mb-1">Est. Claim Damage</span>
                    <span className="text-base font-bold text-white font-mono">
                      ${inspectionResult.estimated_damage_usd.toLocaleString()}
                    </span>
                  </div>
                </div>

                <div className="space-y-2">
                  <span className="text-[11px] font-semibold text-slate-400 uppercase tracking-wider block">
                    Detected Defect Entities ({inspectionResult.defects_detected.length})
                  </span>
                  {inspectionResult.defects_detected.length === 0 ? (
                    <div className="p-3 bg-[#050812] border border-slate-800/80 rounded-xl text-xs text-emerald-300">
                      No structural defects flagged from surveyor input or seal status.
                    </div>
                  ) : (
                    <div className="space-y-2">
                      {inspectionResult.defects_detected.map((d, i) => (
                        <div
                          key={i}
                          className="p-3 bg-[#050812] border border-slate-800/80 rounded-xl flex items-start justify-between gap-3 text-xs"
                        >
                          <div>
                            <div className="flex items-center gap-2 mb-1">
                              <span className="font-semibold text-white">{d.defect_type}</span>
                              <span
                                className={`px-2 py-0.2 rounded text-[10px] font-mono font-semibold ${
                                  d.severity === "CRITICAL"
                                    ? "bg-rose-500/20 text-rose-300 border border-rose-500/30"
                                    : "bg-amber-500/20 text-amber-300 border border-amber-500/30"
                                }`}
                              >
                                {d.severity}
                              </span>
                            </div>
                            <p className="text-[11px] text-slate-400">{d.description}</p>
                          </div>
                          <span className="text-[11px] font-mono text-slate-500 whitespace-nowrap">
                            {d.affected_area_cm2} cm²
                          </span>
                        </div>
                      ))}
                    </div>
                  )}
                </div>

                <div className="pt-2 flex justify-end">
                  <button
                    type="button"
                    onClick={handleExportClaimPack}
                    className="px-3.5 py-1.5 bg-slate-800 hover:bg-slate-700 text-slate-200 rounded-xl text-xs font-semibold flex items-center gap-1.5 border border-slate-700 transition-all"
                  >
                    <FileText className="w-3.5 h-3.5 text-cyan-400" />
                    <span>Export Claim Pack JSON</span>
                  </button>
                </div>
              </>
            )}
          </div>
        </div>
      )}

      {activeTab === "routes" && (
        <div className="space-y-4">
          <div className="grid grid-cols-1 sm:grid-cols-4 gap-3 bg-[#0A0F1E] border border-slate-800 p-4 rounded-2xl text-xs">
            <input
              type="text"
              value={origin}
              onChange={(e) => setOrigin(e.target.value)}
              placeholder="Origin Terminal"
              className="bg-[#050812] border border-slate-800 rounded-xl px-3 py-2 text-slate-200"
            />
            <input
              type="text"
              value={destination}
              onChange={(e) => setDestination(e.target.value)}
              placeholder="Destination Hub"
              className="bg-[#050812] border border-slate-800 rounded-xl px-3 py-2 text-slate-200"
            />
            <select
              value={vehicleType}
              onChange={(e) => setVehicleType(e.target.value)}
              className="bg-[#050812] border border-slate-800 rounded-xl px-3 py-2 text-slate-200"
            >
              <option value="container_hauler">Container Hauler</option>
              <option value="semi_trailer">Semi Trailer</option>
              <option value="box_truck">Box Truck</option>
              <option value="van">Express Van</option>
            </select>
            <div className="flex items-center justify-between gap-2">
              <label className="flex items-center gap-1.5 text-slate-300 cursor-pointer">
                <input
                  type="checkbox"
                  checked={weatherAlert}
                  onChange={(e) => setWeatherAlert(e.target.checked)}
                />
                <span>Monsoon Alert</span>
              </label>
              <button
                type="button"
                onClick={() => void optimizeRoutes()}
                disabled={routesLoading}
                className="px-3.5 py-2 bg-cyan-600 hover:bg-cyan-500 text-white rounded-xl font-semibold"
              >
                {routesLoading ? "Computing…" : "Recalculate"}
              </button>
            </div>
          </div>

          {routesError && (
            <div className="p-4 rounded-xl border border-rose-500/30 bg-rose-500/10 text-xs text-rose-200">
              {routesError}
            </div>
          )}

          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            {routes.map((r) => {
              const selected = dispatchedPlanId === r.plan_id;
              return (
                <div
                  key={r.plan_id}
                  className={`p-5 rounded-2xl border transition-all ${
                    r.strategy === "FUEL_EFFICIENT"
                      ? "bg-[#0A0F1E] border-cyan-500/50 ring-1 ring-cyan-500/30"
                      : "bg-[#0A0F1E] border-slate-800 hover:border-slate-700"
                  }`}
                >
                  <div className="flex items-center justify-between mb-2">
                    <span className="text-[10px] font-mono font-semibold uppercase px-2 py-0.5 rounded bg-slate-800 text-slate-300">
                      {r.strategy}
                    </span>
                    {r.strategy === "FUEL_EFFICIENT" && (
                      <span className="text-[10px] font-semibold text-emerald-400 bg-emerald-500/10 px-2 py-0.5 rounded border border-emerald-500/20">
                        Recommended
                      </span>
                    )}
                  </div>
                  <h3 className="font-bold text-white text-sm mb-3">{r.route_name}</h3>

                  <div className="space-y-2 text-xs text-slate-400 mb-4">
                    <div className="flex justify-between">
                      <span>Total Distance:</span>
                      <strong className="text-slate-200 font-mono">{r.total_distance_km} km</strong>
                    </div>
                    <div className="flex justify-between">
                      <span>Duration:</span>
                      <strong className="text-slate-200 font-mono">{r.total_duration_hours} hrs</strong>
                    </div>
                    <div className="flex justify-between">
                      <span>Diesel Consumption:</span>
                      <strong className="text-cyan-300 font-mono">
                        {r.estimated_fuel_liters} L (${r.estimated_fuel_cost_usd})
                      </strong>
                    </div>
                    <div className="flex justify-between">
                      <span>Tollway Fees:</span>
                      <strong className="text-slate-200 font-mono">${r.estimated_toll_cost_usd}</strong>
                    </div>
                    <div className="flex justify-between pt-1 border-t border-slate-800">
                      <span className="flex items-center gap-1 text-emerald-400">
                        <Leaf className="w-3 h-3" />
                        CO₂ Footprint:
                      </span>
                      <strong className="text-emerald-300 font-mono">{r.co2_emissions_kg} kg</strong>
                    </div>
                  </div>

                  <button
                    type="button"
                    onClick={() => setDispatchedPlanId(r.plan_id)}
                    className={`w-full py-2 font-semibold rounded-xl text-xs transition-all flex items-center justify-center gap-1.5 ${
                      selected
                        ? "bg-emerald-600 text-white"
                        : "bg-slate-800 hover:bg-cyan-600 hover:text-white text-slate-300"
                    }`}
                  >
                    {selected && <CheckCircle2 className="w-3.5 h-3.5" />}
                    <span>{selected ? "Itinerary Selected" : "Select & Dispatch Itinerary"}</span>
                  </button>
                </div>
              );
            })}
          </div>
        </div>
      )}
    </div>
  );
}
