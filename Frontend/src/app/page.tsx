"use client";

import React from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  Activity,
  ArrowRight,
  Bell,
  Brain,
  FileHeart,
  MapPin,
  ShieldAlert,
  Stethoscope,
  Upload,
  Users,
} from "lucide-react";
import { useSeizureIQ } from "@/context/SeizureIQContext";

export default function HomePage() {
  const { loginDemo } = useSeizureIQ();
  const router = useRouter();

  const handleQuickEnter = (role: "patient" | "caregiver" | "doctor") => {
    loginDemo(role);
    router.push(`/dashboard/${role}`);
  };

  return (
    <div className="min-h-screen bg-gradient-to-b from-slate-50 via-white to-brand-50/40">
      <header className="max-w-7xl mx-auto px-6 py-5 flex items-center justify-between">
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-xl bg-brand-600 text-white flex items-center justify-center shadow-sm">
            <Brain className="w-6 h-6" />
          </div>
          <div>
            <h1 className="font-bold text-xl text-slate-900">SeizureIQ</h1>
            <p className="text-xs text-slate-500">
              AI-Based Epileptic Seizure Detection & Monitoring
            </p>
          </div>
        </div>
        <div className="flex items-center gap-3">
          <Link
            href="/login"
            className="px-4 py-2 rounded-xl text-sm font-medium text-slate-700 hover:bg-slate-100 transition"
          >
            Sign In
          </Link>
          <Link
            href="/register"
            className="px-4 py-2 rounded-xl text-sm font-medium bg-brand-600 text-white hover:bg-brand-700 transition shadow-sm"
          >
            Register
          </Link>
        </div>
      </header>

      <main className="max-w-7xl mx-auto px-6 py-12 space-y-16">
        <section className="text-center max-w-3xl mx-auto space-y-6">
          <span className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-brand-50 border border-brand-200 text-brand-700 text-xs font-semibold">
            18-Channel EEG · CNN-LSTM Inference · Caregiver & Clinical Dashboards
          </span>
          <h2 className="text-4xl sm:text-5xl font-extrabold text-slate-900 tracking-tight leading-tight">
            Intelligent Seizure Monitoring for Patients, Caregivers & Doctors
          </h2>
          <p className="text-base sm:text-lg text-slate-600">
            Analyze 256 Hz EEG windows with our FastAPI deep-learning engine,
            track seizure history and medication adherence, share live GPS
            location with permission, and receive Firebase Web Push alerts.
          </p>

          <div className="flex flex-wrap items-center justify-center gap-3 pt-2">
            <button
              onClick={() => handleQuickEnter("patient")}
              className="inline-flex items-center gap-2 px-5 py-3 rounded-xl bg-brand-600 text-white font-semibold hover:bg-brand-700 transition shadow-sm"
            >
              <Activity className="w-4 h-4" />
              Patient Dashboard
              <ArrowRight className="w-4 h-4" />
            </button>
            <button
              onClick={() => handleQuickEnter("caregiver")}
              className="inline-flex items-center gap-2 px-5 py-3 rounded-xl bg-white border border-slate-200 text-slate-800 font-semibold hover:bg-slate-50 transition"
            >
              <Users className="w-4 h-4 text-brand-600" />
              Caregiver Dashboard
            </button>
            <button
              onClick={() => handleQuickEnter("doctor")}
              className="inline-flex items-center gap-2 px-5 py-3 rounded-xl bg-white border border-slate-200 text-slate-800 font-semibold hover:bg-slate-50 transition"
            >
              <Stethoscope className="w-4 h-4 text-brand-600" />
              Doctor Dashboard
            </button>
          </div>
        </section>

        <section className="grid sm:grid-cols-2 lg:grid-cols-4 gap-5">
          <div className="card-surface p-6">
            <div className="w-10 h-10 rounded-xl bg-brand-50 text-brand-600 flex items-center justify-center mb-4">
              <Upload className="w-5 h-5" />
            </div>
            <h3 className="font-semibold text-slate-900">
              EEG Upload & AI Analysis
            </h3>
            <p className="mt-1.5 text-sm text-slate-600">
              Upload 18×1280 EEG windows or run sample waveforms directly against
              the FastAPI CNNLSTM model.
            </p>
          </div>

          <div className="card-surface p-6">
            <div className="w-10 h-10 rounded-xl bg-emerald-50 text-emerald-600 flex items-center justify-center mb-4">
              <FileHeart className="w-5 h-5" />
            </div>
            <h3 className="font-semibold text-slate-900">
              Seizure History & Records
            </h3>
            <p className="mt-1.5 text-sm text-slate-600">
              Log seizure events, triggers, pre-ictal symptoms, and maintain
              structured health records.
            </p>
          </div>

          <div className="card-surface p-6">
            <div className="w-10 h-10 rounded-xl bg-amber-50 text-amber-600 flex items-center justify-center mb-4">
              <Bell className="w-5 h-5" />
            </div>
            <h3 className="font-semibold text-slate-900">
              Firebase Web Push & FCM
            </h3>
            <p className="mt-1.5 text-sm text-slate-600">
              Register browser FCM tokens, manage push permissions, and inspect
              real-time alert history.
            </p>
          </div>

          <div className="card-surface p-6">
            <div className="w-10 h-10 rounded-xl bg-rose-50 text-rose-600 flex items-center justify-center mb-4">
              <MapPin className="w-5 h-5" />
            </div>
            <h3 className="font-semibold text-slate-900">
              Permissioned Location Sharing
            </h3>
            <p className="mt-1.5 text-sm text-slate-600">
              Share live GPS coordinates with caregivers and broadcast SOS
              alerts when needed.
            </p>
          </div>
        </section>

        <div className="rounded-2xl bg-amber-50 border border-amber-200 p-4 flex items-start gap-3 text-sm text-amber-900">
          <ShieldAlert className="w-5 h-5 shrink-0 mt-0.5 text-amber-600" />
          <p>
            <strong>Research Disclaimer:</strong> SeizureIQ is an academic
            research prototype, not a clinically validated diagnostic or medical
            device. It must not be used to make medical decisions.
          </p>
        </div>
      </main>
    </div>
  );
}
