"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  Activity,
  Bell,
  Brain,
  Clock,
  FileHeart,
  History,
  LayoutDashboard,
  LogOut,
  MapPin,
  Menu,
  Phone,
  ShieldCheck,
  Stethoscope,
  Upload,
  User as UserIcon,
  Users,
  X,
} from "lucide-react";
import { useSeizureIQ } from "@/context/SeizureIQContext";
import type { UserRole } from "@/types";

interface NavItem {
  label: string;
  href: string;
  icon: React.ReactNode;
}

const ROLE_ALLOWED_PREFIXES: Record<UserRole, string[]> = {
  patient: [
    "/dashboard/patient",
    "/eeg/upload",
    "/history",
    "/health-records",
    "/reminders",
    "/sharing",
    "/location",
    "/notifications",
  ],
  doctor: [
    "/dashboard/doctor",
    "/health-records",
    "/notifications",
  ],
  caregiver: [
    "/dashboard/caregiver",
    "/notifications",
    "/contact-preferences",
    "/location",
  ],
};

function getNavForRole(role: UserRole): NavItem[] {
  if (role === "doctor") {
    return [
      { label: "Dashboard", href: "/dashboard/doctor", icon: <LayoutDashboard className="w-5 h-5" /> },
      { label: "My Patients", href: "/dashboard/doctor/patients", icon: <Users className="w-5 h-5" /> },
      { label: "Report Reviews", href: "/health-records", icon: <Stethoscope className="w-5 h-5" /> },
      { label: "Alerts", href: "/notifications", icon: <Bell className="w-5 h-5" /> },
      { label: "Profile", href: "/dashboard/doctor/profile", icon: <UserIcon className="w-5 h-5" /> },
    ];
  }
  if (role === "caregiver") {
    return [
      { label: "Overview", href: "/dashboard/caregiver", icon: <LayoutDashboard className="w-5 h-5" /> },
      { label: "Alert History", href: "/notifications", icon: <Bell className="w-5 h-5" /> },
      { label: "Contact Preferences", href: "/contact-preferences", icon: <Phone className="w-5 h-5" /> },
      { label: "Location", href: "/location", icon: <MapPin className="w-5 h-5" /> },
    ];
  }
  return [
    { label: "Dashboard", href: "/dashboard/patient", icon: <Activity className="w-5 h-5" /> },
    { label: "Upload EEG", href: "/eeg/upload", icon: <Upload className="w-5 h-5" /> },
    { label: "Event History", href: "/history", icon: <History className="w-5 h-5" /> },
    { label: "Health Records", href: "/health-records", icon: <FileHeart className="w-5 h-5" /> },
    { label: "Reminders", href: "/reminders", icon: <Clock className="w-5 h-5" /> },
    { label: "Sharing & Consent", href: "/sharing", icon: <ShieldCheck className="w-5 h-5" /> },
    { label: "Location", href: "/location", icon: <MapPin className="w-5 h-5" /> },
    { label: "Notifications", href: "/notifications", icon: <Bell className="w-5 h-5" /> },
  ];
}

