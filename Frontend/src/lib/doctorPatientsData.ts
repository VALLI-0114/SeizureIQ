export type RiskLevel = "High" | "Moderate" | "Low";

export type SuggestionCategory =
  | "medication"
  | "sleep"
  | "lifestyle"
  | "tests"
  | "follow-up";

export interface PatientCheckup {
  id: string;
  date: string;
  doctorName: string;
  symptomsReported: string;
  observations: string;
  followUpDate: string;
}

export interface DoctorSuggestion {
  id: string;
  date: string;
  category: SuggestionCategory;
  text: string;
  author: string;
  sharedWithPatient: boolean;
}

export interface PatientEegResult {
  id: string;
  recordingDate: string;
  seizureProbability: number;
  flaggedSegments: string;
  signalQuality: "Good" | "Fair" | "Low";
  reviewStatus: "Reviewed" | "Pending Review";
}

export interface PatientEventItem {
  id: string;
  date: string;
  time: string;
  type: string;
  durationSec: number;
  severity: "Mild" | "Moderate" | "Severe";
  source: "Self-reported" | "Model-flagged";
}

export interface PatientReportItem {
  id: string;
  title: string;
  period: string;
  generatedDate: string;
  summary: string;
  reviewed: boolean;
}

export interface DoctorPatientDetail {
  id: string;
  name: string;
  age: number;
  gender: "Male" | "Female" | "Other";
  diagnosis: string;
  riskLevel: RiskLevel;
  lastEegProbability: number;
  lastCheckupDate: string;
  nextFollowUpDate: string;
  accessGranted: boolean;
  caregiverConsentShared: boolean;
  caregiverContact?: {
    name: string;
    relation: string;
    phone: string;
  };
  eventsLast30Days: number;
  currentMedications: string[];
  checkups: PatientCheckup[];
  suggestions: DoctorSuggestion[];
  eegResults: PatientEegResult[];
  eventHistory: PatientEventItem[];
  reports: PatientReportItem[];
}

