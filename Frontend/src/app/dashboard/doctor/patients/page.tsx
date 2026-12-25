"use client";

import React, { useMemo, useState } from "react";
import {
  Activity,
  AlertCircle,
  ArrowLeft,
  Calendar,
  CheckCircle2,
  ClipboardList,
  Download,
  Edit3,
  Eye,
  FileText,
  History,
  Info,
  Lock,
  MessageSquarePlus,
  Plus,
  Search,
  ShieldAlert,
  Trash2,
  Users,
} from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { StatusBadge } from "@/components/StatusBadge";
import { useSeizureIQ } from "@/context/SeizureIQContext";
import {
  fetchFollowUpReminders,
  upsertFollowUpReminder,
  type FollowUpReminderRecord,
} from "@/lib/api";
import {
  INITIAL_DOCTOR_PATIENTS,
  type DoctorPatientDetail,
  type DoctorSuggestion,
  type RiskLevel,
  type SuggestionCategory,
} from "@/lib/doctorPatientsData";

type DetailTab =
  | "overview"
  | "checkups"
  | "suggestions"
  | "eeg"
  | "events"
  | "reports";

type ViewStateMode = "ready" | "loading" | "error" | "empty" | "revoked";

const RISK_ORDER: Record<RiskLevel, number> = { High: 3, Moderate: 2, Low: 1 };

function riskVariant(level: RiskLevel): "danger" | "warning" | "success" {
  if (level === "High") return "danger";
  if (level === "Moderate") return "warning";
  return "success";
}

