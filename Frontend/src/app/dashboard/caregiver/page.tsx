"use client";

import React from "react";
import Link from "next/link";
import {
  AlertTriangle,
  BellRing,
  MapPin,
  PhoneCall,
  ShieldCheck,
  UserCheck,
} from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { StatCard } from "@/components/StatCard";
import { StatusBadge } from "@/components/StatusBadge";
import { FollowUpReminderBanner } from "@/components/FollowUpReminderBanner";
import { useSeizureIQ } from "@/context/SeizureIQContext";

export default function CaregiverDashboardPage() {
  const {
    user,
    healthRecord,
    location,
    notifications,
    seizureEvents,
    medications,
    acknowledgeAlert,
    addNotification,
  } = useSeizureIQ();

  const criticalAlerts = notifications.filter(
    (n) => n.severity === "critical" || n.category === "seizure"
  );
  const pendingMeds = medications.filter((m) => !m.takenToday).length;

  const sendCaregiverCheckIn = () => {
    addNotification({
      title: "Caregiver Check-In Sent",
      body: `${user?.name || "Meera Sharma"} sent a wellness check-in to Aarav Sharma.`,
      category: "system",
      severity: "info",
      channel: "FCM Push",
    });
  };

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold text-slate-900">
              Caregiver Monitoring Dashboard
            </h1>
            <p className="text-sm text-slate-500">
              Caregiver: {user?.name || "Meera Sharma"} · Linked Patient: Aarav
              Sharma
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            <button
              onClick={sendCaregiverCheckIn}
              className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-brand-600 text-white text-sm font-medium hover:bg-brand-700 transition"
            >
              <BellRing className="w-4 h-4" />
              Send Check-In Ping
            </button>
            <a
              href={`tel:${healthRecord.emergencyContact.phone}`}
              className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-rose-600 text-white text-sm font-medium hover:bg-rose-700 transition"
            >
              <PhoneCall className="w-4 h-4" />
              Call Patient / Emergency
            </a>
          </div>
        </div>

        <FollowUpReminderBanner role="caregiver" />

        <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-4">
          <StatCard
            title="Linked Patient"
            value="Aarav Sharma"
            subtitle={healthRecord.diagnosis}
            icon={<UserCheck className="w-5 h-5" />}
            accent="blue"
          />
          <StatCard
            title="Seizure Alerts"
            value={criticalAlerts.length}
            subtitle="Recent AI & event alerts"
            icon={<AlertTriangle className="w-5 h-5" />}
            accent={criticalAlerts.length > 0 ? "rose" : "emerald"}
          />
          <StatCard
            title="Location Status"
            value={location.sharingEnabled ? "Live" : "Paused"}
            subtitle={
              location.sharingEnabled
                ? `${location.latitude}, ${location.longitude}`
                : "Awaiting patient permission"
            }
            icon={<MapPin className="w-5 h-5" />}
            accent={location.sharingEnabled ? "emerald" : "amber"}
          />
          <StatCard
            title="Pending Doses"
            value={pendingMeds}
            subtitle="Medication doses remaining today"
            icon={<ShieldCheck className="w-5 h-5" />}
            accent={pendingMeds > 0 ? "amber" : "emerald"}
          />
        </div>

        <div className="grid lg:grid-cols-3 gap-6">
          <div className="lg:col-span-2 card-surface p-5 space-y-4">
            <div className="flex items-center justify-between">
              <h2 className="font-semibold text-slate-900">
                Real-Time Alert Feed (FCM & In-App)
              </h2>
              <Link
                href="/notifications"
                className="text-xs font-medium text-brand-600 hover:underline"
              >
                Manage FCM Settings
              </Link>
            </div>
            <div className="space-y-3">
              {notifications.map((n) => (
                <div
                  key={n.id}
                  className={`p-4 rounded-xl border transition ${
                    n.read
                      ? "bg-white border-slate-200"
                      : "bg-brand-50/40 border-brand-200"
                  }`}
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <StatusBadge
                        label={n.severity.toUpperCase()}
                        variant={
                          n.severity === "critical"
                            ? "danger"
                            : n.severity === "warning"
                            ? "warning"
                            : "info"
                        }
                      />
                      <span className="text-xs text-slate-500">
                        {n.channel} · {n.timestamp}
                      </span>
                    </div>
                    {n.status !== "Acknowledged" && n.status !== "Cancelled" ? (
                      <button
                        onClick={() => acknowledgeAlert(n.id)}
                        className="text-xs font-medium text-brand-600 hover:underline"
                      >
                        Acknowledge
                      </button>
                    ) : (
                      <span className="text-xs text-ink-muted">
                        {n.status}
                        {n.acknowledgedBy ? ` by ${n.acknowledgedBy}` : ""}
                      </span>
                    )}
                  </div>
                  <h3 className="mt-2 font-semibold text-sm text-slate-900">
                    {n.title}
                  </h3>
                  <p className="mt-1 text-xs text-slate-600">{n.body}</p>
                </div>
              ))}
            </div>
          </div>

          <div className="space-y-6">
            <div className="card-surface p-5 space-y-3">
              <h2 className="font-semibold text-slate-900 flex items-center gap-2">
                <MapPin className="w-4 h-4 text-brand-600" />
                Patient Last Known Location
              </h2>
              <div className="p-3.5 rounded-xl bg-slate-50 border border-slate-200 text-sm space-y-1.5">
                <div className="flex justify-between">
                  <span className="text-slate-500">Permission:</span>
                  <StatusBadge
                    label={location.sharingEnabled ? "Granted" : "Not Shared"}
                    variant={location.sharingEnabled ? "success" : "warning"}
                  />
                </div>
                <div className="flex justify-between">
                  <span className="text-slate-500">Lat / Lng:</span>
                  <span className="font-mono text-xs text-slate-900">
                    {location.sharingEnabled
                      ? `${location.latitude}, ${location.longitude}`
                      : "Hidden (sharing off)"}
                  </span>
                </div>
                <div className="flex justify-between">
                  <span className="text-slate-500">Updated:</span>
                  <span className="text-xs text-slate-700">
                    {location.timestamp}
                  </span>
                </div>
              </div>
              <Link
                href="/location"
                className="block text-center py-2 rounded-xl border border-slate-200 text-xs font-semibold text-slate-700 hover:bg-slate-50"
              >
                Open Location Console
              </Link>
            </div>

            <div className="card-surface p-5 space-y-3">
              <h2 className="font-semibold text-slate-900">
                Recent Seizure Summary
              </h2>
              <div className="space-y-2">
                {seizureEvents.slice(0, 3).map((ev) => (
                  <div
                    key={ev.id}
                    className="p-3 rounded-xl bg-slate-50 border border-slate-200/70 text-xs space-y-1"
                  >
                    <div className="flex items-center justify-between font-semibold text-slate-900">
                      <span>
                        {ev.date} · {ev.type}
                      </span>
                      <span>{ev.durationSec}s</span>
                    </div>
                    <p className="text-slate-600">{ev.preIctalSymptoms}</p>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </div>
      </div>
    </AppShell>
  );
}
