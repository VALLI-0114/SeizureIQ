"use client";

import React, { useState } from "react";
import { FileHeart, Printer, Save } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { StatusBadge } from "@/components/StatusBadge";
import { useSeizureIQ } from "@/context/SeizureIQContext";

export default function HealthRecordsPage() {
  const { healthRecord, updateHealthRecord, medications } = useSeizureIQ();
  const [summary, setSummary] = useState(healthRecord.clinicalSummary);
  const [savedNotice, setSavedNotice] = useState(false);

  const handleSave = () => {
    updateHealthRecord({ clinicalSummary: summary });
    setSavedNotice(true);
    setTimeout(() => setSavedNotice(false), 2500);
  };

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold text-slate-900 flex items-center gap-2">
              <FileHeart className="w-6 h-6 text-brand-600" />
              Patient Health Records & Reports
            </h1>
            <p className="text-sm text-slate-500">
              Clinical profile, allergies, emergency contacts, and active
              prescriptions
            </p>
          </div>
          <button
            onClick={() => window.print()}
            className="inline-flex items-center gap-2 px-4 py-2 rounded-xl border border-slate-200 bg-white text-slate-700 text-sm font-medium hover:bg-slate-50"
          >
            <Printer className="w-4 h-4" />
            Print / Save PDF
          </button>
        </div>

        <div className="grid md:grid-cols-2 gap-6">
          <div className="card-surface p-5 space-y-4">
            <h2 className="font-semibold text-slate-900">
              Clinical Diagnosis & Care Team
            </h2>
            <div className="space-y-2.5 text-sm">
              <div className="flex justify-between py-1.5 border-b border-slate-100">
                <span className="text-slate-500">Primary Diagnosis</span>
                <span className="font-semibold text-slate-900">
                  {healthRecord.diagnosis}
                </span>
              </div>
              <div className="flex justify-between py-1.5 border-b border-slate-100">
                <span className="text-slate-500">Classification</span>
                <span className="text-slate-800">
                  {healthRecord.epilepsyType}
                </span>
              </div>
              <div className="flex justify-between py-1.5 border-b border-slate-100">
                <span className="text-slate-500">Attending Neurologist</span>
                <span className="text-slate-800">{healthRecord.neurologist}</span>
              </div>
              <div className="flex justify-between py-1.5 border-b border-slate-100">
                <span className="text-slate-500">Hospital / Center</span>
                <span className="text-slate-800">{healthRecord.hospital}</span>
              </div>
              <div className="flex justify-between py-1.5 border-b border-slate-100">
                <span className="text-slate-500">Blood Group</span>
                <StatusBadge label={healthRecord.bloodGroup} variant="danger" />
              </div>
              <div className="flex justify-between py-1.5">
                <span className="text-slate-500">Known Allergies</span>
                <span className="text-rose-700 font-medium">
                  {healthRecord.allergies.join(", ")}
                </span>
              </div>
            </div>
          </div>

          <div className="card-surface p-5 space-y-4">
            <h2 className="font-semibold text-slate-900">
              Emergency Contact & Active Medications
            </h2>
            <div className="p-3.5 rounded-xl bg-rose-50/70 border border-rose-200 text-sm space-y-1">
              <p className="font-semibold text-rose-900">
                {healthRecord.emergencyContact.name}
              </p>
              <p className="text-xs text-rose-700">
                Relation: {healthRecord.emergencyContact.relation} · Phone:{" "}
                {healthRecord.emergencyContact.phone}
              </p>
            </div>

            <div className="space-y-2">
              <p className="text-xs font-semibold uppercase text-slate-500">
                Current Medications
              </p>
              {medications.map((m) => (
                <div
                  key={m.id}
                  className="flex items-center justify-between p-3 rounded-xl bg-slate-50 border border-slate-200/70 text-sm"
                >
                  <div>
                    <p className="font-medium text-slate-900">{m.name}</p>
                    <p className="text-xs text-slate-500">
                      {m.dosage} · {m.frequency} ({m.scheduleTime})
                    </p>
                  </div>
                  <StatusBadge
                    label={`${m.adherenceRate}% adherence`}
                    variant="success"
                  />
                </div>
              ))}
            </div>
          </div>
        </div>

        <div className="card-surface p-5 space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="font-semibold text-slate-900">
              Clinical Summary Notes
            </h2>
            <span className="text-xs text-slate-500">
              Last Updated: {healthRecord.lastUpdated}
            </span>
          </div>
          <textarea
            rows={4}
            value={summary}
            onChange={(e) => setSummary(e.target.value)}
            className="w-full p-3 rounded-xl border border-slate-200 text-sm text-slate-800 focus:outline-none focus:ring-2 focus:ring-brand-500"
          />
          <div className="flex items-center justify-between">
            {savedNotice ? (
              <span className="text-xs font-semibold text-emerald-600">
                Health record updated.
              </span>
            ) : (
              <span />
            )}
            <button
              onClick={handleSave}
              className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-brand-600 text-white text-sm font-semibold hover:bg-brand-700"
            >
              <Save className="w-4 h-4" />
              Save Notes
            </button>
          </div>
        </div>
      </div>
    </AppShell>
  );
}