export default function DoctorMyPatientsPage() {
  const { user, doctorProfile } = useSeizureIQ();
  const doctorName = user?.name || "Dr. Kavya Nair";
  const hospitalName =
    doctorProfile?.hospital_name || "NeuroCare Clinical Research Center";
  const firstDay = doctorProfile?.days_available?.[0];
  const hospitalTiming =
    firstDay && doctorProfile?.timings?.[firstDay]
      ? `${doctorProfile.timings[firstDay].start} – ${doctorProfile.timings[firstDay].end}`
      : "09:00 – 13:00";

  const [followUpMap, setFollowUpMap] = useState<
    Record<string, FollowUpReminderRecord>
  >({});

  React.useEffect(() => {
    void fetchFollowUpReminders()
      .then((res) => {
        const next: Record<string, FollowUpReminderRecord> = {};
        for (const r of res.reminders) {
          next[r.patient_id] = r;
        }
        setFollowUpMap(next);
      })
      .catch(() => {});
  }, []);

  const [patients, setPatients] = useState<DoctorPatientDetail[]>(
    INITIAL_DOCTOR_PATIENTS
  );
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [activeTab, setActiveTab] = useState<DetailTab>("overview");
  const [viewState, setViewState] = useState<ViewStateMode>("ready");

  // Search, filter, sort
  const [searchQuery, setSearchQuery] = useState("");
  const [riskFilter, setRiskFilter] = useState<"All" | RiskLevel>("All");
  const [sortBy, setSortBy] = useState<
    "checkup-desc" | "checkup-asc" | "risk-desc" | "risk-asc"
  >("checkup-desc");

  // Add Check-up form state
  const [showCheckupForm, setShowCheckupForm] = useState(false);
  const [chkDate, setChkDate] = useState("2026-12-25");
  const [chkSymptoms, setChkSymptoms] = useState("");
  const [chkObservations, setChkObservations] = useState("");
  const [chkFollowUp, setChkFollowUp] = useState("2027-01-10");

  // Add / Edit Suggestion form state
  const [showSuggestionForm, setShowSuggestionForm] = useState(false);
  const [editingSuggestionId, setEditingSuggestionId] = useState<string | null>(
    null
  );
  const [sugCategory, setSugCategory] =
    useState<SuggestionCategory>("follow-up");
  const [sugText, setSugText] = useState("");
  const [sugShare, setSugShare] = useState(false); // off by default
  const [confirmDeleteSugId, setConfirmDeleteSugId] = useState<string | null>(
    null
  );

  // Report preview modal/panel
  const [previewReportId, setPreviewReportId] = useState<string | null>(null);

  const selectedPatient = useMemo(
    () => patients.find((p) => p.id === selectedId) || null,
    [patients, selectedId]
  );

  const visiblePatients = useMemo(() => {
    const consented = patients.filter((p) => p.accessGranted);
    const filtered = consented.filter((p) => {
      const q = searchQuery.trim().toLowerCase();
      const matchesSearch =
        !q ||
        p.name.toLowerCase().includes(q) ||
        p.id.toLowerCase().includes(q);
      const matchesRisk = riskFilter === "All" || p.riskLevel === riskFilter;
      return matchesSearch && matchesRisk;
    });

    return [...filtered].sort((a, b) => {
      if (sortBy === "checkup-desc") {
        return b.lastCheckupDate.localeCompare(a.lastCheckupDate);
      }
      if (sortBy === "checkup-asc") {
        return a.lastCheckupDate.localeCompare(b.lastCheckupDate);
      }
      if (sortBy === "risk-desc") {
        return RISK_ORDER[b.riskLevel] - RISK_ORDER[a.riskLevel];
      }
      return RISK_ORDER[a.riskLevel] - RISK_ORDER[b.riskLevel];
    });
  }, [patients, searchQuery, riskFilter, sortBy]);

  const handleSelectPatient = (id: string) => {
    setSelectedId(id);
    setActiveTab("overview");
    setShowCheckupForm(false);
    setShowSuggestionForm(false);
    setEditingSuggestionId(null);
    setConfirmDeleteSugId(null);
    setPreviewReportId(null);
  };

  const handleAddCheckup = (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedPatient || !chkSymptoms.trim() || !chkObservations.trim()) {
      return;
    }
    const newCheckup = {
      id: `chk-${Date.now().toString(36)}`,
      date: chkDate,
      doctorName,
      symptomsReported: chkSymptoms.trim(),
      observations: chkObservations.trim(),
      followUpDate: chkFollowUp,
    };

    setPatients((prev) =>
      prev.map((p) =>
        p.id === selectedPatient.id
          ? {
              ...p,
              lastCheckupDate: chkDate,
              nextFollowUpDate: chkFollowUp || p.nextFollowUpDate,
              checkups: [newCheckup, ...p.checkups],
            }
          : p
      )
    );
    setChkSymptoms("");
    setChkObservations("");
    setShowCheckupForm(false);

    if (chkFollowUp) {
      void upsertFollowUpReminder(selectedPatient.id, {
        patient_id: selectedPatient.id,
        patient_name: selectedPatient.name,
        follow_up_date: chkFollowUp,
        doctor_name: doctorName,
        hospital_name: hospitalName,
        timing: hospitalTiming,
        caregiver_id: selectedPatient.caregiverConsentShared ? "cg-001" : undefined,
        caregiver_name: selectedPatient.caregiverContact?.name,
        caregiver_active_consent: selectedPatient.caregiverConsentShared,
      })
        .then((rec) => {
          setFollowUpMap((prev) => ({ ...prev, [selectedPatient.id]: rec }));
        })
        .catch(() => {});
    }
  };

  const handleUpdateFollowUpDate = async (
    patient: DoctorPatientDetail,
    newDate: string | null
  ) => {
    setPatients((prev) =>
      prev.map((p) =>
        p.id === patient.id
          ? { ...p, nextFollowUpDate: newDate || "Cancelled" }
          : p
      )
    );
    try {
      const rec = await upsertFollowUpReminder(patient.id, {
        patient_id: patient.id,
        patient_name: patient.name,
        follow_up_date: newDate,
        doctor_name: doctorName,
        hospital_name: hospitalName,
        timing: hospitalTiming,
        caregiver_id: patient.caregiverConsentShared ? "cg-001" : undefined,
        caregiver_name: patient.caregiverContact?.name,
        caregiver_active_consent: patient.caregiverConsentShared,
      });
      setFollowUpMap((prev) => ({ ...prev, [patient.id]: rec }));
    } catch {
      // ignore if backend offline
    }
  };

  const openNewSuggestionForm = () => {
    setEditingSuggestionId(null);
    setSugCategory("follow-up");
    setSugText("");
    setSugShare(false);
    setShowSuggestionForm(true);
  };

  const openEditSuggestionForm = (sug: DoctorSuggestion) => {
    setEditingSuggestionId(sug.id);
    setSugCategory(sug.category);
    setSugText(sug.text);
    setSugShare(sug.sharedWithPatient);
    setShowSuggestionForm(true);
  };

  const handleSaveSuggestion = (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedPatient || !sugText.trim()) return;

    if (editingSuggestionId) {
      setPatients((prev) =>
        prev.map((p) =>
          p.id === selectedPatient.id
            ? {
                ...p,
                suggestions: p.suggestions.map((s) =>
                  s.id === editingSuggestionId
                    ? {
                        ...s,
                        category: sugCategory,
                        text: sugText.trim(),
                        sharedWithPatient: sugShare,
                      }
                    : s
                ),
              }
            : p
        )
      );
    } else {
      const created: DoctorSuggestion = {
        id: `sug-${Date.now().toString(36)}`,
        date: new Date().toISOString().slice(0, 10),
        category: sugCategory,
        text: sugText.trim(),
        author: doctorName,
        sharedWithPatient: sugShare,
      };
      setPatients((prev) =>
        prev.map((p) =>
          p.id === selectedPatient.id
            ? { ...p, suggestions: [created, ...p.suggestions] }
            : p
        )
      );
    }

    setSugText("");
    setSugShare(false);
    setEditingSuggestionId(null);
    setShowSuggestionForm(false);
  };

  const handleDeleteSuggestion = (sugId: string) => {
    if (!selectedPatient) return;
    setPatients((prev) =>
      prev.map((p) =>
        p.id === selectedPatient.id
          ? {
              ...p,
              suggestions: p.suggestions.filter((s) => s.id !== sugId),
            }
          : p
      )
    );
    setConfirmDeleteSugId(null);
  };

  const handleMarkReportReviewed = (reportId: string) => {
    if (!selectedPatient) return;
    setPatients((prev) =>
      prev.map((p) =>
        p.id === selectedPatient.id
          ? {
              ...p,
              reports: p.reports.map((r) =>
                r.id === reportId ? { ...r, reviewed: true } : r
              ),
            }
          : p
      )
    );
  };

  const handleDownloadReport = (
    patient: DoctorPatientDetail,
    report: DoctorPatientDetail["reports"][number]
  ) => {
    const content = [
      `SeizureIQ Clinical Prototype Report (Research Output — Not a Diagnosis)`,
      `Patient: ${patient.name} (${patient.id}, ${patient.age}y, ${patient.gender})`,
      `Diagnosis: ${patient.diagnosis}`,
      `Report: ${report.title}`,
      `Period: ${report.period}`,
      `Generated: ${report.generatedDate}`,
      `Reviewed: ${report.reviewed ? "Yes" : "Pending"}`,
      ``,
      `Summary:`,
      report.summary,
    ].join("\n");
    const blob = new Blob([content], { type: "text/plain;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${patient.id}_${report.id}.txt`;
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <AppShell>
      <div className="space-y-6">
        {/* Top Header + State Preview Controls */}
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold text-ink flex items-center gap-2">
              <Users className="w-6 h-6 text-brand-600" />
              My Patients
            </h1>
            <p className="text-sm text-ink-muted">
              Patients who have granted access to {doctorName}
            </p>
          </div>

          <div className="flex items-center gap-2 text-xs">
            <span className="text-ink-muted font-medium">View state:</span>
            <select
              aria-label="Preview UI state"
              value={viewState}
              onChange={(e) => setViewState(e.target.value as ViewStateMode)}
              className="px-2.5 py-1.5 rounded-md border border-slate-200 bg-white text-ink text-xs"
            >
              <option value="ready">Active Data</option>
              <option value="loading">Loading</option>
              <option value="empty">Empty (No patients yet)</option>
              <option value="error">Error</option>
              <option value="revoked">Access Revoked</option>
            </select>
          </div>
        </div>

        {/* Research Output Notice */}
        <div className="rounded-xl bg-brand-50 border border-brand-200 px-4 py-2.5 flex items-center gap-2.5 text-xs text-brand-800">
          <Info className="w-4 h-4 shrink-0 text-brand-600" />
          <span>
            <strong>Research Output Notice:</strong> EEG seizure probability and
            risk levels are model-generated research outputs, not a clinical
            diagnosis.
          </span>
        </div>

        {/* Non-ready states */}
        {viewState === "loading" && (
          <div className="card-surface p-6 space-y-4 animate-pulse">
            <div className="h-5 bg-slate-200 rounded w-1/3" />
            <div className="h-12 bg-slate-100 rounded" />
            <div className="h-12 bg-slate-100 rounded" />
            <div className="h-12 bg-slate-100 rounded" />
          </div>
        )}

        {viewState === "error" && (
          <div className="card-surface p-6 border-rose-200 bg-rose-50/50 flex flex-wrap items-center justify-between gap-4">
            <div className="flex items-start gap-3">
              <AlertCircle className="w-5 h-5 text-semantic-danger shrink-0 mt-0.5" />
              <div>
                <h2 className="font-semibold text-ink text-sm">
                  Unable to load patient records
                </h2>
                <p className="text-xs text-ink-muted mt-0.5">
                  Data failed to load from the clinical service. Please retry.
                </p>
              </div>
            </div>
            <button
              onClick={() => setViewState("ready")}
              className="px-4 py-2 rounded-md bg-brand-600 text-white text-xs font-semibold hover:bg-brand-700"
            >
              Retry
            </button>
          </div>
        )}

        {viewState === "revoked" && (
          <div className="card-surface p-8 text-center space-y-2">
            <Lock className="w-8 h-8 text-semantic-danger mx-auto" />
            <h2 className="font-semibold text-ink">Access revoked</h2>
            <p className="text-sm text-ink-muted max-w-md mx-auto">
              This patient has revoked doctor access. Cached clinical data is
              cleared and records are no longer visible.
            </p>
          </div>
        )}

        {viewState === "empty" && (
          <div className="card-surface p-8 text-center space-y-2">
            <Users className="w-8 h-8 text-ink-muted mx-auto" />
            <h2 className="font-semibold text-ink">No patients yet</h2>
            <p className="text-sm text-ink-muted max-w-md mx-auto">
              Patients appear here once they send and confirm an access link
              with your account.
            </p>
          </div>
        )}

        {/* READY STATE: Either Patient List OR Patient Details */}
        {viewState === "ready" && !selectedPatient && (
          <div className="card-surface p-5 space-y-4">
            {/* Search, Filter & Sort Controls */}
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="relative flex-1 min-w-[220px] max-w-sm">
                <Search className="w-4 h-4 text-ink-muted absolute left-3 top-2.5" />
                <input
                  type="text"
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  placeholder="Search by patient name or ID..."
                  className="w-full pl-9 pr-3 py-2 rounded-md border border-slate-200 text-sm focus:outline-none focus:ring-2 focus:ring-brand-600"
                />
              </div>

              <div className="flex flex-wrap items-center gap-2">
                <select
                  aria-label="Filter by risk level"
                  value={riskFilter}
                  onChange={(e) =>
                    setRiskFilter(e.target.value as "All" | RiskLevel)
                  }
                  className="px-3 py-2 rounded-md border border-slate-200 bg-white text-xs font-medium text-ink"
                >
                  <option value="All">All Risk Levels</option>
                  <option value="High">High Risk</option>
                  <option value="Moderate">Moderate Risk</option>
                  <option value="Low">Low Risk</option>
                </select>

                <select
                  aria-label="Sort patients"
                  value={sortBy}
                  onChange={(e) =>
                    setSortBy(
                      e.target.value as
                        | "checkup-desc"
                        | "checkup-asc"
                        | "risk-desc"
                        | "risk-asc"
                    )
                  }
                  className="px-3 py-2 rounded-md border border-slate-200 bg-white text-xs font-medium text-ink"
                >
                  <option value="checkup-desc">Last Check-up (Newest)</option>
                  <option value="checkup-asc">Last Check-up (Oldest)</option>
                  <option value="risk-desc">Risk Level (High → Low)</option>
                  <option value="risk-asc">Risk Level (Low → High)</option>
                </select>
              </div>
            </div>

            {visiblePatients.length === 0 ? (
              <div className="py-10 text-center text-sm text-ink-muted">
                No patients match your current search or filter.
              </div>
            ) : (
              <>
                {/* Desktop Table */}
                <div className="hidden md:block overflow-x-auto">
                  <table className="w-full text-sm text-left">
                    <thead className="text-xs uppercase text-ink-muted border-b border-slate-200">
                      <tr>
                        <th className="py-2.5 pr-4">Name & Age</th>
                        <th className="py-2.5 pr-4">Patient ID</th>
                        <th className="py-2.5 pr-4">Diagnosis</th>
                        <th className="py-2.5 pr-4">Risk Level*</th>
                        <th className="py-2.5 pr-4">Last EEG Prob*</th>
                        <th className="py-2.5 pr-4">Last Check-up</th>
                        <th className="py-2.5 pr-4">Next Follow-up</th>
                        <th className="py-2.5 text-right">Action</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {visiblePatients.map((p) => (
                        <tr
                          key={p.id}
                          onClick={() => handleSelectPatient(p.id)}
                          className="hover:bg-slate-50/80 cursor-pointer transition"
                        >
                          <td className="py-3 pr-4 font-semibold text-ink">
                            {p.name}{" "}
                            <span className="text-xs font-normal text-ink-muted">
                              ({p.age}y)
                            </span>
                          </td>
                          <td className="py-3 pr-4 font-mono text-xs text-ink-muted">
                            {p.id}
                          </td>
                          <td className="py-3 pr-4 text-ink-muted">
                            {p.diagnosis}
                          </td>
                          <td className="py-3 pr-4">
                            <StatusBadge
                              label={p.riskLevel}
                              variant={riskVariant(p.riskLevel)}
                            />
                          </td>
                          <td className="py-3 pr-4 font-mono text-ink">
                            {(p.lastEegProbability * 100).toFixed(1)}%
                          </td>
                          <td className="py-3 pr-4 text-ink-muted">
                            {p.lastCheckupDate}
                          </td>
                          <td className="py-3 pr-4 text-ink-muted">
                            {p.nextFollowUpDate}
                          </td>
                          <td className="py-3 text-right">
                            <button
                              type="button"
                              onClick={(e) => {
                                e.stopPropagation();
                                handleSelectPatient(p.id);
                              }}
                              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md bg-brand-600 text-white text-xs font-semibold hover:bg-brand-700"
                            >
                              <Eye className="w-3.5 h-3.5" />
                              View
                            </button>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>

                {/* Mobile Cards */}
                <div className="md:hidden space-y-3">
                  {visiblePatients.map((p) => (
                    <div
                      key={p.id}
                      onClick={() => handleSelectPatient(p.id)}
                      className="p-4 rounded-xl border border-slate-200 bg-slate-50/50 space-y-2.5 cursor-pointer"
                    >
                      <div className="flex items-start justify-between gap-2">
                        <div>
                          <p className="font-semibold text-ink">
                            {p.name}{" "}
                            <span className="text-xs font-normal text-ink-muted">
                              ({p.age}y) · {p.id}
                            </span>
                          </p>
                          <p className="text-xs text-ink-muted">{p.diagnosis}</p>
                        </div>
                        <StatusBadge
                          label={p.riskLevel}
                          variant={riskVariant(p.riskLevel)}
                        />
                      </div>
                      <div className="grid grid-cols-2 gap-2 text-xs text-ink-muted">
                        <span>
                          Last EEG:{" "}
                          <strong className="font-mono text-ink">
                            {(p.lastEegProbability * 100).toFixed(1)}%
                          </strong>
                        </span>
                        <span>Last Check-up: {p.lastCheckupDate}</span>
                        <span>Next Follow-up: {p.nextFollowUpDate}</span>
                      </div>
                      <button
                        type="button"
                        onClick={(e) => {
                          e.stopPropagation();
                          handleSelectPatient(p.id);
                        }}
                        className="w-full py-2 rounded-md bg-brand-600 text-white text-xs font-semibold"
                      >
                        View Patient Details
                      </button>
                    </div>
                  ))}
                </div>

                <p className="text-[11px] text-ink-muted">
                  *Research output only, not a diagnosis.
                </p>
              </>
            )}
          </div>
        )}

        {/* PATIENT DETAILS VIEW */}
        {viewState === "ready" && selectedPatient && (
          <div className="space-y-5">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <button
                onClick={() => setSelectedId(null)}
                className="inline-flex items-center gap-1.5 px-3 py-2 rounded-md border border-slate-200 bg-white text-xs font-semibold text-ink hover:bg-slate-50 min-h-[40px]"
              >
                <ArrowLeft className="w-4 h-4" />
                Back to My Patients
              </button>

              <div className="flex flex-wrap gap-2">
                <button
                  onClick={() => {
                    setActiveTab("checkups");
                    setShowCheckupForm(true);
                  }}
                  className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-md bg-brand-600 text-white text-xs font-semibold hover:bg-brand-700 min-h-[40px]"
                >
                  <Plus className="w-4 h-4" />
                  Add check-up
                </button>
                <button
                  onClick={() => {
                    setActiveTab("suggestions");
                    openNewSuggestionForm();
                  }}
                  className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-md border border-brand-600 text-brand-600 bg-white text-xs font-semibold hover:bg-brand-50 min-h-[40px]"
                >
                  <MessageSquarePlus className="w-4 h-4" />
                  Add suggestion
                </button>
              </div>
            </div>

            {/* Patient Header Card */}
            <div className="card-surface p-5 flex flex-wrap items-start justify-between gap-4">
              <div className="space-y-1.5">
                <div className="flex flex-wrap items-center gap-2.5">
                  <h2 className="text-xl font-bold text-ink">
                    {selectedPatient.name}
                  </h2>
                  <span className="text-xs font-mono px-2 py-0.5 rounded bg-slate-100 text-ink-muted">
                    {selectedPatient.id}
                  </span>
                  <StatusBadge
                    label={`${selectedPatient.riskLevel} Risk (Research Output)`}
                    variant={riskVariant(selectedPatient.riskLevel)}
                  />
                </div>
                <p className="text-sm text-ink-muted">
                  {selectedPatient.age} yrs · {selectedPatient.gender} ·{" "}
                  <span className="font-medium text-ink">
                    {selectedPatient.diagnosis}
                  </span>
                </p>
              </div>

              <div className="text-xs bg-slate-50 border border-slate-200 rounded-lg px-3.5 py-2.5 min-w-[220px]">
                <p className="font-semibold text-ink mb-0.5">
                  Caregiver Contact
                </p>
                {selectedPatient.caregiverConsentShared &&
                selectedPatient.caregiverContact ? (
                  <p className="text-ink-muted">
                    {selectedPatient.caregiverContact.name} (
                    {selectedPatient.caregiverContact.relation}) ·{" "}
                    <span className="font-mono text-ink">
                      {selectedPatient.caregiverContact.phone}
                    </span>
                  </p>
                ) : (
                  <p className="text-ink-muted italic">
                    Caregiver contact not shared by patient
                  </p>
                )}
              </div>
            </div>

            {/* Tabs */}
            <div className="flex overflow-x-auto gap-1 border-b border-slate-200">
              {(
                [
                  { id: "overview", label: "Overview" },
                  { id: "checkups", label: "Check-ups" },
                  { id: "suggestions", label: "Doctor's Suggestions" },
                  { id: "eeg", label: "EEG Results" },
                  { id: "events", label: "Event History" },
                  { id: "reports", label: "Reports" },
                ] as { id: DetailTab; label: string }[]
              ).map((tab) => (
                <button
                  key={tab.id}
                  onClick={() => setActiveTab(tab.id)}
                  className={`px-4 py-2.5 text-sm font-medium whitespace-nowrap border-b-2 transition ${
                    activeTab === tab.id
                      ? "border-brand-600 text-brand-600"
                      : "border-transparent text-ink-muted hover:text-ink"
                  }`}
                >
                  {tab.label}
                </button>
              ))}
            </div>

            {/* TAB 1: OVERVIEW */}
            {activeTab === "overview" && (
              <div className="grid md:grid-cols-2 gap-5">
                <div className="card-surface p-5 space-y-3">
                  <h3 className="font-semibold text-ink flex items-center gap-2">
                    <Activity className="w-4 h-4 text-brand-600" />
                    Latest EEG Result (Research Output)
                  </h3>
                  <div className="flex items-baseline justify-between">
                    <span className="text-3xl font-bold font-mono text-ink">
                      {(selectedPatient.lastEegProbability * 100).toFixed(1)}%
                    </span>
                    <StatusBadge
                      label={selectedPatient.riskLevel}
                      variant={riskVariant(selectedPatient.riskLevel)}
                    />
                  </div>
                  <p className="text-xs text-ink-muted">
                    Latest recording:{" "}
                    {selectedPatient.eegResults[0]?.recordingDate || "—"} ·
                    Research output only, not a diagnosis.
                  </p>
                </div>

                <div className="card-surface p-5 space-y-3">
                  <h3 className="font-semibold text-ink flex items-center gap-2">
                    <Calendar className="w-4 h-4 text-brand-600" />
                    Visit & Event Summary
                  </h3>
                  <div className="grid grid-cols-3 gap-3 text-sm">
                    <div className="p-3 rounded-lg bg-slate-50 border border-slate-200/70">
                      <p className="text-xs text-ink-muted">Events (30d)</p>
                      <p className="text-xl font-bold text-ink mt-0.5">
                        {selectedPatient.eventsLast30Days}
                      </p>
                    </div>
                    <div className="p-3 rounded-lg bg-slate-50 border border-slate-200/70">
                      <p className="text-xs text-ink-muted">Last Check-up</p>
                      <p className="text-sm font-semibold text-ink mt-1">
                        {selectedPatient.lastCheckupDate}
                      </p>
                    </div>
                    <div className="p-3 rounded-lg bg-slate-50 border border-slate-200/70">
                      <p className="text-xs text-ink-muted">Next Follow-up</p>
                      <p className="text-sm font-semibold text-brand-600 mt-1">
                        {selectedPatient.nextFollowUpDate}
                      </p>
                      <div className="mt-1.5 flex items-center gap-1.5">
                        <StatusBadge
                          label={
                            followUpMap[selectedPatient.id]?.status || "Scheduled"
                          }
                          variant={
                            followUpMap[selectedPatient.id]?.status === "Done"
                              ? "success"
                              : followUpMap[selectedPatient.id]?.status === "Sent"
                              ? "warning"
                              : followUpMap[selectedPatient.id]?.status ===
                                "Cancelled"
                              ? "danger"
                              : "info"
                          }
                        />
                      </div>
                    </div>
                  </div>
                  <div className="flex flex-wrap items-center gap-2 pt-2 border-t border-slate-100 text-xs">
                    <label className="text-ink-muted font-medium">
                      Update follow-up:
                    </label>
                    <input
                      type="date"
                      value={
                        selectedPatient.nextFollowUpDate === "Cancelled"
                          ? ""
                          : selectedPatient.nextFollowUpDate
                      }
                      onChange={(e) =>
                        void handleUpdateFollowUpDate(
                          selectedPatient,
                          e.target.value || null
                        )
                      }
                      className="px-2.5 py-1 rounded border border-slate-200 text-xs"
                    />
                    <button
                      type="button"
                      onClick={() =>
                        void handleUpdateFollowUpDate(selectedPatient, null)
                      }
                      className="px-2.5 py-1 rounded border border-rose-200 text-semantic-danger hover:bg-rose-50 font-medium"
                    >
                      Cancel reminder
                    </button>
                  </div>
                  {followUpMap[selectedPatient.id]?.done_by && (
                    <p className="text-xs text-semantic-success font-medium">
                      Marked done by {followUpMap[selectedPatient.id].done_by} on{" "}
                      {followUpMap[selectedPatient.id].done_at}
                    </p>
                  )}
                </div>

                <div className="md:col-span-2 card-surface p-5 space-y-2.5">
                  <h3 className="font-semibold text-ink">
                    Current Medications (Patient-Reported)
                  </h3>
                  <ul className="space-y-1.5 text-sm text-ink-muted">
                    {selectedPatient.currentMedications.map((med, i) => (
                      <li
                        key={i}
                        className="px-3 py-2 rounded-md bg-slate-50 border border-slate-200/70 text-ink"
                      >
                        {med}
                      </li>
                    ))}
                  </ul>
                </div>
              </div>
            )}

            {/* TAB 2: CHECK-UPS */}
            {activeTab === "checkups" && (
              <div className="space-y-4">
                {showCheckupForm && (
                  <form
                    onSubmit={handleAddCheckup}
                    className="card-surface p-5 space-y-4"
                  >
                    <h3 className="font-semibold text-ink text-sm">
                      Add Check-up Record
                    </h3>
                    <div className="grid sm:grid-cols-2 gap-3">
                      <div>
                        <label className="block text-xs font-semibold text-ink mb-1">
                          Visit Date
                        </label>
                        <input
                          type="date"
                          required
                          value={chkDate}
                          onChange={(e) => setChkDate(e.target.value)}
                          className="w-full px-3 py-2 rounded-md border border-slate-200 text-sm"
                        />
                      </div>
                      <div>
                        <label className="block text-xs font-semibold text-ink mb-1">
                          Next Follow-up Date
                        </label>
                        <input
                          type="date"
                          required
                          value={chkFollowUp}
                          onChange={(e) => setChkFollowUp(e.target.value)}
                          className="w-full px-3 py-2 rounded-md border border-slate-200 text-sm"
                        />
                      </div>
                    </div>
                    <div>
                      <label className="block text-xs font-semibold text-ink mb-1">
                        Symptoms Reported
                      </label>
                      <input
                        type="text"
                        required
                        value={chkSymptoms}
                        onChange={(e) => setChkSymptoms(e.target.value)}
                        placeholder="e.g., Brief morning aura, fatigue"
                        className="w-full px-3 py-2 rounded-md border border-slate-200 text-sm"
                      />
                    </div>
                    <div>
                      <label className="block text-xs font-semibold text-ink mb-1">
                        Observations
                      </label>
                      <textarea
                        rows={3}
                        required
                        value={chkObservations}
                        onChange={(e) => setChkObservations(e.target.value)}
                        placeholder="Clinical observations during check-up..."
                        className="w-full px-3 py-2 rounded-md border border-slate-200 text-sm"
                      />
                    </div>
                    <div className="flex justify-end gap-2">
                      <button
                        type="button"
                        onClick={() => setShowCheckupForm(false)}
                        className="px-3.5 py-2 rounded-md border border-slate-200 text-xs font-medium text-ink-muted"
                      >
                        Cancel
                      </button>
                      <button
                        type="submit"
                        className="px-4 py-2 rounded-md bg-brand-600 text-white text-xs font-semibold hover:bg-brand-700"
                      >
                        Save Check-up
                      </button>
                    </div>
                  </form>
                )}

                <div className="card-surface p-5 space-y-4">
                  <div className="flex items-center justify-between">
                    <h3 className="font-semibold text-ink flex items-center gap-2">
                      <ClipboardList className="w-4 h-4 text-brand-600" />
                      Check-ups Timeline
                    </h3>
                    {!showCheckupForm && (
                      <button
                        onClick={() => setShowCheckupForm(true)}
                        className="text-xs font-semibold text-brand-600 hover:underline"
                      >
                        + Add check-up
                      </button>
                    )}
                  </div>

                  {selectedPatient.checkups.length === 0 ? (
                    <p className="text-sm text-ink-muted py-4 text-center">
                      No check-ups recorded
                    </p>
                  ) : (
                    <div className="space-y-3 border-l-2 border-brand-200 pl-4">
                      {selectedPatient.checkups.map((chk) => (
                        <div
                          key={chk.id}
                          className="p-4 rounded-xl bg-slate-50 border border-slate-200/80 space-y-1.5"
                        >
                          <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                            <span className="font-semibold text-ink">
                              {chk.date} · {chk.doctorName}
                            </span>
                            <span className="text-brand-700 font-medium">
                              Follow-up: {chk.followUpDate}
                            </span>
                          </div>
                          <p className="text-sm text-ink">
                            <strong>Symptoms:</strong> {chk.symptomsReported}
                          </p>
                          <p className="text-xs text-ink-muted">
                            <strong>Observations:</strong> {chk.observations}
                          </p>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              </div>
            )}

            {/* TAB 3: DOCTOR'S SUGGESTIONS */}
            {activeTab === "suggestions" && (
              <div className="space-y-4">
                {showSuggestionForm && (
                  <form
                    onSubmit={handleSaveSuggestion}
                    className="card-surface p-5 space-y-4"
                  >
                    <h3 className="font-semibold text-ink text-sm">
                      {editingSuggestionId
                        ? "Edit Doctor Suggestion"
                        : "Add Doctor Suggestion"}
                    </h3>
                    <div className="grid sm:grid-cols-2 gap-3 items-center">
                      <div>
                        <label className="block text-xs font-semibold text-ink mb-1">
                          Category
                        </label>
                        <select
                          value={sugCategory}
                          onChange={(e) =>
                            setSugCategory(
                              e.target.value as SuggestionCategory
                            )
                          }
                          className="w-full px-3 py-2 rounded-md border border-slate-200 text-sm capitalize"
                        >
                          <option value="medication">medication</option>
                          <option value="sleep">sleep</option>
                          <option value="lifestyle">lifestyle</option>
                          <option value="tests">tests</option>
                          <option value="follow-up">follow-up</option>
                        </select>
                      </div>

                      <label className="flex items-center gap-2.5 pt-4 cursor-pointer text-xs font-medium text-ink">
                        <input
                          type="checkbox"
                          checked={sugShare}
                          onChange={(e) => setSugShare(e.target.checked)}
                          className="w-4 h-4 accent-brand-600"
                        />
                        Share with patient (off by default)
                      </label>
                    </div>

                    <div>
                      <label className="block text-xs font-semibold text-ink mb-1">
                        Suggestion Note (Doctor-written only)
                      </label>
                      <textarea
                        rows={3}
                        required
                        value={sugText}
                        onChange={(e) => setSugText(e.target.value)}
                        placeholder="Write your clinical suggestion..."
                        className="w-full px-3 py-2 rounded-md border border-slate-200 text-sm"
                      />
                    </div>

                    <div className="flex justify-end gap-2">
                      <button
                        type="button"
                        onClick={() => {
                          setShowSuggestionForm(false);
                          setEditingSuggestionId(null);
                        }}
                        className="px-3.5 py-2 rounded-md border border-slate-200 text-xs font-medium text-ink-muted"
                      >
                        Cancel
                      </button>
                      <button
                        type="submit"
                        className="px-4 py-2 rounded-md bg-brand-600 text-white text-xs font-semibold hover:bg-brand-700"
                      >
                        {editingSuggestionId
                          ? "Update Suggestion"
                          : "Save Suggestion"}
                      </button>
                    </div>
                  </form>
                )}

                <div className="card-surface p-5 space-y-4">
                  <div className="flex items-center justify-between">
                    <h3 className="font-semibold text-ink">
                      Doctor&apos;s Suggestions (Newest First)
                    </h3>
                    {!showSuggestionForm && (
                      <button
                        onClick={openNewSuggestionForm}
                        className="text-xs font-semibold text-brand-600 hover:underline"
                      >
                        + Add suggestion
                      </button>
                    )}
                  </div>

                  {selectedPatient.suggestions.length === 0 ? (
                    <p className="text-sm text-ink-muted py-4 text-center">
                      No suggestions recorded yet.
                    </p>
                  ) : (
                    <div className="space-y-3">
                      {selectedPatient.suggestions.map((sug) => {
                        const isOwn = sug.author === doctorName;
                        return (
                          <div
                            key={sug.id}
                            className="p-4 rounded-xl bg-slate-50 border border-slate-200/80 space-y-2"
                          >
                            <div className="flex flex-wrap items-center justify-between gap-2">
                              <div className="flex flex-wrap items-center gap-2">
                                <StatusBadge
                                  label={sug.category}
                                  variant="info"
                                />
                                <StatusBadge
                                  label={
                                    sug.sharedWithPatient
                                      ? "Shared with patient"
                                      : "Private (Doctor only)"
                                  }
                                  variant={
                                    sug.sharedWithPatient
                                      ? "success"
                                      : "neutral"
                                  }
                                />
                                <span className="text-xs text-ink-muted">
                                  {sug.date} · {sug.author}
                                </span>
                              </div>

                              {isOwn && (
                                <div className="flex items-center gap-2">
                                  <button
                                    onClick={() => openEditSuggestionForm(sug)}
                                    className="inline-flex items-center gap-1 text-xs font-medium text-brand-600 hover:underline"
                                  >
                                    <Edit3 className="w-3.5 h-3.5" />
                                    Edit
                                  </button>
                                  <button
                                    onClick={() =>
                                      setConfirmDeleteSugId(sug.id)
                                    }
                                    className="inline-flex items-center gap-1 text-xs font-medium text-semantic-danger hover:underline"
                                  >
                                    <Trash2 className="w-3.5 h-3.5" />
                                    Delete
                                  </button>
                                </div>
                              )}
                            </div>

                            <p className="text-sm text-ink">{sug.text}</p>

                            {confirmDeleteSugId === sug.id && (
                              <div className="p-3 rounded-md bg-rose-50 border border-rose-200 flex flex-wrap items-center justify-between gap-2">
                                <span className="text-xs text-rose-900 flex items-center gap-1.5">
                                  <ShieldAlert className="w-4 h-4" />
                                  Delete this suggestion permanently?
                                </span>
                                <div className="flex gap-2">
                                  <button
                                    onClick={() => setConfirmDeleteSugId(null)}
                                    className="px-2.5 py-1 rounded bg-white border border-slate-200 text-xs"
                                  >
                                    Cancel
                                  </button>
                                  <button
                                    onClick={() =>
                                      handleDeleteSuggestion(sug.id)
                                    }
                                    className="px-2.5 py-1 rounded bg-semantic-danger text-white text-xs font-semibold"
                                  >
                                    Confirm Delete
                                  </button>
                                </div>
                              </div>
                            )}
                          </div>
                        );
                      })}
                    </div>
                  )}
                </div>
              </div>
            )}

            {/* TAB 4: EEG RESULTS */}
            {activeTab === "eeg" && (
              <div className="card-surface p-5 space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <h3 className="font-semibold text-ink">
                    EEG Results (Research Output)
                  </h3>
                  <span className="text-xs text-ink-muted">
                    Model probability is a research output, not a diagnosis.
                  </span>
                </div>
                <div className="overflow-x-auto">
                  <table className="w-full text-sm text-left">
                    <thead className="text-xs uppercase text-ink-muted border-b border-slate-200">
                      <tr>
                        <th className="py-2 pr-4">Recording Date</th>
                        <th className="py-2 pr-4">Seizure Probability*</th>
                        <th className="py-2 pr-4">Flagged Segments</th>
                        <th className="py-2 pr-4">Signal Quality</th>
                        <th className="py-2 pr-4">Review Status</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {selectedPatient.eegResults.map((res) => (
                        <tr key={res.id}>
                          <td className="py-3 pr-4 font-medium text-ink">
                            {res.recordingDate}
                          </td>
                          <td className="py-3 pr-4 font-mono text-ink">
                            {(res.seizureProbability * 100).toFixed(1)}%
                          </td>
                          <td className="py-3 pr-4 text-ink-muted">
                            {res.flaggedSegments}
                          </td>
                          <td className="py-3 pr-4">
                            <StatusBadge
                              label={res.signalQuality}
                              variant={
                                res.signalQuality === "Good"
                                  ? "success"
                                  : res.signalQuality === "Fair"
                                  ? "warning"
                                  : "danger"
                              }
                            />
                          </td>
                          <td className="py-3 pr-4">
                            <StatusBadge
                              label={res.reviewStatus}
                              variant={
                                res.reviewStatus === "Reviewed"
                                  ? "success"
                                  : "warning"
                              }
                            />
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            )}

            {/* TAB 5: EVENT HISTORY */}
            {activeTab === "events" && (
              <div className="card-surface p-5 space-y-5">
                <h3 className="font-semibold text-ink flex items-center gap-2">
                  <History className="w-4 h-4 text-brand-600" />
                  Seizure Event History
                </h3>

                {/* Simple SVG Bar Chart by Source */}
                <div className="p-4 rounded-xl bg-slate-50 border border-slate-200/80 space-y-2">
                  <p className="text-xs font-semibold text-ink-muted">
                    Event Frequency (Self-reported vs. Model-flagged)
                  </p>
                  {selectedPatient.eventHistory.length === 0 ? (
                    <p className="text-xs text-ink-muted">
                      No events recorded for chart display.
                    </p>
                  ) : (
                    <div className="grid grid-cols-2 gap-4 pt-1">
                      {(["Self-reported", "Model-flagged"] as const).map(
                        (src) => {
                          const count = selectedPatient.eventHistory.filter(
                            (e) => e.source === src
                          ).length;
                          const pct = Math.round(
                            (count / selectedPatient.eventHistory.length) * 100
                          );
                          return (
                            <div key={src} className="space-y-1">
                              <div className="flex justify-between text-xs">
                                <span className="text-ink font-medium">
                                  {src}
                                </span>
                                <span className="font-mono text-ink-muted">
                                  {count}
                                </span>
                              </div>
                              <div className="h-2.5 rounded-full bg-slate-200 overflow-hidden">
                                <div
                                  className={`h-full rounded-full ${
                                    src === "Model-flagged"
                                      ? "bg-brand-600"
                                      : "bg-amber-600"
                                  }`}
                                  style={{ width: `${pct}%` }}
                                />
                              </div>
                            </div>
                          );
                        }
                      )}
                    </div>
                  )}
                </div>

                {selectedPatient.eventHistory.length === 0 ? (
                  <p className="text-sm text-ink-muted text-center py-4">
                    No seizure events recorded.
                  </p>
                ) : (
                  <div className="overflow-x-auto">
                    <table className="w-full text-sm text-left">
                      <thead className="text-xs uppercase text-ink-muted border-b border-slate-200">
                        <tr>
                          <th className="py-2 pr-4">Date & Time</th>
                          <th className="py-2 pr-4">Type</th>
                          <th className="py-2 pr-4">Duration</th>
                          <th className="py-2 pr-4">Severity</th>
                          <th className="py-2 pr-4">Source</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-100">
                        {selectedPatient.eventHistory.map((ev) => (
                          <tr key={ev.id}>
                            <td className="py-3 pr-4 font-medium text-ink">
                              {ev.date} · {ev.time}
                            </td>
                            <td className="py-3 pr-4 text-ink-muted">
                              {ev.type}
                            </td>
                            <td className="py-3 pr-4 text-ink-muted">
                              {ev.durationSec}s
                            </td>
                            <td className="py-3 pr-4">
                              <StatusBadge
                                label={ev.severity}
                                variant={
                                  ev.severity === "Severe"
                                    ? "danger"
                                    : ev.severity === "Moderate"
                                    ? "warning"
                                    : "info"
                                }
                              />
                            </td>
                            <td className="py-3 pr-4">
                              <StatusBadge
                                label={ev.source}
                                variant={
                                  ev.source === "Model-flagged"
                                    ? "info"
                                    : "neutral"
                                }
                              />
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </div>
            )}

            {/* TAB 6: REPORTS */}
            {activeTab === "reports" && (
              <div className="card-surface p-5 space-y-4">
                <h3 className="font-semibold text-ink flex items-center gap-2">
                  <FileText className="w-4 h-4 text-brand-600" />
                  Patient Reports
                </h3>
                <div className="space-y-3">
                  {selectedPatient.reports.map((rep) => (
                    <div
                      key={rep.id}
                      className="p-4 rounded-xl bg-slate-50 border border-slate-200/80 space-y-3"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-3">
                        <div>
                          <div className="flex items-center gap-2">
                            <span className="font-semibold text-ink text-sm">
                              {rep.title}
                            </span>
                            <StatusBadge
                              label={rep.reviewed ? "Reviewed" : "Pending Review"}
                              variant={rep.reviewed ? "success" : "warning"}
                            />
                          </div>
                          <p className="text-xs text-ink-muted mt-0.5">
                            Period: {rep.period} · Generated:{" "}
                            {rep.generatedDate}
                          </p>
                        </div>

                        <div className="flex flex-wrap gap-2">
                          <button
                            onClick={() =>
                              setPreviewReportId(
                                previewReportId === rep.id ? null : rep.id
                              )
                            }
                            className="inline-flex items-center gap-1 px-3 py-1.5 rounded-md border border-slate-200 bg-white text-xs font-medium text-ink hover:bg-slate-100"
                          >
                            <Eye className="w-3.5 h-3.5" />
                            {previewReportId === rep.id ? "Hide" : "View"}
                          </button>
                          <button
                            onClick={() =>
                              handleDownloadReport(selectedPatient, rep)
                            }
                            className="inline-flex items-center gap-1 px-3 py-1.5 rounded-md border border-slate-200 bg-white text-xs font-medium text-ink hover:bg-slate-100"
                          >
                            <Download className="w-3.5 h-3.5" />
                            Download
                          </button>
                          <button
                            onClick={() => handleMarkReportReviewed(rep.id)}
                            disabled={rep.reviewed}
                            className="inline-flex items-center gap-1 px-3 py-1.5 rounded-md bg-brand-600 text-white text-xs font-semibold hover:bg-brand-700 disabled:opacity-50"
                          >
                            <CheckCircle2 className="w-3.5 h-3.5" />
                            {rep.reviewed ? "Reviewed ✓" : "Mark as reviewed"}
                          </button>
                        </div>
                      </div>

                      {previewReportId === rep.id && (
                        <div className="p-3.5 rounded-md bg-white border border-slate-200 text-xs text-ink space-y-1">
                          <p className="font-semibold">Report Preview</p>
                          <p className="text-ink-muted">{rep.summary}</p>
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}
      </div>
    </AppShell>
  );
}
