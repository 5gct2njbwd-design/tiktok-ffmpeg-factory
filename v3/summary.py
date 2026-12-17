"""Aggregate actual render intervals. Queue and setup time are deliberately excluded."""

from datetime import datetime
import json
import os
from pathlib import Path
from .batch import identifier, read


def summarize(rows, expected):
    by_id = {identifier(r["id"]): r for r in rows}
    lines = [
        "| Épisode | Statut | Essais | Durée (s) | CPU (s) | Pic processus (Mio) | Sortie (Mo) |",
        "|---|---|---:|---:|---:|---:|---:|",
    ]
    events = []
    cpu = 0
    failed = []
    for key in expected:
        identifier(key)
        r = by_id.get(key)
        if not r:
            failed.append(key)
            lines.append(f"| {key} | Non mesuré | — | — | — | — | — |")
            continue
        if r["status"] != "success" and r["status"] != "reused":
            failed.append(key)
        duration = r["cpu_user_s"] + r["cpu_system_s"]
        cpu += duration
        events.extend(
            [
                (datetime.fromisoformat(r["started"]), 1),
                (datetime.fromisoformat(r["finished"]), -1),
            ]
        )
        lines.append(
            f"| {key} | {r['status']} | {r['attempts']} | {r['seconds']:.1f} | {duration:.1f} | {r['peak_process_kib'] / 1024:.1f} | {r.get('bytes', 0) / 1e6:.1f} |"
        )
    if events:
        active = peak = 0
        for _, delta in sorted(events):
            active += delta
            peak = max(active, peak)
        elapsed = (max(events)[0] - min(events)[0]).total_seconds()
        lines += [
            "",
            f"Fenêtre des rendus {elapsed:.1f} s · CPU cumulé {cpu:.1f} s · simultanéité observée {peak}",
        ]
    if failed:
        lines += ["", "À relancer individuellement avec only_id · " + ", ".join(failed)]
    return "\n".join(lines) + "\n"


def main():
    by_id = {}
    paths = sorted(
        Path("measures").glob("mesures-*/*.json"),
        key=lambda p: int(p.parent.name.rsplit("-", 1)[1]),
    )
    for p in paths:
        r = read(p)
        by_id[r["id"]] = r
    result = summarize(by_id.values(), json.loads(os.environ["PLANNED_IDS"]))
    print(result)
    with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as f:
        f.write(result)


if __name__ == "__main__":
    main()
