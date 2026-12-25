# SeizureIQ — Stage 1: Product Requirements, User Flows & UI/UX Design Specification

**Owner:** Asma (Frontend Lead)  
**Scope:** Academic Research Prototype (Synthetic & CHB-MIT/Siena EEG Data)  
**Disclaimer:** SeizureIQ is an academic research prototype, not a clinically validated diagnostic or medical device. It must not be used to make medical decisions or prescribe treatment.

---

## Task 1.1 — Roles, Permissions & Product Scope

### 1. User Roles
- **Patient (`patient`):** Primary monitored individual who uploads EEG windows, logs seizure events, manages medication/sleep reminders, views health records, and controls caregiver/location consent.
- **Caregiver (`caregiver`):** Trusted family member or guardian linked to a specific patient via explicit patient consent; receives seizure/safety alerts, acknowledges alerts, and views permissioned location.
- **Doctor (`doctor`):** Assigned clinician/neurologist who reviews patient EEG inference results, verifies logged seizure events, and updates clinical summary notes.
- **Administrator (`admin` — Optional / Future Scope):** Deferred from the Stage 1–2 research prototype; if approved later by the team, restricted to system health, user account provisioning, and audit log oversight without viewing raw clinical notes.

### 2. Role-Permission Matrix (CRUD)

| Resource / Capability | Patient | Caregiver | Doctor |
|---|---|---|---|
| **Own Profile & Auth** | View, Create (Register), Update | View, Create (Register), Update | View, Create (Register), Update |
| **EEG Window Upload & AI Inference** | Create (Upload), View own results | View linked patient summary (if consented) | Create (Run inference), View assigned patients' results |
| **Seizure Event History** | Create (Log), View own, Update own unverified | View linked patient events | View assigned patients' events, Update (Verify event) |
| **Health Records & Reports** | View own, Update summary/emergency contact, Export/Print | View emergency contact & summary (if consented) | View assigned patients' records, Update clinical summary |
| **Medication & Sleep Reminders** | Create, View, Update (Mark taken / Log sleep) | View adherence status (read-only) | View adherence & sleep risk trends (read-only) |
| **Notifications & FCM Token** | Create (Register FCM token), View own, Update (Mark read) | Create (Register FCM token), View alerts, Update (Acknowledge) | View clinical review alerts |
| **GPS Location Sharing** | Update (Grant/Revoke permission, SOS broadcast), View | View last-known coordinates (only when sharing enabled) | View during SOS/emergency (read-only) |
| **Patient–Caregiver Linking** | Create (Invite/Approve), Delete (Revoke consent) | View link status, Delete (Unlink self) | View linked caregiver contact |

### 3. Linking, Consent & Access Rules
- **Patient-to-Caregiver Linking & Consent:**
  - Linking requires explicit patient initiation or approval (e.g., invite code or caregiver email confirmation).
  - Location sharing is **opt-in** via browser Geolocation permission and an explicit `sharingEnabled` toggle; the patient can pause or revoke sharing at any time.
  - Revoking caregiver consent immediately hides live location coordinates and stops future push alerts to that caregiver.
- **Doctor–Patient Access Rules:**
  - Doctors can only view patients explicitly assigned to their roster (`DOCTOR_PATIENT_ROSTER` / backend assignment table).
  - Patients can view their assigned neurologist in Health Records and request access revocation via clinic/admin workflow in future releases.
  - Doctors cannot prescribe or modify medication dosages directly in the prototype UI—reminder views are strictly informational/self-tracked.

### 4. Prototype Features vs. Future / Live-Device Scope

| Feature Area | Current Research Prototype | Future / Live-Device Scope |
|---|---|---|
| **EEG Input** | Manual upload (`.json`, `.csv`, `.edf`) or synthetic `18 × 1280` (256 Hz) sample windows | Continuous Bluetooth/BLE wearable EEG headset streaming |
| **AI Inference** | FastAPI `POST /api/v1/eeg/predict-window` (`CNNLSTM.pt`, threshold `0.5`) | Real-time sliding-window streaming with multi-window smoothing (`3` windows) |
| **Auth & Persistence** | Role-based demo & local session persistence (`localStorage`) | PostgreSQL + JWT + RBAC middleware (Backend) |
| **Notifications** | Firebase Web Push (`FCM`) token registration + in-app alert center | Automated backend-triggered FCM + SMS/Twilio escalation |
| **Location** | Browser `navigator.geolocation` on-demand + SOS broadcast | Background mobile geofencing & automatic fall/seizure dispatch |
| **Audit Integrity** | Local verification flags | Blockchain hash anchoring for EEG reports & alert logs |

---

## Task 1.2 — User Journeys & Screen Inventory

