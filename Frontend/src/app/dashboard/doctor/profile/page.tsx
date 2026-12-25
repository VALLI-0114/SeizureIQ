"use client";

import React, { useState } from "react";
import {
  Building2,
  Calendar,
  CheckCircle2,
  Clock,
  Edit3,
  User as UserIcon,
} from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { DoctorProfileForm } from "@/components/DoctorProfileForm";
import { StatusBadge } from "@/components/StatusBadge";
import { useSeizureIQ } from "@/context/SeizureIQContext";

export default function DoctorProfilePage() {
  const { user, doctorProfile, doctorProfileLoaded, updateDoctorProfile } =
    useSeizureIQ();

  const [editing, setEditing] = useState(false);
  const [updatedBanner, setUpdatedBanner] = useState(false);

  return (
    <AppShell>
      <div className="max-w-3xl space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold text-ink flex items-center gap-2">
              <UserIcon className="w-6 h-6 text-brand-600" />
              Doctor Profile
            </h1>
            <p className="text-sm text-ink-muted">
              Your registration details, hospital affiliation, and schedule
            </p>
          </div>

          {!editing && doctorProfileLoaded && (
            <button
              onClick={() => {
                setUpdatedBanner(false);
                setEditing(true);
              }}
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-md bg-brand-600 text-white text-sm font-semibold hover:bg-brand-700 transition"
            >
              <Edit3 className="w-4 h-4" />
              Edit profile
            </button>
          )}
        </div>

        {updatedBanner && (
          <div className="flex items-center gap-2 rounded-xl bg-emerald-50 border border-emerald-200 px-4 py-3 text-sm font-medium text-semantic-success">
            <CheckCircle2 className="w-4 h-4 shrink-0" />
            <span>Profile updated</span>
          </div>
        )}

        {/* Registration Details */}
        <div className="card-surface p-5 space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="font-semibold text-ink">Registration Details</h2>
            <StatusBadge label="Doctor" variant="info" />
          </div>
          <div className="grid sm:grid-cols-2 gap-4 text-sm">
            <div className="p-3 rounded-lg bg-slate-50 border border-slate-200/70">
              <p className="text-xs text-ink-muted">Full Name</p>
              <p className="font-semibold text-ink mt-0.5">
                {user?.name || "—"}
              </p>
            </div>
            <div className="p-3 rounded-lg bg-slate-50 border border-slate-200/70">
              <p className="text-xs text-ink-muted">Email Address</p>
              <p className="font-semibold text-ink mt-0.5">
                {user?.email || "—"}
              </p>
            </div>
            <div className="p-3 rounded-lg bg-slate-50 border border-slate-200/70">
              <p className="text-xs text-ink-muted">Phone Number</p>
              <p className="font-semibold text-ink mt-0.5">
                {user?.phone || "Not provided"}
              </p>
            </div>
            <div className="p-3 rounded-lg bg-slate-50 border border-slate-200/70">
              <p className="text-xs text-ink-muted">Doctor ID</p>
              <p className="font-mono text-xs font-semibold text-ink mt-1">
                {user?.id || "—"}
              </p>
            </div>
          </div>
        </div>

        {/* Hospital & Schedule Details OR Edit Form */}
        <div className="card-surface p-5 space-y-4">
          <h2 className="font-semibold text-ink flex items-center gap-2">
            <Building2 className="w-4 h-4 text-brand-600" />
            Hospital & Availability
          </h2>

          {!doctorProfileLoaded ? (
            <div className="space-y-3 animate-pulse">
              <div className="h-5 bg-slate-200 rounded w-1/3" />
              <div className="h-10 bg-slate-100 rounded" />
            </div>
          ) : editing ? (
            <DoctorProfileForm
              initialHospitalName={doctorProfile?.hospital_name || ""}
              initialDays={doctorProfile?.days_available || []}
              initialTimings={doctorProfile?.timings || {}}
              submitLabel="Save changes"
              onCancel={() => setEditing(false)}
              onSubmit={async (payload) => {
                await updateDoctorProfile(payload);
                setEditing(false);
                setUpdatedBanner(true);
              }}
            />
          ) : (
            <div className="space-y-4">
              <div className="p-3.5 rounded-lg bg-slate-50 border border-slate-200/70">
                <p className="text-xs text-ink-muted">Hospital Name</p>
                <p className="text-sm font-semibold text-ink mt-0.5">
                  {doctorProfile?.hospital_name || "Not set"}
                </p>
              </div>

              <div className="space-y-2">
                <p className="text-xs font-semibold text-ink flex items-center gap-1.5">
                  <Calendar className="w-4 h-4 text-brand-600" />
                  Days & Hospital Timings
                </p>
                {!doctorProfile?.days_available?.length ? (
                  <p className="text-sm text-ink-muted">
                    No availability days configured.
                  </p>
                ) : (
                  <div className="grid sm:grid-cols-2 gap-2.5">
                    {doctorProfile.days_available.map((day) => {
                      const t = doctorProfile.timings[day];
                      return (
                        <div
                          key={day}
                          className="flex items-center justify-between p-3 rounded-lg bg-slate-50 border border-slate-200/80 text-sm"
                        >
                          <span className="font-semibold text-ink">{day}</span>
                          <span className="inline-flex items-center gap-1.5 font-mono text-xs text-ink-muted">
                            <Clock className="w-3.5 h-3.5 text-brand-600" />
                            {t ? `${t.start} – ${t.end}` : "—"}
                          </span>
                        </div>
                      );
                    })}
                  </div>
                )}
              </div>
            </div>
          )}
        </div>
      </div>
    </AppShell>
  );
}
