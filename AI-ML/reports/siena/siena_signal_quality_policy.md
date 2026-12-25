# Siena Scalp EEG — Signal-Quality & Artifact Policy

## 1. Guiding Principle
High-amplitude windows are **never automatically deleted** because genuine ictal/seizure activity can produce elevated EEG amplitudes. Quality checks attach flags at **window**, **channel**, and **recording** levels (`PASS`, `WARNING`, `MANUAL_REVIEW`, `INVALID`).

## 2. Configured Thresholds (`siena-v1.0.0-prep-1`)
| Check | Metric | Threshold | Flag Level |
|---|---|---|---|
| Non-finite | Any `NaN` / `Inf` | Any occurrence | `INVALID` |
| Flatline / Disconnection | Channel window `std` | `< 0.1 µV` | `MANUAL_REVIEW` |
| Constant channel | Recording channel `std` | `< 0.1 µV` | `MANUAL_REVIEW` |
| High amplitude | Window peak `|x|` | `> 500.0 µV` | `WARNING` |
| Extreme amplitude | Window peak `|x|` | `> 1500.0 µV` | `MANUAL_REVIEW` |
| Peak-to-peak | Window `max - min` | `> 2000.0 µV` | `MANUAL_REVIEW` |
| Excessive variance | Window variance | `> 100000.0 µV²` | `WARNING` |
| High-frequency noise | Power `>= 25 Hz` / total | `> 0.35` | `WARNING` |
| Recording review trigger | Flagged windows % | `> 20.0%` | `MANUAL_REVIEW` |

## 3. Threshold Rationale
- `0.1 µV` flatline threshold detects dead/unplugged electrodes while preserving low-voltage resting EEG.
- `500 µV` / `1500 µV` amplitude bands mirror SeizureIQ's CHB-MIT audit policy so cross-dataset comparisons stay consistent.
- High-frequency power ratio (`>= 25 Hz`) captures EMG/muscle bursts and residual line interference after 40 Hz lowpass filtering.

## 4. Actual Full-Dataset Audit Summary
- **Processed recordings audited:** 37 (89168 windows total)
- **Recording flags:** `PASS=0`, `WARNING=13`, `MANUAL_REVIEW=24`, `INVALID=0`
- **Flagged window counts:** `flatline=6292`, `high_amp=8472`, `extreme_amp=4434`, `high_ptp=4918`, `noisy=10641`