### 1. Patient Journey
```mermaid
flowchart LR
  A["Login / Register (/login, /register)"] --> B["Patient Dashboard (/dashboard/patient)"]
  B --> C["EEG Upload (/eeg/upload)"]
  C --> D["FastAPI CNNLSTM Inference"]
  D --> E["Analysis Result & Waveform"]
  E --> F["Seizure History (/history)"]
  B --> G["Health Records (/health-records)"]
  B --> H["Med & Sleep Reminders (/reminders)"]
  B --> I["Location & FCM (/location, /notifications)"]
```

### 2. Doctor Journey
```mermaid
flowchart LR
  A["Doctor Login (/login)"] --> B["Doctor Dashboard (/dashboard/doctor)"]
  B --> C["Assigned Patient Roster"]
  C --> D["EEG Result Inspection (/eeg/upload)"]
  C --> E["Seizure Event Verification"]
  E --> F["Health Records & Clinical Notes (/health-records)"]
```

### 3. Caregiver Journey
```mermaid
flowchart LR
  A["Caregiver Login (/login)"] --> B["Caregiver Dashboard (/dashboard/caregiver)"]
  B --> C["Alert History (/notifications)"]
  C --> D["Acknowledge Alert"]
  B --> E["Consent-Based Location View (/location)"]
```

### 4. Journey State Matrix

| State | Behavior Across Journeys |
|---|---|
| **Empty** | Clear prompt + primary CTA (e.g., "No EEG uploaded yet — Upload or load a 18×1280 sample"; "No seizure events match filter"). |
| **Loading** | Disabled submit buttons with descriptive label (`Running CNNLSTM Inference...`, `Requesting GPS...`, `Registering FCM Token...`). |
| **Success** | Status badge update (`Normal EEG` / `Seizure Detected`, `Verified ✓`, `Token Registered`), updated gauge/table, and toast/inline confirmation. |
| **Warning** | Amber banner for offline FastAPI backend, unconfigured Firebase env keys (prototype fallback active), sleep deprivation (`< 6 hrs`), or paused location sharing. |
| **Error** | Rose alert box with actionable message (e.g., invalid EEG shape `Expected (18, 1280)`, `NaN/Inf` rejection, or denied Geolocation/Notification permission). |

### 5. Screen Inventory & Service Dependencies

| Route | Screen | Backend API | ML (`CNNLSTM`) | Notifications (`FCM`) | Blockchain Audit (Future) |
|---|---|---|---|---|---|
| `/` | Landing & Role Entry | — | — | — | — |
| `/login`, `/register` | Auth & Registration | Future JWT | — | — | — |
| `/dashboard/patient` | Patient Dashboard | `/health` | Latest result | Unread badge | — |
| `/dashboard/caregiver` | Caregiver Dashboard | `/health` | Alert feed | Ack + Push | Alert audit hash |
| `/dashboard/doctor` | Doctor Dashboard | `/health` | Patient risk | Review alerts | Verification hash |
| `/eeg/upload` | EEG Upload & Result | `POST /api/v1/eeg/predict-window` | Yes (Live) | Critical alert trigger | Report hash |
| `/history` | Seizure History & Log | Future CRUD | AI confidence | — | Event log hash |
| `/health-records` | Health Records & Print | Future CRUD | — | — | Record update hash |
| `/reminders` | Medication & Sleep | Future CRUD | — | Reminder schedule | — |
| `/notifications` | FCM & Alert History | Future FCM register | — | Yes (Live SW + Token) | — |
| `/location` | Location Sharing | Future GPS sync | — | SOS broadcast | — |

---

## Task 1.3 — Design System Specification

### 1. Visual Tokens (`tailwind.config.ts` & `globals.css`)
- **Color Palette:**
  - Primary Brand: `brand-600` (`#1b67f5`), `brand-700` (`#1451e1`), `brand-50` (`#eef7ff`)
  - Neutrals: `slate-50` (`#f8fafc` background), `white` (`#ffffff` card surface), `slate-200` (borders), `slate-900` (`#0f172a` primary text), `slate-500` (secondary text)
  - Semantic: Emerald (`emerald-50` / `emerald-600` normal/verified), Amber (`amber-50` / `amber-600` warning/pending), Rose (`rose-50` / `rose-600` seizure/critical/SOS)
- **Typography:** System UI / Inter sans-serif (`font-sans`), monospace (`font-mono`) for EEG coordinates, shapes `(18, 1280)`, probabilities, and FCM tokens.
- **Spacing, Radius & Elevation:**
  - Spacing scale: Tailwind 4px base (`p-4`, `p-5`, `gap-4`, `gap-6`, `space-y-6`).
  - Border radius: `rounded-2xl` (cards/dropzones), `rounded-xl` (buttons/inputs/rows), `rounded-full` (status pills).
  - Shadows: Subtle `shadow-sm` on `.card-surface` with `border-slate-200/80`.

