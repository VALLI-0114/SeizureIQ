import type {
  ConsentLink,
  DoctorPatientSummary,
  EegPredictionResult,
  HealthRecord,
  MedicationReminder,
  NotificationItem,
  SeizureEvent,
  SleepLog,
  User,
} from "@/types";

export const STANDARD_18_CHANNELS = [
  "FP1-F7", "F7-T7", "T7-P7", "P7-O1",
  "FP1-F3", "F3-C3", "C3-P3", "P3-O1",
  "FP2-F4", "F4-C4", "C4-P4", "P4-O2",
  "FP2-F8", "F8-T8", "T8-P8", "P8-O2",
  "FZ-CZ", "CZ-PZ",
];

export const DEMO_USERS: Record<"patient" | "caregiver" | "doctor", User> = {
  patient: {
    id: "pat-001",
    name: "Aarav Sharma",
    email: "aarav.patient@seizureiq.org",
    role: "patient",
    phone: "+91 98765 43210",
  },
  caregiver: {
    id: "cg-001",
    name: "Meera Sharma",
    email: "meera.caregiver@seizureiq.org",
    role: "caregiver",
    phone: "+91 98765 43211",
    linkedPatientId: "pat-001",
  },
  doctor: {
    id: "doc-001",
    name: "Dr. Kavya Nair",
    email: "dr.kavya@seizureiq.org",
    role: "doctor",
    specialization: "Clinical Neurophysiology & Epilepsy",
  },
};

export const INITIAL_SEIZURE_EVENTS: SeizureEvent[] = [
  {
    id: "sz-101",
    patientId: "pat-001",
    patientName: "Aarav Sharma",
    date: "2026-12-23",
    time: "06:42 AM",
    durationSec: 48,
    severity: "Moderate",
    type: "Focal",
    triggers: ["Sleep deprivation", "Missed evening dose"],
    preIctalSymptoms: "Visual aura, mild dizziness 2 minutes prior",
    aiConfidence: 0.8778,
    verifiedByDoctor: true,
    locationLabel: "Home - Bedroom",
  },
  {
    id: "sz-102",
    patientId: "pat-001",
    patientName: "Aarav Sharma",
    date: "2026-12-18",
    time: "02:15 PM",
    durationSec: 32,
    severity: "Mild",
    type: "Absence",
    triggers: ["Screen fatigue", "Stress"],
    preIctalSymptoms: "Brief staring episode, unresponsiveness",
    aiConfidence: 0.742,
    verifiedByDoctor: true,
    locationLabel: "University Library",
  },
  {
    id: "sz-103",
    patientId: "pat-001",
    patientName: "Aarav Sharma",
    date: "2026-12-10",
    time: "11:08 PM",
    durationSec: 75,
    severity: "Severe",
    type: "Generalized",
    triggers: ["Fever", "Irregular sleep"],
    preIctalSymptoms: "Sudden muscle stiffness, post-ictal confusion",
    aiConfidence: 0.914,
    verifiedByDoctor: false,
    locationLabel: "Home - Living Room",
  },
];

export const INITIAL_HEALTH_RECORD: HealthRecord = {
  id: "hr-001",
  patientId: "pat-001",
  diagnosis: "Temporal Lobe Epilepsy (TLE)",
  epilepsyType: "Focal-onset with impaired awareness",
  neurologist: "Dr. Kavya Nair, MD (Neurology)",
  hospital: "NeuroCare Clinical Research Center",
  bloodGroup: "O+",
  allergies: ["Sulfonamides", "Penicillin"],
  emergencyContact: {
    name: "Meera Sharma (Mother / Primary Caregiver)",
    relation: "Mother",
    phone: "+91 98765 43211",
  },
  lastUpdated: "2026-12-23",
  clinicalSummary:
    "Patient responds well to Levetiracetam 500mg BID. Primary seizure triggers are sleep < 6 hours and missed evening doses. Continuous 18-channel EEG monitoring enabled via SeizureIQ CNNLSTM model.",
};

