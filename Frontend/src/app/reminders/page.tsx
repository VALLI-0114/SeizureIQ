"use client";

import React, { useState } from "react";
import { Clock, Moon, Pill, Plus } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { StatusBadge } from "@/components/StatusBadge";
import { useSeizureIQ } from "@/context/SeizureIQContext";

export default function RemindersPage() {
  const {
    medications,
    toggleMedicationTaken,
    addMedication,
    sleepLogs,
    addSleepLog,
  } = useSeizureIQ();

  const [medName, setMedName] = useState("");
  const [dosage, setDosage] = useState("");
  const [scheduleTime, setScheduleTime] = useState("09:00 PM");

  const [sleepDate, setSleepDate] = useState("2026-12-25");
  const [bedtime, setBedtime] = useState("11:00 PM");
  const [wakeTime, setWakeTime] = useState("06:30 AM");
  const [durationHours, setDurationHours] = useState(7.5);

  const handleAddMed = (e: React.FormEvent) => {
    e.preventDefault();
    if (!medName || !dosage) return;
    addMedication({
      name: medName,
      dosage,
      scheduleTime,
      frequency: "Daily",
    });
    setMedName("");
    setDosage("");
  };

  const handleAddSleep = (e: React.FormEvent) => {
    e.preventDefault();
    const hours = Number(durationHours);
    addSleepLog({
      date: sleepDate,
      bedtime,
      wakeTime,
      durationHours: hours,
      quality: hours >= 7 ? "Good" : hours >= 6 ? "Fair" : "Poor",
    });
  };

  return (
    <AppShell>
      <div className="space-y-6">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 flex items-center gap-2">
            <Clock className="w-6 h-6 text-brand-600" />
            Medication & Sleep Reminders
          </h1>
          <p className="text-sm text-slate-500">
            Maintain anti-epileptic medication adherence and monitor sleep
            deprivation risk
          </p>
        </div>

        <div className="grid lg:grid-cols-2 gap-6">
          <div className="card-surface p-5 space-y-4">
            <h2 className="font-semibold text-slate-900 flex items-center gap-2">
              <Pill className="w-4 h-4 text-brand-600" />
              Medication Schedule
            </h2>

            <div className="space-y-2.5">
              {medications.map((med) => (
                <div
                  key={med.id}
                  className="flex items-center justify-between p-3.5 rounded-xl bg-slate-50 border border-slate-200/80"
                >
                  <div>
                    <p className="font-semibold text-sm text-slate-900">
                      {med.name}{" "}
                      <span className="font-normal text-slate-500">
                        ({med.dosage})
                      </span>
                    </p>
                    <p className="text-xs text-slate-500">
                      {med.scheduleTime} · {med.frequency} · Adherence:{" "}
                      {med.adherenceRate}%
                    </p>
                  </div>
                  <button
                    onClick={() => toggleMedicationTaken(med.id)}
                    className={`px-3.5 py-1.5 rounded-xl text-xs font-semibold transition ${
                      med.takenToday
                        ? "bg-emerald-100 text-emerald-700"
                        : "bg-brand-600 text-white hover:bg-brand-700"
                    }`}
                  >
                    {med.takenToday ? "Taken ✓" : "Mark Taken"}
                  </button>
                </div>
              ))}
            </div>

            <form
              onSubmit={handleAddMed}
              className="pt-3 border-t border-slate-100 grid sm:grid-cols-3 gap-2"
            >
              <input
                type="text"
                placeholder="Medication name"
                value={medName}
                onChange={(e) => setMedName(e.target.value)}
                className="px-3 py-2 rounded-xl border border-slate-200 text-xs"
                required
              />
              <input
                type="text"
                placeholder="Dosage (e.g. 250 mg)"
                value={dosage}
                onChange={(e) => setDosage(e.target.value)}
                className="px-3 py-2 rounded-xl border border-slate-200 text-xs"
                required
              />
              <button
                type="submit"
                className="inline-flex items-center justify-center gap-1 px-3 py-2 rounded-xl bg-slate-900 text-white text-xs font-semibold hover:bg-slate-800"
              >
                <Plus className="w-3.5 h-3.5" />
                Add Reminder
              </button>
            </form>
          </div>

          <div className="card-surface p-5 space-y-4">
            <h2 className="font-semibold text-slate-900 flex items-center gap-2">
              <Moon className="w-4 h-4 text-brand-600" />
              Sleep Tracker & Deprivation Alerts
            </h2>

            <div className="space-y-2.5">
              {sleepLogs.map((log) => (
                <div
                  key={log.id}
                  className="flex items-center justify-between p-3.5 rounded-xl bg-slate-50 border border-slate-200/80"
                >
                  <div>
                    <p className="font-semibold text-sm text-slate-900">
                      {log.date} · {log.durationHours} hrs
                    </p>
                    <p className="text-xs text-slate-500">
                      {log.bedtime} → {log.wakeTime}
                    </p>
                  </div>
                  <StatusBadge
                    label={
                      log.deprivationRisk ? "Deprivation Risk" : log.quality
                    }
                    variant={
                      log.deprivationRisk
                        ? "danger"
                        : log.quality === "Good"
                        ? "success"
                        : "warning"
                    }
                  />
                </div>
              ))}
            </div>

            <form
              onSubmit={handleAddSleep}
              className="pt-3 border-t border-slate-100 grid grid-cols-2 sm:grid-cols-4 gap-2"
            >
              <input
                type="date"
                value={sleepDate}
                onChange={(e) => setSleepDate(e.target.value)}
                className="px-2.5 py-2 rounded-xl border border-slate-200 text-xs"
              />
              <input
                type="text"
                value={bedtime}
                onChange={(e) => setBedtime(e.target.value)}
                placeholder="Bedtime"
                className="px-2.5 py-2 rounded-xl border border-slate-200 text-xs"
              />
              <input
                type="number"
                step="0.1"
                min="0"
                max="16"
                value={durationHours}
                onChange={(e) => setDurationHours(Number(e.target.value))}
                className="px-2.5 py-2 rounded-xl border border-slate-200 text-xs"
              />
              <button
                type="submit"
                className="px-3 py-2 rounded-xl bg-brand-600 text-white text-xs font-semibold hover:bg-brand-700"
              >
                Log Sleep
              </button>
            </form>
          </div>
        </div>
      </div>
    </AppShell>
  );
}