export function AppShell({ children }: { children: React.ReactNode }) {
  const {
    user,
    logout,
    notifications,
    backendOnline,
    refreshBackendHealth,
    doctorProfile,
    doctorProfileLoaded,
  } = useSeizureIQ();
  const pathname = usePathname();
  const router = useRouter();
  const [mobileOpen, setMobileOpen] = useState(false);

  const activeRole: UserRole = user?.role || "patient";
  const navItems = getNavForRole(activeRole);
  const unreadCount = notifications.filter((n) => !n.read).length;

  useEffect(() => {
    if (!user) return;
    const allowed = ROLE_ALLOWED_PREFIXES[user.role];
    const isAllowed = allowed.some((prefix) => pathname.startsWith(prefix));
    if (!isAllowed) {
      router.replace(`/dashboard/${user.role}`);
      return;
    }
    if (
      user.role === "doctor" &&
      doctorProfileLoaded &&
      doctorProfile &&
      !doctorProfile.completed &&
      pathname !== "/dashboard/doctor/profile/complete"
    ) {
      router.replace("/dashboard/doctor/profile/complete");
    }
  }, [user, pathname, router, doctorProfile, doctorProfileLoaded]);

  const handleLogout = () => {
    logout();
    router.push("/login");
  };

  const sidebarContent = (
    <div className="flex flex-col h-full bg-white border-r border-slate-200 w-64">
      <div className="p-5 border-b border-slate-100 flex items-center gap-3">
        <div className="w-9 h-9 rounded-lg bg-brand-600 text-white flex items-center justify-center shadow-sm">
          <Brain className="w-5 h-5" />
        </div>
        <div>
          <span className="font-bold text-ink tracking-tight text-lg">
            SeizureIQ
          </span>
          <p className="text-[11px] text-ink-muted leading-none capitalize">
            {activeRole} Portal
          </p>
        </div>
      </div>

      <nav className="flex-1 overflow-y-auto p-3 space-y-1">
        {navItems.map((item) => {
          const baseHref = item.href.split("#")[0];
          const active = pathname === baseHref;
          return (
            <Link
              key={item.href}
              href={item.href}
              onClick={() => setMobileOpen(false)}
              className={`flex items-center gap-3 px-3 py-2.5 rounded-md text-sm font-medium transition min-h-[44px] ${
                active
                  ? "bg-brand-50 text-brand-600"
                  : "text-ink-muted hover:bg-slate-50 hover:text-ink"
              }`}
            >
              {item.icon}
              <span>{item.label}</span>
              {item.href === "/notifications" && unreadCount > 0 && (
                <span className="ml-auto px-2 py-0.5 text-[11px] rounded-full bg-semantic-danger text-white font-semibold">
                  {unreadCount}
                </span>
              )}
            </Link>
          );
        })}
      </nav>

      <div className="p-4 border-t border-slate-100 space-y-3">
        <button
          onClick={() => void refreshBackendHealth()}
          className="w-full flex items-center justify-between px-3 py-2 rounded-md bg-slate-50 text-xs text-ink-muted hover:bg-slate-100 transition min-h-[44px]"
          title="Click to re-check FastAPI backend"
        >
          <span>FastAPI AI Engine</span>
          <span className="inline-flex items-center gap-1.5 font-medium">
            <span
              className={`w-2 h-2 rounded-full ${
                backendOnline === true
                  ? "bg-semantic-success"
                  : backendOnline === false
                  ? "bg-semantic-warning"
                  : "bg-slate-400"
              }`}
            />
            {backendOnline === true
              ? "Online"
              : backendOnline === false
              ? "Offline"
              : "Checking"}
          </span>
        </button>

        {user ? (
          <div className="flex items-center justify-between gap-2 px-1">
            <div className="min-w-0">
              <p className="text-sm font-semibold text-ink truncate">
                {user.name}
              </p>
              <p className="text-xs text-ink-muted capitalize">{user.role}</p>
            </div>
            <button
              onClick={handleLogout}
              className="p-2.5 rounded-md text-ink-muted hover:text-semantic-danger hover:bg-rose-50 transition min-w-[44px] min-h-[44px] flex items-center justify-center"
              title="Sign out"
              aria-label="Sign out"
            >
              <LogOut className="w-5 h-5" />
            </button>
          </div>
        ) : (
          <Link
            href="/login"
            className="block w-full text-center py-2.5 rounded-md bg-brand-600 text-white text-sm font-medium hover:bg-brand-700 transition"
          >
            Sign In
          </Link>
        )}
      </div>
    </div>
  );

  return (
    <div className="min-h-screen flex bg-surface-bg pb-16 lg:pb-0">
      <aside className="hidden lg:block shrink-0">{sidebarContent}</aside>

      {mobileOpen && (
        <div className="fixed inset-0 z-50 lg:hidden flex">
          <div
            className="fixed inset-0 bg-slate-900/40"
            onClick={() => setMobileOpen(false)}
          />
          <div className="relative z-10 flex">
            {sidebarContent}
            <button
              onClick={() => setMobileOpen(false)}
              className="m-3 p-2.5 h-fit rounded-md bg-white text-ink shadow min-w-[44px] min-h-[44px]"
              aria-label="Close navigation"
            >
              <X className="w-5 h-5" />
            </button>
          </div>
        </div>
      )}

      <div className="flex-1 flex flex-col min-w-0">
        <header className="sticky top-0 z-30 bg-white/95 backdrop-blur border-b border-slate-200 px-4 sm:px-6 py-3 flex items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <button
              onClick={() => setMobileOpen(true)}
              className="lg:hidden p-2.5 rounded-md border border-slate-200 text-ink hover:bg-slate-50 min-w-[44px] min-h-[44px]"
              aria-label="Open navigation"
            >
              <Menu className="w-5 h-5" />
            </button>
            <div className="lg:hidden flex items-center gap-2">
              <Brain className="w-5 h-5 text-brand-600" />
              <span className="font-bold text-ink">SeizureIQ</span>
            </div>
          </div>

          <div className="flex items-center gap-3 ml-auto">
            {activeRole === "patient" && (
              <Link
                href="/eeg/upload"
                className="hidden sm:inline-flex items-center gap-1.5 px-3.5 py-2 rounded-md bg-brand-600 text-white text-xs font-medium hover:bg-brand-700 transition"
              >
                <Upload className="w-4 h-4" />
                Upload EEG
              </Link>
            )}
            <Link
              href="/notifications"
              className="relative p-2.5 rounded-md border border-slate-200 text-ink-muted hover:bg-slate-50 transition min-w-[44px] min-h-[44px] flex items-center justify-center"
              aria-label="Notifications"
            >
              <Bell className="w-5 h-5" />
              {unreadCount > 0 && (
                <span className="absolute -top-1 -right-1 w-4 h-4 rounded-full bg-semantic-danger text-white text-[10px] font-bold flex items-center justify-center">
                  {unreadCount}
                </span>
              )}
            </Link>
          </div>
        </header>

        <main className="flex-1 p-4 sm:p-6 lg:p-8 max-w-7xl w-full mx-auto">
          {children}
        </main>

        <footer className="border-t border-slate-200 bg-white px-6 py-3 text-xs text-ink-muted flex flex-wrap items-center justify-between gap-2">
          <span>
            <strong>Research Prototype:</strong> SeizureIQ does not diagnose,
            predict seizures, or prescribe. Demos use synthetic data only.
          </span>
          <span>Frontend Lead: Asma · SeizureIQ</span>
        </footer>
      </div>

      {/* Mobile Bottom Navigation Bar */}
      <nav
        className="fixed bottom-0 inset-x-0 z-30 lg:hidden bg-white border-t border-slate-200 flex justify-around py-1.5 px-2"
        aria-label="Mobile bottom navigation"
      >
        {navItems.slice(0, 4).map((item) => {
          const baseHref = item.href.split("#")[0];
          const active = pathname === baseHref;
          return (
            <Link
              key={item.href}
              href={item.href}
              className={`flex flex-col items-center justify-center px-2 py-1 rounded-md text-[11px] font-medium min-h-[44px] ${
                active ? "text-brand-600" : "text-ink-muted"
              }`}
            >
              {item.icon}
              <span className="mt-0.5 truncate max-w-[72px]">{item.label}</span>
            </Link>
          );
        })}
      </nav>
    </div>
  );
}