export const INITIAL_MEDICATIONS: MedicationReminder[] = [
  {
    id: "med-1",
    name: "Levetiracetam (Keppra)",
    dosage: "500 mg",
    scheduleTime: "08:00 AM",
    frequency: "Twice daily",
    takenToday: true,
    adherenceRate: 96,
    notes: "Take with or without food",
  },
  {
    id: "med-2",
    name: "Levetiracetam (Keppra)",
    dosage: "500 mg",
    scheduleTime: "08:00 PM",
    frequency: "Twice daily",
    takenToday: false,
    adherenceRate: 92,
    notes: "Evening dose — critical for nocturnal control",
  },
  {
    id: "med-3",
    name: "Vitamin D3 + B6 Supplement",
    dosage: "1000 IU",
    scheduleTime: "09:00 AM",
    frequency: "Once daily",
    takenToday: true,
    adherenceRate: 88,
  },
];

export const INITIAL_SLEEP_LOGS: SleepLog[] = [
  { id: "sl-1", date: "2026-12-24", bedtime: "10:45 PM", wakeTime: "06:30 AM", durationHours: 7.75, quality: "Good", deprivationRisk: false },
  { id: "sl-2", date: "2026-12-23", bedtime: "01:15 AM", wakeTime: "06:20 AM", durationHours: 5.1, quality: "Poor", deprivationRisk: true },
  { id: "sl-3", date: "2026-12-22", bedtime: "11:10 PM", wakeTime: "06:40 AM", durationHours: 7.5, quality: "Good", deprivationRisk: false },
  { id: "sl-4", date: "2026-12-21", bedtime: "11:50 PM", wakeTime: "06:15 AM", durationHours: 6.4, quality: "Fair", deprivationRisk: false },
];

export const INITIAL_NOTIFICATIONS: NotificationItem[] = [
  {
    id: "notif-1",
    title: "High Seizure Probability Detected (87.8%)",
    body: "CNNLSTM model flagged ictal-like pattern on uploaded EEG window (chb01_03_604). Caregiver notified.",
    category: "seizure",
    severity: "critical",
    status: "Sent",
    timestamp: "2026-12-25 09:40 AM",
    read: false,
    channel: "FCM Push",
  },
  {
    id: "notif-2",
    title: "Evening Medication Due at 08:00 PM",
    body: "Reminder: Levetiracetam 500 mg scheduled for 08:00 PM.",
    category: "medication",
    severity: "warning",
    status: "New",
    timestamp: "2026-12-25 08:30 AM",
    read: false,
    channel: "In-App",
  },
  {
    id: "notif-3",
    title: "Sleep Deprivation Risk Alert",
    body: "Recorded 5.1 hrs sleep on Dec 23. Aim for 7.5+ hrs tonight to reduce seizure risk.",
    category: "sleep",
    severity: "warning",
    status: "Acknowledged",
    acknowledgedBy: "Meera Sharma",
    acknowledgedAt: "2026-12-24 07:12 AM",
    timestamp: "2026-12-24 07:00 AM",
    read: true,
    channel: "FCM Push",
  },
  {
    id: "notif-4",
    title: "Location Sharing Paused",
    body: "Location sharing is off by default until enabled by the patient.",
    category: "location",
    severity: "info",
    status: "Resolved",
    timestamp: "2026-12-24 06:45 AM",
    read: true,
    channel: "In-App",
  },
];

export const INITIAL_CONSENT_LINKS: ConsentLink[] = [
  {
    id: "link-1",
    targetName: "Meera Sharma",
    targetEmail: "meera.caregiver@seizureiq.org",
    targetRole: "caregiver",
    status: "Active",
    expiresAt: "2026-12-26 10:00 AM",
    permissions: {
      results: true,
      reminders: true,
      alerts: true,
      location: false,
    },
  },
  {
    id: "link-2",
    targetName: "Dr. Kavya Nair",
    targetEmail: "dr.kavya@seizureiq.org",
    targetRole: "doctor",
    status: "Active",
    expiresAt: "2026-12-26 10:00 AM",
    permissions: {
      results: true,
      reminders: true,
      alerts: true,
      location: false,
    },
  },
];

