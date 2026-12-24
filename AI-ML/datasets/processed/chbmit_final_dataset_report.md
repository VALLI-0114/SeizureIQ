# Comprehensive CHB-MIT Dataset Report (SeizureIQ)

## 1. Overall Processing Summary
- **Total eligible recordings processed:** 673 / 673
- **Failed recordings:** 0
- **Excluded/held recordings:** 13 (see `excluded_recordings.csv`)
- **Total annotated seizure events:** 198
- **Total seizure windows (5s):** 2081
- **Total non-seizure windows (5s):** 696454
- **Boundary windows discarded:** 291

## 2. Signal-Quality Summary
- **Non-finite windows dropped:** 0
- **Flatline-flagged windows (`std < 0.1 µV`):** 456
- **High-amplitude-flagged windows (`> 500 µV`):** 148464

## 3. Patient-Independent Split Distribution (`chb01` & `chb21` grouped)
split  patients  recordings  seizure_windows  non_seizure_windows
train        18         527             1732               556946
  val         3          95              180                67909
 test         3          51              169                71599

## 4. Final Preprocessing Configuration
- **Channels:** 18 standardized bipolar channels
- **Sampling Rate:** 256 Hz
- **Filtering:** 0.5–40.0 Hz bandpass + 60.0 Hz notch
- **Windowing:** 5-second non-overlapping windows (1,280 samples/channel), boundary-overlapping windows discarded