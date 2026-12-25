"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Brain, Lock, Mail, UserCheck } from "lucide-react";
import { useSeizureIQ } from "@/context/SeizureIQContext";
import type { UserRole } from "@/types";

export default function LoginPage() {
  const { login, loginDemo } = useSeizureIQ();
  const router = useRouter();

  const [email, setEmail] = useState("aarav.patient@seizureiq.org");
  const [password, setPassword] = useState("demo1234");
  const [role, setRole] = useState<UserRole>("patient");

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    login(email, role);
    router.push(`/dashboard/${role}`);
  };

  const handleDemo = (demoRole: UserRole) => {
    loginDemo(demoRole);
    router.push(`/dashboard/${demoRole}`);
  };

  return (
    <div className="min-h-screen flex items-center justify-center bg-slate-50 px-4 py-10">
      <div className="w-full max-w-md card-surface p-8 space-y-6">
        <div className="text-center space-y-2">
          <Link href="/" className="inline-flex items-center gap-2">
            <div className="w-10 h-10 rounded-xl bg-brand-600 text-white flex items-center justify-center">
              <Brain className="w-6 h-6" />
            </div>
            <span className="font-bold text-2xl text-slate-900">SeizureIQ</span>
          </Link>
          <p className="text-sm text-slate-500">
            Sign in to your Patient, Caregiver, or Doctor portal
          </p>
        </div>

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1.5">
              Account Role
            </label>
            <div className="grid grid-cols-3 gap-2">
              {(["patient", "caregiver", "doctor"] as UserRole[]).map((r) => (
                <button
                  key={r}
                  type="button"
                  onClick={() => setRole(r)}
                  className={`py-2 rounded-xl text-xs font-semibold capitalize border transition ${
                    role === r
                      ? "bg-brand-600 text-white border-brand-600"
                      : "bg-white text-slate-600 border-slate-200 hover:bg-slate-50"
                  }`}
                >
                  {r}
                </button>
              ))}
            </div>
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">
              Email Address
            </label>
            <div className="relative">
              <Mail className="w-4 h-4 text-slate-400 absolute left-3 top-3" />
              <input
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className="w-full pl-9 pr-3 py-2.5 rounded-xl border border-slate-200 text-sm focus:outline-none focus:ring-2 focus:ring-brand-500"
                placeholder="you@seizureiq.org"
              />
            </div>
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">
              Password
            </label>
            <div className="relative">
              <Lock className="w-4 h-4 text-slate-400 absolute left-3 top-3" />
              <input
                type="password"
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className="w-full pl-9 pr-3 py-2.5 rounded-xl border border-slate-200 text-sm focus:outline-none focus:ring-2 focus:ring-brand-500"
                placeholder="••••••••"
              />
            </div>
          </div>

          <button
            type="submit"
            className="w-full py-2.5 rounded-xl bg-brand-600 text-white font-semibold text-sm hover:bg-brand-700 transition"
          >
            Sign In
          </button>
        </form>

        <div className="pt-2 border-t border-slate-100 space-y-2.5">
          <p className="text-xs text-center text-slate-500 font-medium">
            Quick Demo Access
          </p>
          <div className="grid grid-cols-3 gap-2">
            <button
              onClick={() => handleDemo("patient")}
              className="flex items-center justify-center gap-1 py-2 px-2 rounded-xl border border-slate-200 text-xs font-medium text-slate-700 hover:bg-slate-50"
            >
              <UserCheck className="w-3.5 h-3.5 text-brand-600" />
              Patient
            </button>
            <button
              onClick={() => handleDemo("caregiver")}
              className="flex items-center justify-center gap-1 py-2 px-2 rounded-xl border border-slate-200 text-xs font-medium text-slate-700 hover:bg-slate-50"
            >
              <UserCheck className="w-3.5 h-3.5 text-emerald-600" />
              Caregiver
            </button>
            <button
              onClick={() => handleDemo("doctor")}
              className="flex items-center justify-center gap-1 py-2 px-2 rounded-xl border border-slate-200 text-xs font-medium text-slate-700 hover:bg-slate-50"
            >
              <UserCheck className="w-3.5 h-3.5 text-amber-600" />
              Doctor
            </button>
          </div>
        </div>

        <p className="text-center text-xs text-slate-500">
          Don&apos;t have an account?{" "}
          <Link href="/register" className="text-brand-600 font-semibold hover:underline">
            Register here
          </Link>
        </p>
      </div>
    </div>
  );
}
