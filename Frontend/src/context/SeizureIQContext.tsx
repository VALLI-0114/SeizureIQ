"use client";

import React, { createContext, useContext, useEffect, useState } from "react";
import type {
  ConsentLink,
  ContactPreferences,
  DoctorProfileData,
  EegPredictionResult,
  HealthRecord,
  MedicationReminder,
  NotificationItem,
  PatientLocation,
  SeizureEvent,
  SleepLog,
  User,
  UserRole,
} from "@/types";
import {
  DEMO_USERS,
  INITIAL_CONSENT_LINKS,
  INITIAL_EEG_RESULTS,
  INITIAL_HEALTH_RECORD,
  INITIAL_MEDICATIONS,
  INITIAL_NOTIFICATIONS,
  INITIAL_SEIZURE_EVENTS,
  INITIAL_SLEEP_LOGS,
} from "@/lib/mockData";
import {
  checkBackendHealth,
  fetchDoctorProfile,
  saveDoctorProfile,
} from "@/lib/api";

interface SeizureIQContextValue {
  user: User | null;
  login: (email: string, role: UserRole, name?: string) => void;
  loginDemo: (role: UserRole) => void;
  register: (payload: {
    name: string;
    email: string;
    role: UserRole;
    phone?: string;
  }) => void;
  logout: () => void;

  backendOnline: boolean | null;
  refreshBackendHealth: () => Promise<void>;

  seizureEvents: SeizureEvent[];
  addSeizureEvent: (event: Omit<SeizureEvent, "id">) => void;
  toggleVerifySeizure: (id: string) => void;

  healthRecord: HealthRecord;
  updateHealthRecord: (patch: Partial<HealthRecord>) => void;

  medications: MedicationReminder[];
  toggleMedicationTaken: (id: string) => void;
  addMedication: (med: Omit<MedicationReminder, "id" | "takenToday" | "adherenceRate">) => void;

  sleepLogs: SleepLog[];
  addSleepLog: (log: Omit<SleepLog, "id" | "deprivationRisk">) => void;

  notifications: NotificationItem[];
  markNotificationRead: (id: string) => void;
  markAllNotificationsRead: () => void;
  acknowledgeAlert: (id: string) => void;
  cancelFalseAlert: (id: string) => void;
  addNotification: (
    item: Omit<NotificationItem, "id" | "timestamp" | "read" | "status"> & {
      status?: NotificationItem["status"];
    }
  ) => void;

  fcmToken: string | null;
  setFcmToken: (token: string | null) => void;

  location: PatientLocation;
  setLocationState: (loc: PatientLocation) => void;
  toggleLocationSharing: () => void;

  consentLinks: ConsentLink[];
  toggleConsentPermission: (
    linkId: string,
    key: keyof ConsentLink["permissions"]
  ) => void;
  revokeConsentLink: (linkId: string) => void;
  createConsentInvite: (payload: {
    targetName: string;
    targetEmail: string;
    targetRole: "caregiver" | "doctor";
  }) => void;

  contactPreferences: ContactPreferences;
  updateContactPreferences: (prefs: ContactPreferences) => void;

  eegResults: EegPredictionResult[];
  addEegResult: (res: EegPredictionResult) => void;

  doctorProfile: DoctorProfileData | null;
  doctorProfileLoaded: boolean;
  doctorProfileError: string | null;
  reloadDoctorProfile: () => Promise<void>;
  updateDoctorProfile: (
    payload: Omit<DoctorProfileData, "doctor_id" | "completed">
  ) => Promise<DoctorProfileData>;
}

const SeizureIQContext = createContext<SeizureIQContextValue | null>(null);

const STORAGE_KEY_USER = "seizureiq_user";
const STORAGE_KEY_FCM = "seizureiq_fcm_token";
const STORAGE_KEY_DOC_PROFILE_PREFIX = "seizureiq_doc_profile_";

