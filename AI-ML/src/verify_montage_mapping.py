from pathlib import Path

root = Path(r"D:\SeizureIQ\AI-ML\datasets\raw\chbmit-1.0.0")

checks = [
    ("chb12", "chb12_32.edf"),
    ("chb15", "chb15_02.edf"),
]

for patient, filename in checks:
    summary = root / patient / f"{patient}-summary.txt"
    lines = summary.read_text(encoding="latin-1").splitlines()

    target = next(
        (i for i, line in enumerate(lines)
         if line.strip() == f"File Name: {filename}"),
        None
    )

    print(f"\n========== {filename} ==========")

    if target is None:
        print("Recording not found in summary")
        continue

    starts = [
        i for i in range(target)
        if lines[i].strip() == "Channels changed:"
    ]

    if starts:
        start = starts[-1]
    else:
        start = 0

    for line in lines[start:min(target + 4, len(lines))]:
        print(line)
