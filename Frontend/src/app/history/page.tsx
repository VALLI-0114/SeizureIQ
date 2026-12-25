"use client";

import React, { useState } from "react";
import { Download, History, Plus, Search } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { StatusBadge } from "@/components/StatusBadge";
import { useSeizureIQ } from "@/context/SeizureIQContext";
import type { SeizureEvent } from "@/types";

export default function SeizureHistoryPage() {
  const { seizureEvents, addSeizureEvent, user } = useSeizureIQ();
  const [search, setSearch] = useState("");
  const [severityFilter, setSeverityFilter] = useState<string>("All");
  const [showForm, setShowForm] = useState(false);

  const [date, setDate] = useState("2026-12-25");
  const [time, setTime] = useState("10:15 AM");
  const [durationSec, setDurationSec] = useState(45);
  const [severity, setSeverity] = useState<SeizureEvent["severity"]>("Moderate");
  const [type, setType] = useState<SeizureEvent["type"]>("Focal");
  const [triggers, setTriggers] = useState("Sleep deprivation");
  const [symptoms, setSymptoms] = useState("Brief visual aura");

  const filtered = seizureEvents.filter((ev) => {
    const matchesSearch =
      ev.type.toLowerCase().includes(search.toLowerCase()) ||
      ev.preIctalSymptoms.toLowerCase().includes(search.toLowerCase()) ||
      ev.triggers.join(" ").toLowerCase().includes(search.toLowerCase());
    const matchesSeverity =
      severityFilter === "All" || ev.severity === severityFilter;
    return matchesSearch && matchesSeverity;
  });

  const handleAdd = (e: React.FormEvent) => {
    e.preventDefault();
    addSeizureEvent({
      patientId: user?.id || "pat-001",
      patientName: user?.name || "Aarav Sharma",
      date,
      time,
      durationSec: Number(durationSec),
      severity,
      type,
      triggers: triggers
        .split(",")
        .map((t) => t.trim())
        .filter(Boolean),
      preIctalSymptoms: symptoms,
      verifiedByDoctor: false,
      locationLabel: "Self-reported",
    });
    setShowForm(false);
  };

  const exportCsv = () => {
    const headers = [
      "Date",
      "Time",
      "Type",
      "Duration(s)",
      "Severity",
      "Triggers",
      "Symptoms",
      "Verified",
    ];
    const rows = filtered.map((ev) => [
      ev.date,
      ev.time,
      ev.type,
      String(ev.durationSec),
      ev.severity,
      `"${ev.triggers.join("; ")}"`,
      `"${ev.preIctalSymptoms}"`,
      ev.verifiedByDoctor ? "Yes" : "No",
    ]);
    const csv = [headers.join(","), ...rows.map((r) => r.join(","))].join("\n");
    const blob = new Blob([csv], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "seizureiq_history.csv";
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold text-slate-900 flex items-center gap-2">
              <History className="w-6 h-6 text-brand-600" />
              Seizure History & Event Log
            </h1>
            <p className="text-sm text-slate-500">
              Track seizure episodes, triggers, pre-ictal symptoms, and doctor
              verification
            </p>
          </div>
          <div className="flex gap-2">
            <button
              onClick={exportCsv}
              className="inline-flex items-center gap-2 px-3.5 py-2 rounded-xl border border-slate-200 bg-white text-slate-700 text-sm font-medium hover:bg-slate-50"
            >
              <Download className="w-4 h-4" />
              Export CSV
            </button>
            <button
              onClick={() => setShowForm((v) => !v)}
              className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-brand-600 text-white text-sm font-medium hover:bg-brand-700"
            >
              <Plus className="w-4 h-4" />
              Log Seizure Event
            </button>
          </div>
        </div>

        {showForm && (
          <form
            onSubmit={handleAdd}
            className="card-surface p-5 grid sm:grid-cols-2 lg:grid-cols-3 gap-4"
          >
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">
                Date
              </label>
              <input
                type="date"
                value={date}
                onChange={(e) => setDate(e.target.value)}
                className="w-full px-3 py-2 rounded-xl border border-slate-200 text-sm"
                required
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">
                Time
              </label>
              <input
                type="text"
                value={time}
                onChange={(e) => setTime(e.target.value)}
                className="w-full px-3 py-2 rounded-xl border border-slate-200 text-sm"
                required
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">
                Duration (seconds)
              </label>
              <input
                type="number"
                min={1}
                value={durationSec}
                onChange={(e) => setDurationSec(Number(e.target.value))}
                className="w-full px-3 py-2 rounded-xl border border-slate-200 text-sm"
                required
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">
                Seizure Type
              </label>
              <select
                value={type}
                onChange={(e) => setType(e.target.value as SeizureEvent["type"])}
                className="w-full px-3 py-2 rounded-xl border border-slate-200 text-sm"
              >
                <option value="Focal">Focal</option>
                <option value="Generalized">Generalized</option>
                <option value="Absence">Absence</option>
                <option value="Unclassified">Unclassified</option>
              </select>
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">
                Severity
              </label>
              <select
                value={severity}
                onChange={(e) =>
                  setSeverity(e.target.value as SeizureEvent["severity"])
                }
                className="w-full px-3 py-2 rounded-xl border border-slate-200 text-sm"
              >
                <option value="Mild">Mild</option>
                <option value="Moderate">Moderate</option>
                <option value="Severe">Severe</option>
              </select>
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">
                Triggers (comma-separated)
              </label>
              <input
                type="text"
                value={triggers}
                onChange={(e) => setTriggers(e.target.value)}
                className="w-full px-3 py-2 rounded-xl border border-slate-200 text-sm"
              />
            </div>
            <div className="sm:col-span-2 lg:col-span-3">
              <label className="block text-xs font-semibold text-slate-700 mb-1">
                Pre-ictal Symptoms / Notes
              </label>
              <input
                type="text"
                value={symptoms}
                onChange={(e) => setSymptoms(e.target.value)}
                className="w-full px-3 py-2 rounded-xl border border-slate-200 text-sm"
              />
            </div>
            <div className="sm:col-span-2 lg:col-span-3 flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setShowForm(false)}
                className="px-4 py-2 rounded-xl border border-slate-200 text-sm font-medium text-slate-600"
              >
                Cancel
              </button>
              <button
                type="submit"
                className="px-4 py-2 rounded-xl bg-brand-600 text-white text-sm font-semibold"
              >
                Save Event
              </button>
            </div>
          </form>
        )}

        <div className="card-surface p-5 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="relative flex-1 min-w-[220px] max-w-sm">
              <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
              <input
                type="text"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Search symptoms, triggers, type..."
                className="w-full pl-9 pr-3 py-2 rounded-xl border border-slate-200 text-sm"
              />
            </div>
            <div className="flex gap-1.5">
              {["All", "Mild", "Moderate", "Severe"].map((sev) => (
                <button
                  key={sev}
                  onClick={() => setSeverityFilter(sev)}
                  className={`px-3 py-1.5 rounded-xl text-xs font-semibold transition ${
                    severityFilter === sev
                      ? "bg-brand-600 text-white"
                      : "bg-slate-100 text-slate-600 hover:bg-slate-200"
                  }`}
                >
                  {sev}
                </button>
              ))}
            </div>
          </div>

          <div className="space-y-3">
            {filtered.map((ev) => (
              <div
                key={ev.id}
                className="p-4 rounded-xl border border-slate-200/80 bg-slate-50/60 flex flex-wrap items-start justify-between gap-4"
              >
                <div className="space-y-1.5">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-semibold text-slate-900">
                      {ev.date} · {ev.time}
                    </span>
                    <StatusBadge
                      label={ev.severity}
                      variant={
                        ev.severity === "Severe"
                          ? "danger"
                          : ev.severity === "Moderate"
                          ? "warning"
                          : "info"
                      }
                    />
                    <StatusBadge label={ev.type} variant="neutral" />
                    <StatusBadge
                      label={
                        ev.verifiedByDoctor
                          ? "Doctor Verified"
                          : "Pending Review"
                      }
                      variant={ev.verifiedByDoctor ? "success" : "neutral"}
                    />
                  </div>
                  <p className="text-sm text-slate-700">
                    <strong>Symptoms:</strong> {ev.preIctalSymptoms}
                  </p>
                  <p className="text-xs text-slate-500">
                    <strong>Duration:</strong> {ev.durationSec}s ·{" "}
                    <strong>Triggers:</strong> {ev.triggers.join(", ") || "None"}{" "}
                    · <strong>Location:</strong> {ev.locationLabel || "—"}
                  </p>
                </div>
                {ev.aiConfidence && (
                  <div className="text-right">
                    <p className="text-[11px] uppercase text-slate-500">
                      AI Confidence
                    </p>
                    <p className="text-lg font-bold text-slate-900">
                      {(ev.aiConfidence * 100).toFixed(1)}%
                    </p>
                  </div>
                )}
              </div>
            ))}
          </div>
        </div>
      </div>
    </AppShell>
  );
}
