"use client";

import React, { useState } from "react";
import { AlertCircle, Building2, Clock, Copy } from "lucide-react";
import type { DayTiming, DoctorProfileData } from "@/types";

const WEEK_DAYS = [
  "Monday",
  "Tuesday",
  "Wednesday",
  "Thursday",
  "Friday",
  "Saturday",
  "Sunday",
];

interface DoctorProfileFormProps {
  initialHospitalName?: string;
  initialDays?: string[];
  initialTimings?: Record<string, DayTiming>;
  submitLabel: string;
  onCancel?: () => void;
  onSubmit: (
    payload: Omit<DoctorProfileData, "doctor_id" | "completed">
  ) => Promise<void>;
}

export function DoctorProfileForm({
  initialHospitalName = "",
  initialDays = [],
  initialTimings = {},
  submitLabel,
  onCancel,
  onSubmit,
}: DoctorProfileFormProps) {
  const [hospitalName, setHospitalName] = useState(initialHospitalName);
  const [daysAvailable, setDaysAvailable] = useState<string[]>(initialDays);
  const [timings, setTimings] =
    useState<Record<string, DayTiming>>(initialTimings);

  const [hospitalError, setHospitalError] = useState<string | null>(null);
  const [daysError, setDaysError] = useState<string | null>(null);
  const [timingErrors, setTimingErrors] = useState<Record<string, string>>({});
  const [saveError, setSaveError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  const toggleDay = (day: string) => {
    setDaysError(null);
    setDaysAvailable((prev) => {
      if (prev.includes(day)) {
        return prev.filter((d) => d !== day);
      }
      // Preserve Monday-to-Sunday order
      const next = [...prev, day].sort(
        (a, b) => WEEK_DAYS.indexOf(a) - WEEK_DAYS.indexOf(b)
      );
      setTimings((tPrev) => ({
        ...tPrev,
        [day]: tPrev[day] || { start: "09:00", end: "17:00" },
      }));
      return next;
    });
  };

  const updateTiming = (day: string, field: "start" | "end", value: string) => {
    setTimingErrors((prev) => {
      const next = { ...prev };
      delete next[day];
      return next;
    });
    setTimings((prev) => ({
      ...prev,
      [day]: {
        start: field === "start" ? value : prev[day]?.start || "",
        end: field === "end" ? value : prev[day]?.end || "",
      },
    }));
  };

  const copyToAllSelected = (sourceDay: string) => {
    const src = timings[sourceDay] || { start: "09:00", end: "17:00" };
    setTimingErrors({});
    setTimings((prev) => {
      const next = { ...prev };
      for (const day of daysAvailable) {
        next[day] = { start: src.start, end: src.end };
      }
      return next;
    });
  };

  const validate = (): boolean => {
    let valid = true;

    if (!hospitalName.trim()) {
      setHospitalError("Please enter your hospital name.");
      valid = false;
    } else {
      setHospitalError(null);
    }

    if (daysAvailable.length === 0) {
      setDaysError("Please select at least one available day.");
      valid = false;
    } else {
      setDaysError(null);
    }

    const nextTimingErrors: Record<string, string> = {};
    for (const day of daysAvailable) {
      const t = timings[day];
      if (!t || !t.start || !t.end) {
        nextTimingErrors[day] = `Start and end time are required for ${day}.`;
        valid = false;
      } else if (t.end <= t.start) {
        nextTimingErrors[day] = "End time must be later than start time.";
        valid = false;
      }
    }
    setTimingErrors(nextTimingErrors);

    return valid;
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaveError(null);
    if (!validate()) return;

    setSaving(true);
    try {
      const selectedTimings: Record<string, DayTiming> = {};
      for (const day of daysAvailable) {
        selectedTimings[day] = timings[day];
      }
      await onSubmit({
        hospital_name: hospitalName.trim(),
        days_available: daysAvailable,
        timings: selectedTimings,
      });
    } catch (err) {
      setSaveError(
        err instanceof Error
          ? err.message
          : "Failed to save profile. Please try again."
      );
    } finally {
      setSaving(false);
    }
  };

  return (
    <form onSubmit={handleSubmit} className="space-y-6" noValidate>
      {saveError && (
        <div className="flex items-start gap-2.5 rounded-xl bg-rose-50 border border-rose-200 p-3.5 text-xs text-rose-900">
          <AlertCircle className="w-4 h-4 text-semantic-danger shrink-0 mt-0.5" />
          <span>{saveError}</span>
        </div>
      )}

      {/* Hospital Name */}
      <div>
        <label
          htmlFor="hospital-name"
          className="block text-xs font-semibold text-ink mb-1.5"
        >
          Hospital Name *
        </label>
        <div className="relative">
          <Building2 className="w-4 h-4 text-ink-muted absolute left-3 top-3" />
          <input
            id="hospital-name"
            type="text"
            value={hospitalName}
            onChange={(e) => {
              setHospitalName(e.target.value);
              if (e.target.value.trim()) setHospitalError(null);
            }}
            placeholder="e.g., NeuroCare Clinical Research Center"
            className="w-full pl-9 pr-3 py-2.5 rounded-md border border-slate-200 text-sm text-ink focus:outline-none focus:ring-2 focus:ring-brand-600"
          />
        </div>
        {hospitalError && (
          <p className="mt-1 text-xs text-semantic-danger">{hospitalError}</p>
        )}
      </div>

      {/* Days Available */}
      <div>
        <span className="block text-xs font-semibold text-ink mb-2">
          Days Available *
        </span>
        <div className="flex flex-wrap gap-2">
          {WEEK_DAYS.map((day) => {
            const selected = daysAvailable.includes(day);
            return (
              <button
                key={day}
                type="button"
                onClick={() => toggleDay(day)}
                aria-pressed={selected}
                className={`px-3.5 py-2 rounded-full text-xs font-semibold border transition min-h-[38px] ${
                  selected
                    ? "bg-brand-600 text-white border-brand-600"
                    : "bg-white text-ink-muted border-slate-200 hover:bg-slate-50"
                }`}
              >
                {day}
              </button>
            );
          })}
        </div>
        {daysError && (
          <p className="mt-1.5 text-xs text-semantic-danger">{daysError}</p>
        )}
      </div>

      {/* Timings per Selected Day */}
      {daysAvailable.length > 0 && (
        <div className="space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span className="text-xs font-semibold text-ink flex items-center gap-1.5">
              <Clock className="w-4 h-4 text-brand-600" />
              Timing at the Hospital *
            </span>
            {daysAvailable.length > 1 && (
              <button
                type="button"
                onClick={() => copyToAllSelected(daysAvailable[0])}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md border border-brand-600 text-brand-600 bg-white text-xs font-semibold hover:bg-brand-50 transition"
              >
                <Copy className="w-3.5 h-3.5" />
                Copy to all selected days
              </button>
            )}
          </div>

          <div className="space-y-2.5">
            {daysAvailable.map((day) => {
              const t = timings[day] || { start: "", end: "" };
              const err = timingErrors[day];
              return (
                <div
                  key={day}
                  className="p-3.5 rounded-xl bg-slate-50 border border-slate-200/80 space-y-1.5"
                >
                  <div className="grid sm:grid-cols-3 gap-3 items-center">
                    <span className="text-sm font-semibold text-ink">
                      {day}
                    </span>
                    <div>
                      <label className="block text-[11px] text-ink-muted mb-0.5">
                        Start time
                      </label>
                      <input
                        type="time"
                        value={t.start}
                        onChange={(e) =>
                          updateTiming(day, "start", e.target.value)
                        }
                        className="w-full px-3 py-2 rounded-md border border-slate-200 bg-white text-sm text-ink focus:outline-none focus:ring-2 focus:ring-brand-600"
                      />
                    </div>
                    <div>
                      <label className="block text-[11px] text-ink-muted mb-0.5">
                        End time
                      </label>
                      <input
                        type="time"
                        value={t.end}
                        onChange={(e) =>
                          updateTiming(day, "end", e.target.value)
                        }
                        className="w-full px-3 py-2 rounded-md border border-slate-200 bg-white text-sm text-ink focus:outline-none focus:ring-2 focus:ring-brand-600"
                      />
                    </div>
                  </div>
                  {err && (
                    <p className="text-xs text-semantic-danger">{err}</p>
                  )}
                </div>
              );
            })}
          </div>
        </div>
      )}

      <div className="flex flex-wrap justify-end gap-2 pt-2">
        {onCancel && (
          <button
            type="button"
            onClick={onCancel}
            disabled={saving}
            className="px-4 py-2.5 rounded-md border border-slate-200 bg-white text-ink-muted text-sm font-medium hover:bg-slate-50 disabled:opacity-60"
          >
            Cancel
          </button>
        )}
        <button
          type="submit"
          disabled={saving}
          className="px-5 py-2.5 rounded-md bg-brand-600 text-white text-sm font-semibold hover:bg-brand-700 transition disabled:opacity-60"
        >
          {saving ? "Saving..." : submitLabel}
        </button>
      </div>
    </form>
  );
}
