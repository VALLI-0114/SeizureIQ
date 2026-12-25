export type UserRole = "patient" | "caregiver" | "doctor";

export type AlertStatus =
  | "New"
  | "Sent"
  | "Failed"
  | "Acknowledged"
  | "Resolved"
  | "Cancelled";

export type LinkStatus = "Pending" | "Active" | "Revoked" | "Expired";

export interface User {
  id: string;
  name: string;
  email: string;
  role: UserRole;
  phone?: string;
  linkedPatientId?: string;
  specialization?: string;
}

export interface ConsentLink {
  id: string;
  targetName: string;
  targetEmail: string;
  targetRole: "caregiver" | "doctor";
  status: LinkStatus;
  inviteCode?: string;
  expiresAt: string;
  permissions: {
    results: boolean;
    reminders: boolean;
    alerts: boolean;
    location: boolean;
  };
}

export interface ContactPreferences {
  channel: "FCM Push" | "Email" | "SMS";
  primaryContact: string;
  backupContact: string;
}

export interface EegPredictionResult {
  id: string;
  fileName: string;
  timestamp: string;
  seizure_probability: number;
  is_seizure: boolean;
  channels: number;
  samplesPerWindow: number;
  samplingRateHz: number;
  threshold: number;
  source: "fastapi-backend" | "simulated-fallback";
  waveformPreview: number[][];
  notes?: string;
}

export interface SeizureEvent {
  id: string;
  patientId: string;
  patientName: string;
  date: string;
  time: string;
  durationSec: number;
  severity: "Mild" | "Moderate" | "Severe";
  type: "Focal" | "Generalized" | "Absence" | "Unclassified";
  triggers: string[];
  preIctalSymptoms: string;
  aiConfidence?: number;
  verifiedByDoctor: boolean;
  locationLabel?: string;
}

export interface HealthRecord {
  id: string;
  patientId: string;
  diagnosis: string;
  epilepsyType: string;
  neurologist: string;
  hospital: string;
  bloodGroup: string;
  allergies: string[];
  emergencyContact: {
    name: string;
    relation: string;
    phone: string;
  };
  lastUpdated: string;
  clinicalSummary: string;
}

export interface MedicationReminder {
  id: string;
  name: string;
  dosage: string;
  scheduleTime: string;
  frequency: string;
  takenToday: boolean;
  adherenceRate: number;
  notes?: string;
}

export interface SleepLog {
  id: string;
  date: string;
  bedtime: string;
  wakeTime: string;
  durationHours: number;
  quality: "Good" | "Fair" | "Poor";
  deprivationRisk: boolean;
}

export interface NotificationItem {
  id: string;
  title: string;
  body: string;
  category: "seizure" | "medication" | "sleep" | "location" | "system";
  severity: "critical" | "warning" | "info";
  status: AlertStatus;
  acknowledgedBy?: string;
  acknowledgedAt?: string;
  timestamp: string;
  read: boolean;
  channel: "FCM Push" | "In-App" | "Caregiver SMS";
}

export interface PatientLocation {
  latitude: number;
  longitude: number;
  accuracyMeters: number;
  timestamp: string;
  sharingEnabled: boolean;
  addressLabel?: string;
}

export interface DayTiming {
  start: string;
  end: string;
}

export interface DoctorProfileData {
  doctor_id: string;
  hospital_name: string;
  days_available: string[];
  timings: Record<string, DayTiming>;
  completed: boolean;
}

export interface DoctorPatientSummary {
  id: string;
  name: string;
  age: number;
  epilepsyType: string;
  riskLevel: "Low" | "Moderate" | "High";
  lastEegProbability: number;
  lastSeizureDate: string;
  medicationAdherence: number;
  pendingEegReviews: number;
}
