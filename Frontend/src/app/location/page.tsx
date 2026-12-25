"use client";

import React from "react";
import { Lock, MapPin, Shield } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { LocationSharingCard } from "@/components/LocationSharingCard";
import { StatusBadge } from "@/components/StatusBadge";
import { useSeizureIQ } from "@/context/SeizureIQContext";

export default function LocationPage() {
  const { user, location, consentLinks } = useSeizureIQ();

  const caregiverLink = consentLinks.find(
    (l) => l.targetRole === "caregiver" && l.status === "Active"
  );
  const caregiverAllowed =
    location.sharingEnabled && Boolean(caregiverLink?.permissions.location);

  return (
    <AppShell>
      <div className="space-y-6 max-w-4xl">
        <div>
          <h1 className="text-2xl font-bold text-ink flex items-center gap-2">
            <MapPin className="w-6 h-6 text-brand-600" />
            Patient Location Sharing (C4)
          </h1>
          <p className="text-sm text-ink-muted">
            Consent-based demo location view. Location is off by default until
            explicitly enabled by the patient.
          </p>
        </div>

        {user?.role === "caregiver" ? (
          caregiverAllowed ? (
            <div className="card-surface p-5 space-y-3">
              <div className="flex items-center justify-between">
                <h2 className="font-semibold text-ink">
                  Linked Patient Last-Known Position
                </h2>
                <StatusBadge label="Sharing Active" variant="success" />
              </div>
              <div className="p-4 rounded-md bg-slate-50 border border-slate-200 text-sm space-y-1.5">
                <div className="flex justify-between">
                  <span className="text-ink-muted">Coordinates:</span>
                  <span className="font-mono font-semibold text-ink">
                    {location.latitude}, {location.longitude}
                  </span>
                </div>
                <div className="flex justify-between">
                  <span className="text-ink-muted">Last Updated:</span>
                  <span className="text-ink">{location.timestamp}</span>
                </div>
              </div>
            </div>
          ) : (
            <div className="card-surface p-6 text-center space-y-2">
              <Lock className="w-8 h-8 text-ink-muted mx-auto" />
              <h2 className="font-semibold text-ink">
                Location Sharing Is Off or Revoked
              </h2>
              <p className="text-sm text-ink-muted max-w-md mx-auto">
                No map or last-known position is displayed while patient
                location sharing is turned off or consent is revoked.
              </p>
            </div>
          )
        ) : (
          <LocationSharingCard />
        )}

        <div className="card-surface p-5 space-y-2 text-sm text-ink-muted">
          <h2 className="font-semibold text-ink flex items-center gap-2">
            <Shield className="w-4 h-4 text-brand-600" />
            Privacy & Consent Controls
          </h2>
          <p>
            Location coordinates are only captured when the patient explicitly
            grants browser Geolocation permission and enables location sharing.
          </p>
        </div>
      </div>
    </AppShell>
  );
}
