"use client";

import React from "react";
import Link from "next/link";
import {
  CheckCircle2,
  ClipboardList,
  FileSearch,
  Stethoscope,
  Users,
} from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { StatCard } from "@/components/StatCard";
import { StatusBadge } from "@/components/StatusBadge";
import { DOCTOR_PATIENT_ROSTER } from "@/lib/mockData";
import { useSeizureIQ } from "@/context/SeizureIQContext";

export default function DoctorDashboardPage() {
  const { user, seizureEvents, eegResults, toggleVerifySeizure } = useSeizureIQ();

  const pendingReviews = seizureEvents.filter((e) => !e.verifiedByDoctor).length;
  const highRiskCount = DOCTOR_PATIENT_ROSTER.filter(
    (p) => p.riskLevel === "High"
  ).length;

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold text-slate-900">
              Doctor Clinical Dashboard
            </h1>
            <p className="text-sm text-slate-500">
              {user?.name || "Dr. Kavya Nair"} ·{" "}
              {user?.specialization || "Clinical Neurophysiology & Epilepsy"}
            </p>
          </div>
          <Link
            href="/eeg/upload"
            className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-brand-600 text-white text-sm font-medium hover:bg-brand-700 transition"
          >
            <FileSearch className="w-4 h-4" />
            Run EEG Inference
          </Link>
        </div>

        <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-4">
          <StatCard
            title="Active Patients"
            value={DOCTOR_PATIENT_ROSTER.length}
            subtitle="Monitored epilepsy cohort"
            icon={<Users className="w-5 h-5" />}
            accent="blue"
          />
          <StatCard
            title="High-Risk Patients"
            value={highRiskCount}
            subtitle="Flagged by recent EEG / events"
            icon={<Stethoscope className="w-5 h-5" />}
            accent="rose"
          />
          <StatCard
            title="Pending Event Reviews"
            value={pendingReviews}
            subtitle="Awaiting clinician verification"
            icon={<ClipboardList className="w-5 h-5" />}
            accent="amber"
          />
          <StatCard
            title="Analyzed EEG Windows"
            value={eegResults.length}
            subtitle="CNNLSTM inference logs"
            icon={<CheckCircle2 className="w-5 h-5" />}
            accent="emerald"
          />
        </div>

        <div className="card-surface p-5 space-y-4">
          <h2 className="font-semibold text-slate-900">
            Patient Monitoring Roster
          </h2>
          <div className="overflow-x-auto">
            <table className="w-full text-sm text-left">
              <thead className="text-xs uppercase text-slate-500 border-b border-slate-200">
                <tr>
                  <th className="py-2.5 pr-4">Patient</th>
                  <th className="py-2.5 pr-4">Diagnosis</th>
                  <th className="py-2.5 pr-4">Risk Level</th>
                  <th className="py-2.5 pr-4">Last EEG Prob</th>
                  <th className="py-2.5 pr-4">Med Adherence</th>
                  <th className="py-2.5 pr-4">Last Seizure</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {DOCTOR_PATIENT_ROSTER.map((p) => (
                  <tr key={p.id}>
                    <td className="py-3 pr-4 font-semibold text-slate-900">
                      {p.name}{" "}
                      <span className="text-xs font-normal text-slate-500">
                        ({p.age}y)
                      </span>
                    </td>
                    <td className="py-3 pr-4 text-slate-600">
                      {p.epilepsyType}
                    </td>
                    <td className="py-3 pr-4">
                      <StatusBadge
                        label={p.riskLevel}
                        variant={
                          p.riskLevel === "High"
                            ? "danger"
                            : p.riskLevel === "Moderate"
                            ? "warning"
                            : "success"
                        }
                      />
                    </td>
                    <td className="py-3 pr-4 font-mono text-slate-800">
                      {(p.lastEegProbability * 100).toFixed(1)}%
                    </td>
                    <td className="py-3 pr-4 text-slate-700">
                      {p.medicationAdherence}%
                    </td>
                    <td className="py-3 pr-4 text-slate-600">
                      {p.lastSeizureDate}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        <div className="card-surface p-5 space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="font-semibold text-slate-900">
              Seizure Event Verification Queue
            </h2>
            <Link
              href="/health-records"
              className="text-xs font-medium text-brand-600 hover:underline"
            >
              Open Health Records
            </Link>
          </div>
          <div className="space-y-3">
            {seizureEvents.map((ev) => (
              <div
                key={ev.id}
                className="flex flex-wrap items-center justify-between gap-4 p-4 rounded-xl bg-slate-50 border border-slate-200/80"
              >
                <div className="space-y-1">
                  <div className="flex items-center gap-2">
                    <span className="font-semibold text-slate-900 text-sm">
                      {ev.patientName} — {ev.type} Seizure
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
                  </div>
                  <p className="text-xs text-slate-600">
                    {ev.date} at {ev.time} · Duration: {ev.durationSec}s · AI
                    Confidence:{" "}
                    {ev.aiConfidence
                      ? `${(ev.aiConfidence * 100).toFixed(1)}%`
                      : "Manual log"}
                  </p>
                  <p className="text-xs text-slate-500">
                    Symptoms: {ev.preIctalSymptoms}
                  </p>
                </div>
                <button
                  onClick={() => toggleVerifySeizure(ev.id)}
                  className={`px-3.5 py-2 rounded-xl text-xs font-semibold transition ${
                    ev.verifiedByDoctor
                      ? "bg-emerald-100 text-emerald-700"
                      : "bg-brand-600 text-white hover:bg-brand-700"
                  }`}
                >
                  {ev.verifiedByDoctor ? "Verified ✓" : "Verify Event"}
                </button>
              </div>
            ))}
          </div>
        </div>
      </div>
    </AppShell>
  );
}
