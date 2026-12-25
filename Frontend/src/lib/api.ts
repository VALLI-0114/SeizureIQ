import type { DoctorProfileData } from "@/types";

const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000";

export interface BackendHealthResponse {
  status: string;
  service: string;
}

export interface BackendPredictResponse {
  seizure_probability: number;
  is_seizure: boolean;
}

export interface FollowUpReminderRecord {
  patient_id: string;
  patient_name: string;
  follow_up_date: string | null;
  doctor_name: string;
  hospital_name: string;
  hospital_timezone: string;
  timing: string;
  caregiver_id?: string | null;
  caregiver_name?: string | null;
  caregiver_active_consent: boolean;
  status: "Scheduled" | "Sent" | "Done" | "Cancelled" | "Expired";
  send_count: number;
  last_sent_at?: string | null;
  done_by?: string | null;
  done_at?: string | null;
}

export interface FollowUpNotificationItem {
  id: string;
  patient_id: string;
  recipient_role: string;
  recipient_id: string;
  title: string;
  body: string;
  timestamp: string;
  read: boolean;
}

export async function checkBackendHealth(): Promise<{
  online: boolean;
  data?: BackendHealthResponse;
}> {
  try {
    const res = await fetch(`${API_BASE_URL}/health`, {
      method: "GET",
      cache: "no-store",
    });
    if (!res.ok) return { online: false };
    const data = (await res.json()) as BackendHealthResponse;
    return { online: true, data };
  } catch {
    return { online: false };
  }
}

export async function predictEegWindow(
  eegWindow: number[][]
): Promise<BackendPredictResponse> {
  const res = await fetch(`${API_BASE_URL}/api/v1/eeg/predict-window`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ eeg_window: eegWindow }),
  });

  if (!res.ok) {
    const errBody = await res.json().catch(() => ({}));
    throw new Error(
      errBody?.detail || `Backend returned status ${res.status}`
    );
  }

  return (await res.json()) as BackendPredictResponse;
}

export async function fetchDoctorProfile(
  doctorId: string,
  actingDoctorId: string = doctorId
): Promise<DoctorProfileData> {
  const res = await fetch(
    `${API_BASE_URL}/api/v1/doctor/profile/${encodeURIComponent(doctorId)}`,
    {
      method: "GET",
      headers: { "X-Doctor-Id": actingDoctorId },
      cache: "no-store",
    }
  );
  if (!res.ok) {
    const errBody = await res.json().catch(() => ({}));
    throw new Error(
      errBody?.detail || `Failed to load profile (status ${res.status})`
    );
  }
  return (await res.json()) as DoctorProfileData;
}

export async function saveDoctorProfile(
  doctorId: string,
  payload: Omit<DoctorProfileData, "doctor_id" | "completed">,
  actingDoctorId: string = doctorId
): Promise<DoctorProfileData> {
  const res = await fetch(
    `${API_BASE_URL}/api/v1/doctor/profile/${encodeURIComponent(doctorId)}`,
    {
      method: "PUT",
      headers: {
        "Content-Type": "application/json",
        "X-Doctor-Id": actingDoctorId,
      },
      body: JSON.stringify(payload),
    }
  );
  if (!res.ok) {
    const errBody = await res.json().catch(() => ({}));
    throw new Error(
      errBody?.detail || `Failed to save profile (status ${res.status})`
    );
  }
  return (await res.json()) as DoctorProfileData;
}

export async function upsertFollowUpReminder(
  patientId: string,
  payload: {
    patient_id: string;
    patient_name: string;
    follow_up_date: string | null;
    doctor_name: string;
    hospital_name: string;
    timing: string;
    caregiver_id?: string;
    caregiver_name?: string;
    caregiver_active_consent?: boolean;
  }
): Promise<FollowUpReminderRecord> {
  const res = await fetch(
    `${API_BASE_URL}/api/v1/reminders/followups/${encodeURIComponent(patientId)}`,
    {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }
  );
  if (!res.ok) {
    throw new Error(`Failed to schedule follow-up reminder (${res.status})`);
  }
  return (await res.json()) as FollowUpReminderRecord;
}

export async function fetchFollowUpReminders(params?: {
  patientId?: string;
  recipientRole?: string;
}): Promise<{
  reminders: FollowUpReminderRecord[];
  notifications: FollowUpNotificationItem[];
}> {
  const qs = new URLSearchParams();
  if (params?.patientId) qs.set("patient_id", params.patientId);
  if (params?.recipientRole) qs.set("recipient_role", params.recipientRole);
  const query = qs.toString() ? `?${qs.toString()}` : "";

  const res = await fetch(`${API_BASE_URL}/api/v1/reminders/followups${query}`, {
    method: "GET",
    cache: "no-store",
  });
  if (!res.ok) {
    throw new Error(`Failed to load follow-up reminders (${res.status})`);
  }
  return (await res.json()) as {
    reminders: FollowUpReminderRecord[];
    notifications: FollowUpNotificationItem[];
  };
}

export async function markFollowUpDone(
  patientId: string,
  markedBy: string,
  role: string
): Promise<FollowUpReminderRecord> {
  const res = await fetch(
    `${API_BASE_URL}/api/v1/reminders/followups/${encodeURIComponent(patientId)}/mark-done`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ marked_by: markedBy, role }),
    }
  );
  if (!res.ok) {
    throw new Error(`Failed to mark follow-up done (${res.status})`);
  }
  return (await res.json()) as FollowUpReminderRecord;
}
