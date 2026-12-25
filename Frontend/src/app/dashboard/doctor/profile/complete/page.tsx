"use client";

import React, { useEffect } from "react";
import { useRouter } from "next/navigation";
import { Stethoscope } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { DoctorProfileForm } from "@/components/DoctorProfileForm";
import { useSeizureIQ } from "@/context/SeizureIQContext";

export default function CompleteDoctorProfilePage() {
  const { user, doctorProfile, doctorProfileLoaded, updateDoctorProfile } =
    useSeizureIQ();
  const router = useRouter();

  useEffect(() => {
    if (doctorProfileLoaded && doctorProfile?.completed) {
      router.replace("/dashboard/doctor");
    }
  }, [doctorProfile, doctorProfileLoaded, router]);

  return (
    <AppShell>
      <div className="max-w-2xl mx-auto space-y-6">
        <div className="space-y-1">
          <div className="inline-flex items-center gap-2 text-brand-600 text-xs font-semibold uppercase tracking-wider">
            <Stethoscope className="w-4 h-4" />
            Doctor Onboarding
          </div>
          <h1 className="text-2xl font-bold text-ink">
            Complete your profile
          </h1>
          <p className="text-sm text-ink-muted">
            Welcome, {user?.name || "Doctor"}. Add your hospital and
            availability before accessing your clinical dashboard.
          </p>
        </div>

        <div className="card-surface p-6">
          {!doctorProfileLoaded ? (
            <div className="space-y-3 animate-pulse">
              <div className="h-5 bg-slate-200 rounded w-1/3" />
              <div className="h-10 bg-slate-100 rounded" />
              <div className="h-10 bg-slate-100 rounded" />
            </div>
          ) : (
            <DoctorProfileForm
              initialHospitalName={doctorProfile?.hospital_name || ""}
              initialDays={doctorProfile?.days_available || []}
              initialTimings={doctorProfile?.timings || {}}
              submitLabel="Save and continue"
              onSubmit={async (payload) => {
                await updateDoctorProfile(payload);
                router.push("/dashboard/doctor");
              }}
            />
          )}
        </div>
      </div>
    </AppShell>
  );
}
