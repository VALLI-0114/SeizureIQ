# Phase 1: Dataset Readiness & Verification Report

- **Total recordings verified:** 673 (all 673 NPZ files present)
- **Total seizure windows:** 2081
- **Total non-seizure windows:** 696454
- **Patient-independent splits:** Train=527 rec, Val=95 rec, Test=51 rec (0 patient overlap)
- **Manual-review-flagged recordings (>20% artifact windows):** 256
- **CPU Loading Strategy:** Lazy per-recording `.npz` streaming (`float32`, `(N, 18, 1280)`) with balanced class sampling for DL and chunked feature extraction for ML.