export function SeizureIQProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [backendOnline, setBackendOnline] = useState<boolean | null>(null);
  const [seizureEvents, setSeizureEvents] = useState<SeizureEvent[]>(INITIAL_SEIZURE_EVENTS);
  const [healthRecord, setHealthRecord] = useState<HealthRecord>(INITIAL_HEALTH_RECORD);
  const [medications, setMedications] = useState<MedicationReminder[]>(INITIAL_MEDICATIONS);
  const [sleepLogs, setSleepLogs] = useState<SleepLog[]>(INITIAL_SLEEP_LOGS);
  const [notifications, setNotifications] = useState<NotificationItem[]>(INITIAL_NOTIFICATIONS);
  const [fcmToken, setFcmTokenState] = useState<string | null>(null);
  const [consentLinks, setConsentLinks] = useState<ConsentLink[]>(INITIAL_CONSENT_LINKS);
  const [contactPreferences, setContactPreferences] = useState<ContactPreferences>({
    channel: "FCM Push",
    primaryContact: "+91 98765 43211",
    backupContact: "meera.caregiver@seizureiq.org",
  });
  const [eegResults, setEegResults] = useState<EegPredictionResult[]>(INITIAL_EEG_RESULTS);
  const [doctorProfile, setDoctorProfile] = useState<DoctorProfileData | null>(null);
  const [doctorProfileLoaded, setDoctorProfileLoaded] = useState(false);
  const [doctorProfileError, setDoctorProfileError] = useState<string | null>(null);
  const [location, setLocation] = useState<PatientLocation>({
    latitude: 12.9716,
    longitude: 77.5946,
    accuracyMeters: 25,
    timestamp: "2026-12-25 10:30 AM",
    sharingEnabled: false,
    addressLabel: "Bengaluru, KA (Default Prototype Coordinates)",
  });

  useEffect(() => {
    try {
      const saved = localStorage.getItem(STORAGE_KEY_USER);
      if (saved) {
        setUser(JSON.parse(saved) as User);
      }
      const savedFcm = localStorage.getItem(STORAGE_KEY_FCM);
      if (savedFcm) {
        setFcmTokenState(savedFcm);
      }
    } catch {
      // ignore storage errors
    }
    void refreshBackendHealth();
  }, []);

  const refreshBackendHealth = async () => {
    const res = await checkBackendHealth();
    setBackendOnline(res.online);
  };

  const persistUser = (next: User | null) => {
    setUser(next);
    try {
      if (next) localStorage.setItem(STORAGE_KEY_USER, JSON.stringify(next));
      else localStorage.removeItem(STORAGE_KEY_USER);
    } catch {
      // ignore
    }
  };

  const loadProfileForDoctor = async (docId: string) => {
    setDoctorProfileLoaded(false);
    setDoctorProfileError(null);
    try {
      const remote = await fetchDoctorProfile(docId, docId);
      setDoctorProfile(remote);
      try {
        localStorage.setItem(
          `${STORAGE_KEY_DOC_PROFILE_PREFIX}${docId}`,
          JSON.stringify(remote)
        );
      } catch {
        // ignore
      }
    } catch (err) {
      // Fallback to localStorage if backend is temporarily unreachable
      try {
        const cached = localStorage.getItem(
          `${STORAGE_KEY_DOC_PROFILE_PREFIX}${docId}`
        );
        if (cached) {
          setDoctorProfile(JSON.parse(cached) as DoctorProfileData);
          setDoctorProfileLoaded(true);
          return;
        }
      } catch {
        // ignore
      }
      if (docId === "doc-001") {
        setDoctorProfile({
          doctor_id: "doc-001",
          hospital_name: "NeuroCare Clinical Research Center",
          days_available: ["Monday", "Wednesday", "Friday"],
          timings: {
            Monday: { start: "09:00", end: "13:00" },
            Wednesday: { start: "09:00", end: "13:00" },
            Friday: { start: "14:00", end: "17:00" },
          },
          completed: true,
        });
      } else {
        setDoctorProfile({
          doctor_id: docId,
          hospital_name: "",
          days_available: [],
          timings: {},
          completed: false,
        });
      }
      setDoctorProfileError(
        err instanceof Error ? err.message : "Could not load doctor profile."
      );
    } finally {
      setDoctorProfileLoaded(true);
    }
  };

  useEffect(() => {
    if (user?.role === "doctor") {
      void loadProfileForDoctor(user.id);
    } else {
      setDoctorProfile(null);
      setDoctorProfileLoaded(false);
      setDoctorProfileError(null);
    }
  }, [user?.id, user?.role]);

  const reloadDoctorProfile = async () => {
    if (user?.role === "doctor") {
      await loadProfileForDoctor(user.id);
    }
  };

  const updateDoctorProfile = async (
    payload: Omit<DoctorProfileData, "doctor_id" | "completed">
  ): Promise<DoctorProfileData> => {
    if (!user || user.role !== "doctor") {
      throw new Error("Only a signed-in doctor can update their profile.");
    }
    const saved = await saveDoctorProfile(user.id, payload, user.id);
    setDoctorProfile(saved);
    try {
      localStorage.setItem(
        `${STORAGE_KEY_DOC_PROFILE_PREFIX}${user.id}`,
        JSON.stringify(saved)
      );
    } catch {
      // ignore
    }
    return saved;
  };

  const login = (email: string, role: UserRole, name?: string) => {
    const demo = DEMO_USERS[role];
    const normalized = email.trim().toLowerCase();
    const id =
      role === "doctor"
        ? normalized === demo.email.toLowerCase()
          ? demo.id
          : `doctor_${normalized.replace(/[^a-z0-9]/g, "_")}`
        : demo.id;
    persistUser({
      ...demo,
      id,
      email,
      name: name || demo.name,
      role,
    });
  };

  const loginDemo = (role: UserRole) => {
    persistUser(DEMO_USERS[role]);
  };

  const register = (payload: {
    name: string;
    email: string;
    role: UserRole;
    phone?: string;
  }) => {
    const normalized = payload.email.trim().toLowerCase();
    const id =
      payload.role === "doctor"
        ? `doctor_${normalized.replace(/[^a-z0-9]/g, "_")}`
        : `${payload.role}-${Date.now().toString(36)}`;
    persistUser({
      id,
      name: payload.name,
      email: payload.email,
      role: payload.role,
      phone: payload.phone,
    });
  };

  const logout = () => persistUser(null);

  const addSeizureEvent = (event: Omit<SeizureEvent, "id">) => {
    const created: SeizureEvent = {
      ...event,
      id: `sz-${Date.now().toString(36)}`,
    };
    setSeizureEvents((prev) => [created, ...prev]);
  };

  const toggleVerifySeizure = (id: string) => {
    setSeizureEvents((prev) =>
      prev.map((ev) =>
        ev.id === id ? { ...ev, verifiedByDoctor: !ev.verifiedByDoctor } : ev
      )
    );
  };

  const updateHealthRecord = (patch: Partial<HealthRecord>) => {
    setHealthRecord((prev) => ({
      ...prev,
      ...patch,
      lastUpdated: new Date().toISOString().slice(0, 10),
    }));
  };

  const toggleMedicationTaken = (id: string) => {
    setMedications((prev) =>
      prev.map((m) =>
        m.id === id
          ? {
              ...m,
              takenToday: !m.takenToday,
              adherenceRate: !m.takenToday
                ? Math.min(100, m.adherenceRate + 1)
                : Math.max(0, m.adherenceRate - 1),
            }
          : m
      )
    );
  };

  const addMedication = (
    med: Omit<MedicationReminder, "id" | "takenToday" | "adherenceRate">
  ) => {
    setMedications((prev) => [
      ...prev,
      {
        ...med,
        id: `med-${Date.now().toString(36)}`,
        takenToday: false,
        adherenceRate: 100,
      },
    ]);
  };

  const addSleepLog = (log: Omit<SleepLog, "id" | "deprivationRisk">) => {
    const newLog: SleepLog = {
      ...log,
      id: `sl-${Date.now().toString(36)}`,
      deprivationRisk: log.durationHours < 6,
    };
    setSleepLogs((prev) => [newLog, ...prev]);
  };

  const markNotificationRead = (id: string) => {
    setNotifications((prev) =>
      prev.map((n) => (n.id === id ? { ...n, read: true } : n))
    );
  };

  const markAllNotificationsRead = () => {
    setNotifications((prev) => prev.map((n) => ({ ...n, read: true })));
  };

  const acknowledgeAlert = (id: string) => {
    setNotifications((prev) =>
      prev.map((n) =>
        n.id === id
          ? {
              ...n,
              read: true,
              status: "Acknowledged",
              acknowledgedBy: user?.name || "Caregiver",
              acknowledgedAt: new Date().toLocaleString(),
            }
          : n
      )
    );
  };

  const cancelFalseAlert = (id: string) => {
    setNotifications((prev) =>
      prev.map((n) =>
        n.id === id ? { ...n, read: true, status: "Cancelled" } : n
      )
    );
  };

  const addNotification = (
    item: Omit<NotificationItem, "id" | "timestamp" | "read" | "status"> & {
      status?: NotificationItem["status"];
    }
  ) => {
    const created: NotificationItem = {
      ...item,
      status: item.status || "Sent",
      id: `notif-${Date.now().toString(36)}`,
      timestamp: new Date().toLocaleString(),
      read: false,
    };
    setNotifications((prev) => [created, ...prev]);
  };

  const setFcmToken = (token: string | null) => {
    setFcmTokenState(token);
    try {
      if (token) localStorage.setItem(STORAGE_KEY_FCM, token);
      else localStorage.removeItem(STORAGE_KEY_FCM);
    } catch {
      // ignore
    }
  };

  const setLocationState = (loc: PatientLocation) => {
    setLocation(loc);
  };

  const toggleLocationSharing = () => {
    setLocation((prev) => ({
      ...prev,
      sharingEnabled: !prev.sharingEnabled,
    }));
  };

  const toggleConsentPermission = (
    linkId: string,
    key: keyof ConsentLink["permissions"]
  ) => {
    setConsentLinks((prev) =>
      prev.map((l) =>
        l.id === linkId
          ? {
              ...l,
              permissions: { ...l.permissions, [key]: !l.permissions[key] },
            }
          : l
      )
    );
  };

  const revokeConsentLink = (linkId: string) => {
    setConsentLinks((prev) =>
      prev.map((l) =>
        l.id === linkId
          ? {
              ...l,
              status: "Revoked",
              permissions: {
                results: false,
                reminders: false,
                alerts: false,
                location: false,
              },
            }
          : l
      )
    );
  };

  const createConsentInvite = (payload: {
    targetName: string;
    targetEmail: string;
    targetRole: "caregiver" | "doctor";
  }) => {
    const code = Math.random().toString(36).slice(2, 8).toUpperCase();
    const expires = new Date(Date.now() + 24 * 60 * 60 * 1000).toLocaleString();
    setConsentLinks((prev) => [
      {
        id: `link-${Date.now().toString(36)}`,
        targetName: payload.targetName,
        targetEmail: payload.targetEmail,
        targetRole: payload.targetRole,
        status: "Pending",
        inviteCode: code,
        expiresAt: expires,
        permissions: {
          results: true,
          reminders: false,
          alerts: true,
          location: false,
        },
      },
      ...prev,
    ]);
  };

  const updateContactPreferences = (prefs: ContactPreferences) => {
    setContactPreferences(prefs);
  };

  const addEegResult = (res: EegPredictionResult) => {
    setEegResults((prev) => [res, ...prev]);
  };

  return (
    <SeizureIQContext.Provider
      value={{
        user,
        login,
        loginDemo,
        register,
        logout,
        backendOnline,
        refreshBackendHealth,
        seizureEvents,
        addSeizureEvent,
        toggleVerifySeizure,
        healthRecord,
        updateHealthRecord,
        medications,
        toggleMedicationTaken,
        addMedication,
        sleepLogs,
        addSleepLog,
        notifications,
        markNotificationRead,
        markAllNotificationsRead,
        acknowledgeAlert,
        cancelFalseAlert,
        addNotification,
        fcmToken,
        setFcmToken,
        location,
        setLocationState,
        toggleLocationSharing,
        consentLinks,
        toggleConsentPermission,
        revokeConsentLink,
        createConsentInvite,
        contactPreferences,
        updateContactPreferences,
        eegResults,
        addEegResult,
        doctorProfile,
        doctorProfileLoaded,
        doctorProfileError,
        reloadDoctorProfile,
        updateDoctorProfile,
      }}
    >
      {children}
    </SeizureIQContext.Provider>
  );
}

export function useSeizureIQ() {
  const ctx = useContext(SeizureIQContext);
  if (!ctx) {
    throw new Error("useSeizureIQ must be used inside SeizureIQProvider");
  }
  return ctx;
}