### 2. Reusable Component Inventory (`Frontend/src/components/`)
- `AppShell`: Responsive sidebar + mobile slide-over drawer + sticky topbar + FastAPI health indicator + academic disclaimer footer.
- `StatCard`: KPI summary card with title, metric, subtitle, and icon accent.
- `StatusBadge`: Semantic pill (`success`, `warning`, `danger`, `info`, `neutral`).
- `EegWaveformChart`: Dark-theme (`slate-950`) SVG multi-channel EEG trace viewer (`FP1-F7`, `F7-T7`, etc., 256 Hz · 5s window).
- `SeizureRiskGauge`: Horizontal probability progress bar with `50%` model threshold marker.
- `LocationSharingCard`: Permissioned GPS request, coordinate readout, sharing toggle, and SOS broadcast button.

### 3. Accessibility & Responsive Breakpoints
- **Contrast & Focus:** Minimum 4.5:1 text contrast on light surfaces; `focus:ring-2 focus:ring-brand-500` on form controls; `aria-label` on icon-only buttons and SVG charts.
- **Breakpoints:**
  - Mobile (`< 640px`): Single-column stacked cards, hamburger drawer navigation.
  - Tablet (`640px – 1023px`): 2-column summary grids, horizontal scroll on wide tables/waveforms.
  - Desktop (`>= 1024px` / `lg:`): Persistent 256px sidebar + 3–4 column dashboard grids.

---

## Task 1.4 — Patient Dashboard & Core Screen Specifications

- **Summary Cards:** 4-card top row (`Latest EEG Risk`, `Medications Today`, `Last Night Sleep`, `Unread Alerts`).
- **EEG Upload & Result Layout:** 2-column split — Left: drag-and-drop `.json`/`.csv`/`.edf` upload + 1-click `Normal` / `Seizure` `18 × 1280` sample generators + matrix shape check; Right: `SeizureRiskGauge`, inference source badge (`fastapi-backend`), and `EegWaveformChart`.
- **Seizure History:** Searchable/filterable list (`All`, `Mild`, `Moderate`, `Severe`), manual event logger, AI confidence column, doctor verification status, and CSV export.
- **Medication & Sleep Reminders:** Non-prescriptive self-tracking toggles (`Mark Taken`), custom reminder addition, and sleep log with automatic `< 6 hrs` deprivation risk badge.
- **Health Records:** Diagnosis, neurologist, blood group, allergies, emergency contact, editable clinical summary notes, and `Print / Save PDF`.

---

## Task 1.5 — Doctor & Caregiver Screen Specifications

- **Doctor Dashboard:**
  - 4 KPI cards (`Active Patients`, `High-Risk Patients`, `Pending Event Reviews`, `Analyzed EEG Windows`).
  - `Patient Monitoring Roster` table showing diagnosis, risk badge, last EEG probability, medication adherence, and last seizure date.
  - `Seizure Event Verification Queue` with 1-click `Verify Event` / `Verified ✓` toggle.
- **Caregiver Dashboard:**
  - Linked patient summary, seizure alert count, live location status, and pending medication doses.
  - `Real-Time Alert Feed` with severity badges, channel (`FCM Push` / `In-App`), and `Acknowledge` action.
  - `Patient Last Known Location` card respecting patient consent (`Granted` vs. `Not Shared`) + direct emergency call & check-in ping.

---

## Task 1.6 — Team Alignment & Technical Confirmation Checklist

| Owner | Confirmation Item | Contract / Reference | Status |
|---|---|---|---|
| **Nandini (AI/ML)** | EEG input shape `(18, 1280)`, 256 Hz, threshold `0.5`, output `{ seizure_probability, is_seizure }` | [model_config.json](file:///c:/Users/asmas/SeizureIQ/AI-ML/models/model_config.json), [fastapi_inference.py](file:///c:/Users/asmas/SeizureIQ/AI-ML/src/fastapi_inference.py) | Confirmed |
| **Pravallika (Backend & DB)** | FastAPI CORS (`http://localhost:3000`), `/health`, `/api/v1/eeg/predict-window`, future JWT/PostgreSQL schema | [main.py](file:///c:/Users/asmas/SeizureIQ/Backend/main.py) | Confirmed for EEG API; Auth/CRUD pending Backend |
| **Charan Kumar (Notifications & Blockchain)** | Alert severity levels (`critical`, `warning`, `info`), FCM token registration, SOS & caregiver alert channels | [firebase.ts](file:///c:/Users/asmas/SeizureIQ/Frontend/src/lib/firebase.ts), [notifications/page.tsx](file:///c:/Users/asmas/SeizureIQ/Frontend/src/app/notifications/page.tsx) | Confirmed UI contract |
