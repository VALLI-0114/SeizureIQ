from pathlib import Path
import re
import mne
import csv

ROOT = Path(r"D:\SeizureIQ\AI-ML\datasets\raw\chbmit-1.0.0")
OUTPUT = Path(r"D:\SeizureIQ\AI-ML\datasets\processed\t8p8_mapping_audit.csv")

channel_pattern = re.compile(r"Channel\s+(\d+):\s*(.*)", re.I)
file_pattern = re.compile(r"File Name:\s*(.+\.edf)", re.I)

results = []
summaries = sorted(ROOT.glob("chb*/chb*-summary.txt"))

print("Summary files found:", len(summaries))

for summary in summaries:
    lines = summary.read_text(encoding="latin-1").splitlines()
    patient = summary.parent.name

    default_channels = {}
    in_default = False

    for line in lines:
        if "Channels in EDF Files:" in line:
            in_default = True
            continue

        if in_default and file_pattern.search(line):
            break

        if in_default:
            match = channel_pattern.search(line)
            if match:
                default_channels[int(match.group(1))] = match.group(2).strip()

    active_channels = default_channels.copy()
    i = 0

    while i < len(lines):
        line = lines[i]

        if "Channels changed:" in line:
            changed_channels = {}
            i += 1

            while i < len(lines) and not file_pattern.search(lines[i]):
                match = channel_pattern.search(lines[i])
                if match:
                    changed_channels[int(match.group(1))] = match.group(2).strip()
                i += 1

            if changed_channels:
                active_channels = changed_channels

            continue

        file_match = file_pattern.search(line)

        if file_match:
            filename = file_match.group(1).strip()
            summary_positions = [
                position for position, name in sorted(active_channels.items())
                if name.upper() == "T8-P8"
            ]

            edf_path = summary.parent / filename

            if edf_path.exists():
                try:
                    raw = mne.io.read_raw_edf(
                        edf_path, preload=False, verbose="ERROR"
                    )

                    edf_positions = [
                        position
                        for position, name in enumerate(raw.ch_names, start=1)
                        if name.upper().startswith("T8-P8")
                    ]

                    raw.close()

                    status = (
                        "MATCH"
                        if summary_positions == edf_positions
                        else "MISMATCH"
                    )

                    results.append({
                        "patient": patient,
                        "file": filename,
                        "summary_positions": str(summary_positions),
                        "edf_positions": str(edf_positions),
                        "first_standard_position": (
                            summary_positions[0] if summary_positions else ""
                        ),
                        "status": status,
                    })

                except Exception as exc:
                    results.append({
                        "patient": patient,
                        "file": filename,
                        "summary_positions": str(summary_positions),
                        "edf_positions": "",
                        "first_standard_position": "",
                        "status": f"ERROR: {exc}",
                    })

        i += 1

OUTPUT.parent.mkdir(parents=True, exist_ok=True)

fields = [
    "patient", "file", "summary_positions",
    "edf_positions", "first_standard_position", "status"
]

with OUTPUT.open("w", newline="", encoding="utf-8") as f:
    writer = csv.DictWriter(f, fieldnames=fields)
    writer.writeheader()
    writer.writerows(results)

print("\n========== CORRECTED T8-P8 AUDIT ==========")
print("Recordings checked:", len(results))
print("Matching:", sum(r["status"] == "MATCH" for r in results))
print("Mismatching:", sum(r["status"] == "MISMATCH" for r in results))
print("Errors:", sum(r["status"].startswith("ERROR") for r in results))
print("No T8-P8 in summary:", sum(not r["summary_positions"] for r in results))
print("Audit CSV:", OUTPUT)

for row in results:
    if row["status"] != "MATCH":
        print(row)
