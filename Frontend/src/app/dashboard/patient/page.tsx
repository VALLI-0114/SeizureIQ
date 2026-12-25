"use client";

import React from "react";
import Link from "next/link";
import {
  Activity,
  Bell,
  Clock,
  FileHeart,
  History,
  Moon,
  Pill,
  Upload,
} from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { StatCard } from "@/components/StatCard";
import { StatusBadge } from "@/components/StatusBadge";
import { SeizureRiskGauge } from "@/components/SeizureRiskGauge";
import { EegWaveformChart } from "@/components/EegWaveformChart";
import { LocationSharingCard } from "@/components/LocationSharingCard";
import { FollowUpReminderBanner } from "@/components/FollowUpReminderBanner";
import { useSeizureIQ } from "@/context/SeizureIQContext";

export default function PatientDashboardPage() {
  const {
    user,
    eegResults,
    seizureEvents,
    medications,
    sleepLogs,
    notifications,
    toggleMedicationTaken,
  } = useSeizureIQ();

  const latestEeg = eegResults[0];
  const latestSleep = sleepLogs[0];
  const takenCount = medications.filter((m) => m.takenToday).length;
  const unreadNotifs = notifications.filter((n) => !n.read).length;

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold text-slate-900">
              Patient Monitoring Dashboard
            </h1>
            <p className="text-sm text-slate-500">
              Welcome back, {user?.name || "Aarav Sharma"} · 18-Channel EEG &
              Daily Health Overview
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            <Link
              href="/eeg/upload"
              className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-brand-600 text-white text-sm font-medium hover:bg-brand-700 transition"
            >
              <Upload className="w-4 h-4" />
              Upload EEG Window
            </Link>
            <Link
              href="/history"
              className="inline-flex items-center gap-2 px-4 py-2 rounded-xl border border-slate-200 bg-white text-slate-700 text-sm font-medium hover:bg-slate-50 transition"
            >
              <History className="w-4 h-4" />
              Log Seizure
            </Link>
          </div>
        </div>

        <FollowUpReminderBanner role="patient" />

        <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-4">
          <StatCard
            title="Latest EEG Risk"
            value={
              latestEeg
                ? `${(latestEeg.seizure_probability * 100).toFixed(1)}%`
                : "N/A"
            }
            subtitle={latestEeg?.is_seizure ? "Seizure pattern flagged" : "Normal baseline"}
            icon={<Activity className="w-5 h-5" />}
            accent={latestEeg?.is_seizure ? "rose" : "emerald"}
          />
          <StatCard
            title="Medications Today"
            value={`${takenCount} / ${medications.length}`}
            subtitle="Daily adherence tracking"
            icon={<Pill className="w-5 h-5" />}
            accent="blue"
          />
          <StatCard
            title="Last Night Sleep"
            value={latestSleep ? `${latestSleep.durationHours} hrs` : "—"}
            subtitle={
              latestSleep?.deprivationRisk
                ? "Sleep deprivation risk"
                : "Healthy sleep duration"
            }
            icon={<Moon className="w-5 h-5" />}
            accent={latestSleep?.deprivationRisk ? "amber" : "emerald"}
          />
          <StatCard
            title="Unread Alerts"
            value={unreadNotifs}
            subtitle={`${seizureEvents.length} logged seizure events`}
            icon={<Bell className="w-5 h-5" />}
            accent={unreadNotifs > 0 ? "amber" : "blue"}
          />
        </div>

        <div className="grid lg:grid-cols-3 gap-6">
          <div className="lg:col-span-2 card-surface p-5 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <h2 className="font-semibold text-slate-900">
                  Latest EEG Analysis ({latestEeg?.fileName || "No recording"})
                </h2>
                <p className="text-xs text-slate-500">
                  Evaluated {latestEeg?.timestamp || "—"} via CNNLSTM (256 Hz)
                </p>
              </div>
              {latestEeg && (
                <StatusBadge
                  label={latestEeg.is_seizure ? "Seizure Detected" : "Normal EEG"}
                  variant={latestEeg.is_seizure ? "danger" : "success"}
                />
              )}
            </div>

            {latestEeg && (
              <>
                <SeizureRiskGauge
                  probability={latestEeg.seizure_probability}
                  threshold={latestEeg.threshold}
                />
                <EegWaveformChart
                  channelsData={latestEeg.waveformPreview}
                  isSeizure={latestEeg.is_seizure}
                />
              </>
            )}
          </div>

          <div className="space-y-6">
            <div className="card-surface p-5 space-y-3">
              <div className="flex items-center justify-between">
                <h2 className="font-semibold text-slate-900 flex items-center gap-2">
                  <Clock className="w-4 h-4 text-brand-600" />
                  Today&apos;s Medication
                </h2>
                <Link
                  href="/reminders"
                  className="text-xs font-medium text-brand-600 hover:underline"
                >
                  Manage
                </Link>
              </div>
              <div className="space-y-2.5">
                {medications.map((med) => (
                  <div
                    key={med.id}
                    className="flex items-center justify-between p-3 rounded-xl bg-slate-50 border border-slate-200/70"
                  >
                    <div>
                      <p className="text-sm font-medium text-slate-900">
                        {med.name}
                      </p>
                      <p className="text-xs text-slate-500">
                        {med.dosage} · {med.scheduleTime}
                      </p>
                    </div>
                    <button
                      onClick={() => toggleMedicationTaken(med.id)}
                      className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition ${
                        med.takenToday
                          ? "bg-emerald-100 text-emerald-700"
                          : "bg-white border border-slate-200 text-slate-700 hover:bg-slate-100"
                      }`}
                    >
                      {med.takenToday ? "Taken" : "Mark Taken"}
                    </button>
                  </div>
                ))}
              </div>
            </div>

            <LocationSharingCard />
          </div>
        </div>

        <div className="card-surface p-5 space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="font-semibold text-slate-900 flex items-center gap-2">
              <FileHeart className="w-4 h-4 text-brand-600" />
              Recent Seizure Events
            </h2>
            <Link
              href="/history"
              className="text-xs font-medium text-brand-600 hover:underline"
            >
              View Full History
            </Link>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-sm text-left">
              <thead className="text-xs uppercase text-slate-500 border-b border-slate-200">
                <tr>
                  <th className="py-2.5 pr-4">Date & Time</th>
                  <th className="py-2.5 pr-4">Type</th>
                  <th className="py-2.5 pr-4">Duration</th>
                  <th className="py-2.5 pr-4">Severity</th>
                  <th className="py-2.5 pr-4">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {seizureEvents.slice(0, 3).map((ev) => (
                  <tr key={ev.id}>
                    <td className="py-3 pr-4 font-medium text-slate-900">
                      {ev.date} · {ev.time}
                    </td>
                    <td className="py-3 pr-4 text-slate-600">{ev.type}</td>
                    <td className="py-3 pr-4 text-slate-600">
                      {ev.durationSec}s
                    </td>
                    <td className="py-3 pr-4">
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
                    </td>
                    <td className="py-3 pr-4">
                      <StatusBadge
                        label={
                          ev.verifiedByDoctor
                            ? "Doctor Verified"
                            : "Pending Review"
                        }
                        variant={ev.verifiedByDoctor ? "success" : "neutral"}
                      />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </AppShell>
  );
}
