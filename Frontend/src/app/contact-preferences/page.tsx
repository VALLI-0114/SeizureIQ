"use client";

import React, { useState } from "react";
import { Phone, Save } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { useSeizureIQ } from "@/context/SeizureIQContext";
import type { ContactPreferences } from "@/types";

export default function ContactPreferencesPage() {
  const { contactPreferences, updateContactPreferences } = useSeizureIQ();
  const [channel, setChannel] = useState<ContactPreferences["channel"]>(
    contactPreferences.channel
  );
  const [primaryContact, setPrimaryContact] = useState(
    contactPreferences.primaryContact
  );
  const [backupContact, setBackupContact] = useState(
    contactPreferences.backupContact
  );
  const [saved, setSaved] = useState(false);

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    updateContactPreferences({ channel, primaryContact, backupContact });
    setSaved(true);
    setTimeout(() => setSaved(false), 2500);
  };

  return (
    <AppShell>
      <div className="space-y-6 max-w-2xl">
        <div>
          <h1 className="text-2xl font-bold text-ink flex items-center gap-2">
            <Phone className="w-6 h-6 text-brand-600" />
            Caregiver Contact Preferences (C3)
          </h1>
          <p className="text-sm text-ink-muted">
            Configure preferred alert channel, primary phone or email, and
            backup contact.
          </p>
        </div>

        <form onSubmit={handleSubmit} className="card-surface p-6 space-y-4">
          <div>
            <label className="block text-xs font-semibold text-ink mb-1">
              Preferred Alert Channel
            </label>
            <select
              value={channel}
              onChange={(e) =>
                setChannel(e.target.value as ContactPreferences["channel"])
              }
              className="w-full px-3 py-2.5 rounded-md border border-surface-border text-sm"
            >
              <option value="FCM Push">FCM Push</option>
              <option value="Email">Email</option>
              <option value="SMS">SMS</option>
            </select>
          </div>

          <div>
            <label className="block text-xs font-semibold text-ink mb-1">
              Primary Phone or Email
            </label>
            <input
              type="text"
              required
              value={primaryContact}
              onChange={(e) => setPrimaryContact(e.target.value)}
              className="w-full px-3 py-2.5 rounded-md border border-surface-border text-sm"
            />
          </div>

          <div>
            <label className="block text-xs font-semibold text-ink mb-1">
              Backup Contact
            </label>
            <input
              type="text"
              required
              value={backupContact}
              onChange={(e) => setBackupContact(e.target.value)}
              className="w-full px-3 py-2.5 rounded-md border border-surface-border text-sm"
            />
          </div>

          <div className="flex items-center justify-between pt-2">
            {saved ? (
              <span className="text-xs font-semibold text-semantic-success">
                Contact preferences saved.
              </span>
            ) : (
              <span />
            )}
            <button
              type="submit"
              className="inline-flex items-center gap-2 px-4 py-2.5 rounded-md bg-brand-600 text-white text-sm font-semibold hover:bg-brand-700"
            >
              <Save className="w-4 h-4" />
              Save Preferences
            </button>
          </div>
        </form>
      </div>
    </AppShell>
  );
}
