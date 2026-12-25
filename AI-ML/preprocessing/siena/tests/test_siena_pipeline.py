"""Unit tests for the SeizureIQ Siena Scalp EEG Stage 1 pipeline (stdlib unittest)."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

SIENA_SRC = Path(__file__).resolve().parents[1]
if str(SIENA_SRC) not in sys.path:
    sys.path.insert(0, str(SIENA_SRC))

from annotation_labeler import (
    LABEL_HELD_UNVERIFIED,
    LABEL_NON_SEIZURE,
    LABEL_SEIZURE,
    LABEL_UNCERTAIN_BOUNDARY,
    clock_offset_from_start,
    compute_recording_duration_from_clock,
    label_windows,
    parse_hms_timestamp,
)
from audit_channels import classify_channel, normalize_label
from batch_preprocessor import validate_saved_npz
from create_patient_splits import assign_patient_splits
from signal_quality import QualityThresholds, audit_windows
from window_generator import generate_windows, make_window_id


class TestTimestampAndAnnotations(unittest.TestCase):
    def test_standard_hms(self):
        p = parse_hms_timestamp("19.58.36")
        self.assertEqual(p.status, "OK")
        self.assertEqual(p.seconds_of_day, 19 * 3600 + 58 * 60 + 36)

    def test_mixed_separators(self):
        p = parse_hms_timestamp("16:13.23")
        self.assertEqual(p.status, "TYPO_NORMALIZED")
        self.assertEqual(p.seconds_of_day, 16 * 3600 + 13 * 60 + 23)

    def test_spaced_hour_typo(self):
        p = parse_hms_timestamp("1 6.49.25")
        self.assertEqual(p.status, "TYPO_NORMALIZED")
        self.assertEqual(p.seconds_of_day, 16 * 3600 + 49 * 60 + 25)

    def test_opure_ambiguity_flagged(self):
        p = parse_hms_timestamp("11.41.04 opure 11.40.43")
        self.assertEqual(p.status, "AMBIGUOUS")
        self.assertIsNone(p.seconds_of_day)
        self.assertEqual(len(p.candidates_sec), 2)

    def test_dual_onset_ambiguity_flagged(self):
        p = parse_hms_timestamp("15.43.53 (CLINICAL ONSET); 15.43.59 (ELECTRIC ONSET)")
        self.assertEqual(p.status, "AMBIGUOUS")
        self.assertIsNone(p.seconds_of_day)

    def test_malformed_out_of_range(self):
        p = parse_hms_timestamp("25.70.00")
        self.assertEqual(p.status, "MALFORMED")
        self.assertIsNone(p.seconds_of_day)

    def test_midnight_rollover(self):
        start = parse_hms_timestamp("22.44.37").seconds_of_day
        end = parse_hms_timestamp("11.41.34").seconds_of_day
        ev = parse_hms_timestamp("09.29.10").seconds_of_day
        dur, crosses = compute_recording_duration_from_clock(start, end)
        self.assertTrue(crosses)
        offset = clock_offset_from_start(ev, start, crosses)
        self.assertGreater(offset, 0)
        self.assertLess(offset, dur)


class TestChannelClassification(unittest.TestCase):
    def test_scalp_and_non_eeg(self):
        self.assertEqual(classify_channel("EEG Fp1"), "SCALP_EEG")
        self.assertEqual(normalize_label("EEG Fp1"), "FP1")
        self.assertEqual(classify_channel("EKG EKG"), "ECG")
        self.assertEqual(classify_channel("1"), "UNKNOWN_AUXILIARY_NUMERIC")
        self.assertEqual(classify_channel("SPO2"), "OTHER_PHYSIO")


class TestWindowGenerationAndLabeling(unittest.TestCase):
    def test_deterministic_5s_windows_and_discontinuity(self):
        sig = np.zeros((4, 256 * 22), dtype=np.float32)  # 22s => 4 full 5s windows, 2s trailing
        disc = np.zeros(sig.shape[1], dtype=bool)
        disc[256 * 6] = True  # inside window 1 [5s, 10s)
        batch = generate_windows(
            sig, 256.0, 5.0, 0.0, "siena", "PN00", "PN00-1", "v1", discontinuity_mask=disc
        )
        self.assertEqual(batch.data.shape, (3, 4, 1280))
        self.assertEqual(batch.dropped_discontinuity_windows, 1)
        self.assertEqual(batch.trailing_samples_dropped, 512)
        self.assertEqual(len(set(batch.window_ids)), 3)
        self.assertEqual(batch.window_ids[0], make_window_id("siena", "PN00", "PN00-1", 0, "v1"))

    def test_seizure_boundary_and_unverified_labels(self):
        starts = np.array([0.0, 5.0, 10.0, 15.0, 20.0])
        ends = starts + 5.0
        # Seizure interval [7.0, 17.0] => w0=0, w1=-1, w2=1, w3=-1, w4=0
        labels, states, _ = label_windows(starts, ends, [(7.0, 17.0)], annotation_verified=True)
        self.assertEqual(labels.tolist(), [
            LABEL_NON_SEIZURE,
            LABEL_UNCERTAIN_BOUNDARY,
            LABEL_SEIZURE,
            LABEL_UNCERTAIN_BOUNDARY,
            LABEL_NON_SEIZURE,
        ])
        self.assertEqual(states[2], "SEIZURE")

        # Unverified recording must NEVER produce negative labels
        u_labels, _, _ = label_windows(starts, ends, [], annotation_verified=False)
        self.assertTrue((u_labels == LABEL_HELD_UNVERIFIED).all())


class TestSignalQualityAndPersistence(unittest.TestCase):
    def test_quality_flags_preserve_high_amp(self):
        t = np.arange(1280) / 256.0
        clean_alpha = 20e-6 * np.sin(2 * np.pi * 10.0 * t)  # realistic 10 Hz EEG, ~20 µV
        X = np.tile(clean_alpha, (4, 2, 1)).astype(np.float32)
        X[1, 0, :] = 0.0                # flatline
        X[2, 1, 100] = 800e-6           # high amplitude (warning, NOT deleted)
        X[3, 0, 5] = np.nan             # non-finite (invalid)
        qa = audit_windows(X, ["FP1", "F3"], 256.0, QualityThresholds())
        self.assertEqual(str(qa["window_flags"][0]), "PASS")
        self.assertEqual(str(qa["window_flags"][1]), "MANUAL_REVIEW")
        self.assertEqual(str(qa["window_flags"][2]), "WARNING")
        self.assertEqual(str(qa["window_flags"][3]), "INVALID")

    def test_npz_validation_and_duplicate_check(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "test.npz"
            X = np.zeros((2, 3, 1280), dtype=np.float32)
            y = np.array([0, 1], dtype=np.int8)
            np.savez_compressed(p, X=X, y=y, window_ids=np.array(["a", "b"], dtype=object), config_version="cfg1")
            ok, err = validate_saved_npz(p, 3, 1280, "cfg1")
            self.assertTrue(ok, err)
            ok_dup, _ = validate_saved_npz(p, 3, 1280, "cfg_wrong")
            self.assertFalse(ok_dup)

            # Duplicate window_id detection
            p_dup = Path(td) / "dup.npz"
            np.savez_compressed(p_dup, X=X, y=y, window_ids=np.array(["a", "a"], dtype=object), config_version="cfg1")
            ok2, msg = validate_saved_npz(p_dup, 3, 1280, "cfg1")
            self.assertFalse(ok2)
            self.assertIn("Duplicate", msg)


class TestPatientSplits(unittest.TestCase):
    def test_patient_disjoint_and_deterministic(self):
        recs = {
            f"PN{i:02d}": [{"patient_id": f"PN{i:02d}", "recording_id": f"PN{i:02d}-1", "seizure_windows": 5 + i, "total_windows": 100}]
            for i in range(14)
        }
        _, tr1, va1, te1 = assign_patient_splits(recs, seed=42)
        _, tr2, va2, te2 = assign_patient_splits(recs, seed=42)
        p_tr = {r["patient_id"] for r in tr1}
        p_va = {r["patient_id"] for r in va1}
        p_te = {r["patient_id"] for r in te1}
        self.assertTrue(p_tr.isdisjoint(p_va))
        self.assertTrue(p_tr.isdisjoint(p_te))
        self.assertTrue(p_va.isdisjoint(p_te))
        self.assertEqual(len(p_tr | p_va | p_te), 14)
        self.assertEqual(p_tr, {r["patient_id"] for r in tr2})


if __name__ == "__main__":
    unittest.main()
