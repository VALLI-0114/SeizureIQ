"use client";

import React, { useCallback, useEffect, useState } from "react";
import { CalendarClock, CheckCircle2 } from "lucide-react";
import {
  fetchFollowUpReminders,
  markFollowUpDone,
  type FollowUpReminderRecord,
} from "@/lib/api";
import { useSeizureIQ } from "@/context/SeizureIQContext";

export function FollowUpReminderBanner({
  role,
  patientId = "PAT-001",
}: {
  role: "patient" | "caregiver";
  patientId?: string;
}) {
  const { user, consentLinks, addNotification } = useSeizureIQ();
  const [reminders, setReminders] = useState<FollowUpReminderRecord[]>([]);
  const [busyId, setBusyId] = useState<string | null>(null);

  const caregiverConsentActive = consentLinks.some(
    (l) =>
      l.targetRole === "caregiver" &&
      l.status === "Active" &&
      l.permissions.alerts
  );

  const load = useCallback(async () => {
    try {
      const data = await fetchFollowUpReminders({
        patientId,
        recipientRole: role,
      });
      setReminders(data.reminders);
    } catch {
      // ignore if backend offline
    }
  }, [patientId, role]);

  useEffect(() => {
    void load();
  }, [load]);

  const handleMarkDone = async (rem: FollowUpReminderRecord) => {
    setBusyId(rem.patient_id);
    try {
      const updated = await markFollowUpDone(
        rem.patient_id,
        user?.name || (role === "caregiver" ? "Meera Sharma" : "Aarav Sharma"),
        role
      );
      setReminders((prev) =>
        prev.map((r) => (r.patient_id === updated.patient_id ? updated : r))
      );
      addNotification({
        title: "Follow-up Check-up Marked Done",
        body: `Check-up on ${rem.follow_up_date} marked done by ${updated.done_by} at ${updated.done_at}.`,
        category: "system",
        severity: "info",
        status: "Resolved",
        channel: "In-App",
      });
    } finally {
      setBusyId(null);
    }
  };

  const visible = reminders.filter((rem) => {
    if (rem.status !== "Sent" && rem.status !== "Done") return false;
    if (role === "caregiver" && (!rem.caregiver_active_consent || !caregiverConsentActive)) {
      return false;
    }
    return true;
  });

  if (visible.length === 0) return null;

  return (
    <div className="space-y-3">
      {visible.map((rem) => {
        const isDone = rem.status === "Done";
        const heading =
          role === "caregiver"
            ? `Tomorrow is ${rem.patient_name}'s next check-up date`
            : "Tomorrow is your next check-up date";

        return (
          <div
            key={rem.patient_id}
            className={`card-surface p-4 flex flex-wrap items-center justify-between gap-4 border ${
              isDone
                ? "border-emerald-200 bg-emerald-50/50"
                : "border-brand-200 bg-brand-50/60"
            }`}
          >
            <div className="flex items-start gap-3">
              <div
                className={`p-2 rounded-lg shrink-0 ${
                  isDone
                    ? "bg-emerald-100 text-semantic-success"
                    : "bg-brand-100 text-brand-600"
                }`}
              >
                {isDone ? (
                  <CheckCircle2 className="w-5 h-5" />
                ) : (
                  <CalendarClock className="w-5 h-5" />
                )}
              </div>
              <div className="space-y-0.5 text-sm">
                <p className="font-semibold text-ink">
                  {isDone ? "Follow-up Check-up Reminder Completed" : heading}
                </p>
                <p className="text-xs text-ink-muted">
                  Date: <strong>{rem.follow_up_date}</strong> · Doctor:{" "}
                  <strong>{rem.doctor_name}</strong> · Hospital:{" "}
                  <strong>{rem.hospital_name}</strong> · Timing:{" "}
                  <strong>{rem.timing}</strong> ({rem.hospital_timezone})
                </p>
                {isDone && rem.done_by && (
                  <p className="text-xs font-medium text-semantic-success pt-0.5">
                    Marked as done by {rem.done_by} on {rem.done_at}
                  </p>
                )}
              </div>
            </div>

            {!isDone && (
              <button
                onClick={() => void handleMarkDone(rem)}
                disabled={busyId === rem.patient_id}
                className="px-4 py-2 rounded-md bg-brand-600 text-white text-xs font-semibold hover:bg-brand-700 transition disabled:opacity-60"
              >
                {busyId === rem.patient_id ? "Saving..." : "Mark as done"}
              </button>
            )}
          </div>
        );
      })}
    </div>
  );
}
