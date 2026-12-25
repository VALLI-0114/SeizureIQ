"use client";

import React, { useEffect, useState } from "react";
import { Bell, CheckCheck, Copy, KeyRound, Send } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { StatusBadge } from "@/components/StatusBadge";
import { useSeizureIQ } from "@/context/SeizureIQContext";
import {
  isFirebaseConfigured,
  registerForWebPush,
  subscribeForegroundMessages,
} from "@/lib/firebase";
import {
  fetchFollowUpReminders,
  type FollowUpNotificationItem,
} from "@/lib/api";

export default function NotificationsPage() {
  const {
    notifications,
    markNotificationRead,
    markAllNotificationsRead,
    addNotification,
    fcmToken,
    setFcmToken,
  } = useSeizureIQ();

  const [fcmMessage, setFcmMessage] = useState<string | null>(null);
  const [registering, setRegistering] = useState(false);
  const [filter, setFilter] = useState<string>("all");
  const [followUpNotifs, setFollowUpNotifs] = useState<FollowUpNotificationItem[]>([]);

  useEffect(() => {
    void fetchFollowUpReminders()
      .then((res) => setFollowUpNotifs(res.notifications || []))
      .catch(() => {});
  }, []);

  useEffect(() => {
    let unsub: (() => void) | null = null;
    void subscribeForegroundMessages((title, body) => {
      addNotification({
        title,
        body,
        category: "seizure",
        severity: "critical",
        channel: "FCM Push",
      });
    }).then((fn) => {
      unsub = fn;
    });
    return () => {
      if (unsub) unsub();
    };
  }, [addNotification]);

  const handleRegisterFcm = async () => {
    setRegistering(true);
    const res = await registerForWebPush();
    setRegistering(false);
    setFcmMessage(res.message);
    if (res.token) {
      setFcmToken(res.token);
    }
  };

  const simulatePushAlert = () => {
    addNotification({
      title: "Simulated Caregiver Push Alert",
      body: "Test FCM push notification delivered to registered SeizureIQ device.",
      category: "seizure",
      severity: "warning",
      channel: "FCM Push",
    });
  };

  const copyToken = () => {
    if (fcmToken) {
      void navigator.clipboard.writeText(fcmToken);
      setFcmMessage("FCM token copied to clipboard.");
    }
  };

  const filtered = notifications.filter(
    (n) => filter === "all" || n.category === filter
  );

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold text-slate-900 flex items-center gap-2">
              <Bell className="w-6 h-6 text-brand-600" />
              Notifications & Firebase Web Push (FCM)
            </h1>
            <p className="text-sm text-slate-500">
              Register browser FCM tokens, test push alerts, and review
              notification history
            </p>
          </div>
          <div className="flex gap-2">
            <button
              onClick={simulatePushAlert}
              className="inline-flex items-center gap-2 px-3.5 py-2 rounded-xl border border-slate-200 bg-white text-slate-700 text-sm font-medium hover:bg-slate-50"
            >
              <Send className="w-4 h-4" />
              Simulate Push Alert
            </button>
            <button
              onClick={markAllNotificationsRead}
              className="inline-flex items-center gap-2 px-3.5 py-2 rounded-xl bg-brand-600 text-white text-sm font-medium hover:bg-brand-700"
            >
              <CheckCheck className="w-4 h-4" />
              Mark All Read
            </button>
          </div>
        </div>

        <div className="card-surface p-5 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-2.5">
              <div className="p-2 rounded-xl bg-amber-50 text-amber-600">
                <KeyRound className="w-5 h-5" />
              </div>
              <div>
                <h2 className="font-semibold text-slate-900">
                  Firebase Cloud Messaging (FCM) Registration
                </h2>
                <p className="text-xs text-slate-500">
                  Env status:{" "}
                  {isFirebaseConfigured()
                    ? "Firebase keys detected"
                    : "Prototype mode (configure NEXT_PUBLIC_FIREBASE_* in .env.local for live FCM)"}
                </p>
              </div>
            </div>
            <StatusBadge
              label={fcmToken ? "Token Registered" : "Not Registered"}
              variant={fcmToken ? "success" : "warning"}
            />
          </div>

          {fcmToken && (
            <div className="flex items-center justify-between gap-2 p-3 rounded-xl bg-slate-50 border border-slate-200">
              <code className="text-xs text-slate-700 truncate">
                {fcmToken}
              </code>
              <button
                onClick={copyToken}
                className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-white border border-slate-200 text-xs font-medium text-slate-700 hover:bg-slate-100 shrink-0"
              >
                <Copy className="w-3.5 h-3.5" />
                Copy
              </button>
            </div>
          )}

          {fcmMessage && (
            <p className="text-xs text-brand-700 bg-brand-50 border border-brand-200 rounded-xl p-3">
              {fcmMessage}
            </p>
          )}

          <button
            onClick={handleRegisterFcm}
            disabled={registering}
            className="px-4 py-2.5 rounded-xl bg-brand-600 text-white text-sm font-semibold hover:bg-brand-700 transition disabled:opacity-60"
          >
            {registering
              ? "Registering FCM Token..."
              : "Enable Web Push & Register FCM Token"}
          </button>
        </div>

        <div className="card-surface p-5 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="font-semibold text-slate-900">
              Notification History
            </h2>
            <div className="flex flex-wrap gap-1.5">
              {["all", "seizure", "medication", "sleep", "location"].map(
                (cat) => (
                  <button
                    key={cat}
                    onClick={() => setFilter(cat)}
                    className={`px-3 py-1 rounded-xl text-xs font-semibold capitalize transition ${
                      filter === cat
                        ? "bg-brand-600 text-white"
                        : "bg-slate-100 text-slate-600 hover:bg-slate-200"
                    }`}
                  >
                    {cat}
                  </button>
                )
              )}
            </div>
          </div>

          <div className="space-y-3">
            {followUpNotifs.map((fn) => (
              <div
                key={fn.id}
                className="p-4 rounded-xl border border-brand-200 bg-brand-50/40"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <StatusBadge label="follow-up" variant="info" />
                    <span className="text-xs text-slate-500">
                      Backend Scheduler ({fn.recipient_role}) · {fn.timestamp}
                    </span>
                  </div>
                </div>
                <h3 className="mt-2 font-semibold text-sm text-slate-900">
                  {fn.title}
                </h3>
                <p className="mt-1 text-xs text-slate-600">{fn.body}</p>
              </div>
            ))}
            {filtered.map((n) => (
              <div
                key={n.id}
                className={`p-4 rounded-xl border ${
                  n.read
                    ? "bg-white border-slate-200"
                    : "bg-brand-50/40 border-brand-200"
                }`}
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <StatusBadge
                      label={n.category}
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
                  {!n.read && (
                    <button
                      onClick={() => markNotificationRead(n.id)}
                      className="text-xs font-semibold text-brand-600 hover:underline"
                    >
                      Mark Read
                    </button>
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
      </div>
    </AppShell>
  );
}