export const INITIAL_EEG_RESULTS: EegPredictionResult[] = [
  {
    id: "eeg-res-1",
    fileName: "chb01_03_window_604.json",
    timestamp: "2026-12-25 09:40 AM",
    seizure_probability: 0.8778,
    is_seizure: true,
    channels: 18,
    samplesPerWindow: 1280,
    samplingRateHz: 256,
    threshold: 0.5,
    source: "fastapi-backend",
    waveformPreview: generateSampleEegWindow("seizure").slice(0, 4).map((ch) => ch.slice(0, 120)),
    notes: "High-amplitude rhythmic spike-wave activity detected across temporal channels.",
  },
  {
    id: "eeg-res-2",
    fileName: "chb01_01_window_397.json",
    timestamp: "2026-12-24 04:15 PM",
    seizure_probability: 0.191,
    is_seizure: false,
    channels: 18,
    samplesPerWindow: 1280,
    samplingRateHz: 256,
    threshold: 0.5,
    source: "fastapi-backend",
    waveformPreview: generateSampleEegWindow("normal").slice(0, 4).map((ch) => ch.slice(0, 120)),
    notes: "Normal background alpha/beta activity within baseline limits.",
  },
];

export const DOCTOR_PATIENT_ROSTER: DoctorPatientSummary[] = [
  {
    id: "pat-001",
    name: "Aarav Sharma",
    age: 24,
    epilepsyType: "Temporal Lobe Epilepsy",
    riskLevel: "High",
    lastEegProbability: 0.8778,
    lastSeizureDate: "2026-12-23",
    medicationAdherence: 94,
    pendingEegReviews: 2,
  },
  {
    id: "pat-002",
    name: "Rohan Verma",
    age: 31,
    epilepsyType: "Juvenile Myoclonic Epilepsy",
    riskLevel: "Low",
    lastEegProbability: 0.142,
    lastSeizureDate: "2026-11-12",
    medicationAdherence: 98,
    pendingEegReviews: 0,
  },
  {
    id: "pat-003",
    name: "Ananya Iyer",
    age: 19,
    epilepsyType: "Absence Epilepsy",
    riskLevel: "Moderate",
    lastEegProbability: 0.564,
    lastSeizureDate: "2026-12-19",
    medicationAdherence: 86,
    pendingEegReviews: 1,
  },
];

/**
 * Generates a synthetic 18 x 1280 EEG window (5s at 256 Hz) matching
 * AI-ML/models/model_config.json for live FastAPI inference testing.
 */
export function generateSampleEegWindow(pattern: "normal" | "seizure"): number[][] {
  const channels = 18;
  const samples = 1280;
  const windowData: number[][] = [];

  for (let ch = 0; ch < channels; ch++) {
    const row: number[] = new Array(samples);
    for (let i = 0; i < samples; i++) {
      const t = i / 256;
      if (pattern === "seizure") {
        // Rhythmic 3-6 Hz spike-and-wave + high-frequency burst
        const spike = 2.4 * Math.sin(2 * Math.PI * 3.5 * t + ch * 0.25);
        const harmonic = 1.1 * Math.sin(2 * Math.PI * 14 * t + ch * 0.4);
        const noise = (Math.sin(i * 12.9898 + ch * 78.233) * 0.35);
        row[i] = Number((spike + harmonic + noise).toFixed(4));
      } else {
        // Calm 10 Hz alpha + low-amplitude noise
        const alpha = 0.45 * Math.sin(2 * Math.PI * 10 * t + ch * 0.3);
        const noise = 0.15 * Math.sin(i * 7.13 + ch * 19.7);
        row[i] = Number((alpha + noise).toFixed(4));
      }
    }
    windowData.push(row);
  }

  return windowData;
}