export const INITIAL_DOCTOR_PATIENTS: DoctorPatientDetail[] = [
  {
    id: "PAT-001",
    name: "Aarav Sharma",
    age: 24,
    gender: "Male",
    diagnosis: "Temporal Lobe Epilepsy",
    riskLevel: "High",
    lastEegProbability: 0.878,
    lastCheckupDate: "2026-12-20",
    nextFollowUpDate: "2026-12-30",
    accessGranted: true,
    caregiverConsentShared: true,
    caregiverContact: {
      name: "Meera Sharma",
      relation: "Mother",
      phone: "+91 98765 43211",
    },
    eventsLast30Days: 3,
    currentMedications: [
      "Levetiracetam 500 mg (Twice daily)",
      "Vitamin D3 + B6 Supplement (Once daily)",
    ],
    checkups: [
      {
        id: "chk-101",
        date: "2026-12-20",
        doctorName: "Dr. Kavya Nair",
        symptomsReported: "Visual aura and brief dizziness prior to morning episode",
        observations: "Sleep deprivation (< 5.5 hrs) noted before recent spike-wave EEG.",
        followUpDate: "2026-12-30",
      },
      {
        id: "chk-102",
        date: "2026-11-28",
        doctorName: "Dr. Kavya Nair",
        symptomsReported: "Nocturnal restlessness, mild morning fatigue",
        observations: "Medication adherence stable at 94%. Continue routine EEG logging.",
        followUpDate: "2026-12-20",
      },
    ],
    suggestions: [
      {
        id: "sug-101",
        date: "2026-12-20",
        category: "sleep",
        text: "Maintain a consistent 7.5-hour sleep window and avoid late-night screen exposure.",
        author: "Dr. Kavya Nair",
        sharedWithPatient: true,
      },
      {
        id: "sug-102",
        date: "2026-12-18",
        category: "tests",
        text: "Schedule follow-up 20-minute ambulatory EEG window upload prior to Dec 30 visit.",
        author: "Dr. Kavya Nair",
        sharedWithPatient: false,
      },
    ],
    eegResults: [
      {
        id: "eeg-101",
        recordingDate: "2026-12-25",
        seizureProbability: 0.878,
        flaggedSegments: "00:02–00:05s (Left Temporal)",
        signalQuality: "Good",
        reviewStatus: "Pending Review",
      },
      {
        id: "eeg-102",
        recordingDate: "2026-12-19",
        seizureProbability: 0.191,
        flaggedSegments: "None",
        signalQuality: "Good",
        reviewStatus: "Reviewed",
      },
    ],
    eventHistory: [
      {
        id: "ev-101",
        date: "2026-12-23",
        time: "06:42 AM",
        type: "Focal",
        durationSec: 48,
        severity: "Moderate",
        source: "Model-flagged",
      },
      {
        id: "ev-102",
        date: "2026-12-18",
        time: "02:15 PM",
        type: "Absence",
        durationSec: 32,
        severity: "Mild",
        source: "Self-reported",
      },
      {
        id: "ev-103",
        date: "2026-12-10",
        time: "11:08 PM",
        type: "Generalized",
        durationSec: 75,
        severity: "Severe",
        source: "Model-flagged",
      },
    ],
    reports: [
      {
        id: "rep-101",
        title: "Weekly EEG & Event Summary",
        period: "Dec 18 – Dec 25, 2026",
        generatedDate: "2026-12-25",
        summary: "2 EEG recordings analyzed, 1 high-probability window flagged (87.8%), 1 self-reported event.",
        reviewed: false,
      },
      {
        id: "rep-102",
        title: "Monthly Clinical Review Report",
        period: "Nov 15 – Dec 15, 2026",
        generatedDate: "2026-12-15",
        summary: "Baseline EEG stable; 1 nocturnal event logged on Dec 10.",
        reviewed: true,
      },
    ],
  },
  {
    id: "PAT-002",
    name: "Rohan Verma",
    age: 31,
    gender: "Male",
    diagnosis: "Juvenile Myoclonic Epilepsy",
    riskLevel: "Low",
    lastEegProbability: 0.142,
    lastCheckupDate: "2026-12-12",
    nextFollowUpDate: "2027-01-15",
    accessGranted: true,
    caregiverConsentShared: false,
    eventsLast30Days: 0,
    currentMedications: ["Valproate Sodium 500 mg (Once daily)"],
    checkups: [
      {
        id: "chk-201",
        date: "2026-12-12",
        doctorName: "Dr. Kavya Nair",
        symptomsReported: "No myoclonic jerks or visual disturbances reported.",
        observations: "98% medication adherence; background alpha rhythm normal.",
        followUpDate: "2027-01-15",
      },
    ],
    suggestions: [
      {
        id: "sug-201",
        date: "2026-12-12",
        category: "lifestyle",
        text: "Continue regular morning routine and hydration.",
        author: "Dr. Kavya Nair",
        sharedWithPatient: true,
      },
    ],
    eegResults: [
      {
        id: "eeg-201",
        recordingDate: "2026-12-11",
        seizureProbability: 0.142,
        flaggedSegments: "None",
        signalQuality: "Good",
        reviewStatus: "Reviewed",
      },
    ],
    eventHistory: [],
    reports: [
      {
        id: "rep-201",
        title: "December Routine EEG Report",
        period: "Dec 01 – Dec 12, 2026",
        generatedDate: "2026-12-12",
        summary: "No seizure events in past 30 days. Low research risk score (14.2%).",
        reviewed: true,
      },
    ],
  },
  {
    id: "PAT-003",
    name: "Ananya Iyer",
    age: 19,
    gender: "Female",
    diagnosis: "Absence Epilepsy",
    riskLevel: "Moderate",
    lastEegProbability: 0.564,
    lastCheckupDate: "2026-12-19",
    nextFollowUpDate: "2027-01-05",
    accessGranted: true,
    caregiverConsentShared: true,
    caregiverContact: {
      name: "Suresh Iyer",
      relation: "Father",
      phone: "+91 98450 11223",
    },
    eventsLast30Days: 1,
    currentMedications: ["Ethosuximide 250 mg (Twice daily)"],
    checkups: [
      {
        id: "chk-301",
        date: "2026-12-19",
        doctorName: "Dr. Kavya Nair",
        symptomsReported: "One brief 15-second staring spell during afternoon lecture.",
        observations: "Mild 3 Hz spike-wave burst in uploaded sample; monitor exam stress.",
        followUpDate: "2027-01-05",
      },
    ],
    suggestions: [
      {
        id: "sug-301",
        date: "2026-12-19",
        category: "follow-up",
        text: "Upload 2 additional resting-state EEG windows before Jan 5 follow-up.",
        author: "Dr. Kavya Nair",
        sharedWithPatient: true,
      },
    ],
    eegResults: [
      {
        id: "eeg-301",
        recordingDate: "2026-12-19",
        seizureProbability: 0.564,
        flaggedSegments: "00:01–00:03s (Frontal-Central)",
        signalQuality: "Fair",
        reviewStatus: "Pending Review",
      },
    ],
    eventHistory: [
      {
        id: "ev-301",
        date: "2026-12-19",
        time: "03:10 PM",
        type: "Absence",
        durationSec: 15,
        severity: "Mild",
        source: "Self-reported",
      },
    ],
    reports: [
      {
        id: "rep-301",
        title: "Mid-December Monitoring Summary",
        period: "Dec 12 – Dec 19, 2026",
        generatedDate: "2026-12-19",
        summary: "1 self-reported absence episode; 1 moderate-probability EEG window pending review.",
        reviewed: false,
      },
    ],
  },
];
