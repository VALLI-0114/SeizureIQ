"use client";

import React, { useState } from "react";
import { Plus, ShieldAlert, ShieldCheck, Trash2 } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { StatusBadge } from "@/components/StatusBadge";
import { useSeizureIQ } from "@/context/SeizureIQContext";
import type { ConsentLink } from "@/types";

export default function SharingConsentPage() {
  const {
    consentLinks,
    toggleConsentPermission,
    revokeConsentLink,
    createConsentInvite,
  } = useSeizureIQ();

  const [targetName, setTargetName] = useState("");
  const [targetEmail, setTargetEmail] = useState("");
  const [targetRole, setTargetRole] = useState<"caregiver" | "doctor">("caregiver");
  const [confirmRevokeId, setConfirmRevokeId] = useState<string | null>(null);

  const handleInvite = (e: React.FormEvent) => {
    e.preventDefault();
    if (!targetName || !targetEmail) return;
    createConsentInvite({ targetName, targetEmail, targetRole });
    setTargetName("");
    setTargetEmail("");
  };

  return (
    <AppShell>
      <div className="space-y-6 max-w-4xl">
        <div>
          <h1 className="text-2xl font-bold text-ink flex items-center gap-2">
            <ShieldCheck className="w-6 h-6 text-brand-600" />
            Sharing & Consent Management (P7)
          </h1>
          <p className="text-sm text-ink-muted">
            Invite a doctor or caregiver with a 24-hour one-time code, control
            per-data-type sharing, or revoke access at any time.
          </p>
        </div>

        <form
          onSubmit={handleInvite}
          className="card-surface p-5 grid sm:grid-cols-4 gap-3 items-end"
        >
          <div>
            <label className="block text-xs font-semibold text-ink mb-1">
              Name
            </label>
            <input
              type="text"
              required
              value={targetName}
              onChange={(e) => setTargetName(e.target.value)}
              placeholder="Dr. / Caregiver name"
              className="w-full px-3 py-2 rounded-md border border-surface-border text-sm"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-ink mb-1">
              Email
            </label>
            <input
              type="email"
              required
              value={targetEmail}
              onChange={(e) => setTargetEmail(e.target.value)}
              placeholder="invitee@example.com"
              className="w-full px-3 py-2 rounded-md border border-surface-border text-sm"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-ink mb-1">
              Role
            </label>
            <select
              value={targetRole}
              onChange={(e) =>
                setTargetRole(e.target.value as "caregiver" | "doctor")
              }
              className="w-full px-3 py-2 rounded-md border border-surface-border text-sm"
            >
              <option value="caregiver">Caregiver</option>
              <option value="doctor">Doctor</option>
            </select>
          </div>
          <button
            type="submit"
            className="inline-flex items-center justify-center gap-1.5 px-4 py-2 rounded-md bg-brand-600 text-white text-sm font-semibold hover:bg-brand-700 min-h-[40px]"
          >
            <Plus className="w-4 h-4" />
            Send Invite
          </button>
        </form>

        <div className="space-y-4">
          {consentLinks.map((link) => {
            const isRevoked =
              link.status === "Revoked" || link.status === "Expired";
            return (
              <div key={link.id} className="card-surface p-5 space-y-4">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div>
                    <div className="flex items-center gap-2">
                      <h2 className="font-semibold text-ink">
                        {link.targetName}
                      </h2>
                      <StatusBadge
                        label={link.targetRole}
                        variant="neutral"
                      />
                      <StatusBadge
                        label={link.status}
                        variant={
                          link.status === "Active"
                            ? "success"
                            : link.status === "Pending"
                            ? "warning"
                            : "danger"
                        }
                      />
                    </div>
                    <p className="text-xs text-ink-muted mt-0.5">
                      {link.targetEmail}
                      {link.inviteCode &&
                        ` · One-time code: ${link.inviteCode} (expires ${link.expiresAt})`}
                    </p>
                  </div>

                  {!isRevoked && (
                    <button
                      onClick={() => setConfirmRevokeId(link.id)}
                      className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md border border-rose-200 text-semantic-danger text-xs font-semibold hover:bg-rose-50"
                    >
                      <Trash2 className="w-3.5 h-3.5" />
                      Revoke Access
                    </button>
                  )}
                </div>

                {!isRevoked && (
                  <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 pt-2 border-t border-slate-100">
                    {(
                      ["results", "reminders", "alerts", "location"] as Array<
                        keyof ConsentLink["permissions"]
                      >
                    ).map((perm) => (
                      <label
                        key={perm}
                        className="flex items-center justify-between p-2.5 rounded-md bg-slate-50 border border-slate-200 text-xs font-medium text-ink cursor-pointer"
                      >
                        <span className="capitalize">{perm}</span>
                        <input
                          type="checkbox"
                          checked={link.permissions[perm]}
                          onChange={() =>
                            toggleConsentPermission(link.id, perm)
                          }
                          className="accent-brand-600 w-4 h-4"
                        />
                      </label>
                    ))}
                  </div>
                )}

                {confirmRevokeId === link.id && (
                  <div className="p-3.5 rounded-md bg-rose-50 border border-rose-200 flex flex-wrap items-center justify-between gap-3">
                    <div className="flex items-center gap-2 text-xs text-rose-900">
                      <ShieldAlert className="w-4 h-4 shrink-0" />
                      <span>
                        Confirm revoking access for {link.targetName}? Cached
                        patient data will be cleared.
                      </span>
                    </div>
                    <div className="flex gap-2">
                      <button
                        onClick={() => setConfirmRevokeId(null)}
                        className="px-3 py-1.5 rounded-md bg-white border border-slate-200 text-xs font-medium"
                      >
                        Cancel
                      </button>
                      <button
                        onClick={() => {
                          revokeConsentLink(link.id);
                          setConfirmRevokeId(null);
                        }}
                        className="px-3 py-1.5 rounded-md bg-semantic-danger text-white text-xs font-semibold"
                      >
                        Confirm Revoke
                      </button>
                    </div>
                  </div>
                )}
              </div>
            );
          })}
        </div>
      </div>
    </AppShell>
  );
}
