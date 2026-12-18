"""Plan one immutable matrix and run one isolated worker per matrix entry."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
from tempfile import TemporaryDirectory

ID = re.compile("[a-z0-9][a-z0-9_-]{0,63}")
INBOX = Path("inbox/current.json")
OUT = Path("output/batch")
LAYOUT = {
    ".mp4": "video",
    "-cover.jpg": "miniatures",
    "-profile.jpg": "miniatures",
    "-description.txt": "textes",
    "-sources.txt": "textes",
    ".jpg": "rapports",
    "-qa.json": "rapports",
}


def identifier(value):
    if not isinstance(value, str) or not ID.fullmatch(value):
        raise ValueError("Identifiant invalide")
    return value


def read(path):
    def unique(pairs):
        data = dict(pairs)
        if len(data) != len(pairs):
            raise ValueError("Clé dupliquée")
        return data

    if path.is_symlink() or path.stat().st_size > 4_000_000:
        raise ValueError("Fichier de lot interdit ou trop volumineux")
    return json.loads(path.read_text(), object_pairs_hook=unique)


def fingerprint(data):
    return hashlib.sha256(
        json.dumps(data, sort_keys=True, ensure_ascii=False).encode()
    ).hexdigest()


def plan(names="", only="", benchmark=0):
    if benchmark:
        if benchmark not in (1, 3, 5) or names or only:
            raise ValueError("Mesure dédiée attendue")
        # The same reference is deliberately replayed. Never export these copies.
        source = read(Path("episodes/chile-miners-2010.json"))
        items = [
            dict(source, id=f"bench-{benchmark}-{n + 1}") for n in range(benchmark)
        ]
    elif names:
        items = [n.strip() for n in names.split(",")]
    else:
        batch = read(INBOX)
        if not isinstance(batch, dict) or set(batch) != {"episodes"}:
            raise ValueError("Lot attendu avec une seule clé episodes")
        items = batch["episodes"]
    if not isinstance(items, list) or not 1 <= len(items) <= 30:
        raise ValueError("Lot de 1 à 30 épisodes attendu")
    ids = set()
    jobs = {}
    seen = set()
    for entry in items:
        if isinstance(entry, str):
            entry = read(Path("episodes") / (identifier(entry) + ".json"))
        if not isinstance(entry, dict):
            raise ValueError("Manifeste attendu")
        key = identifier(entry.get("id"))
        if key in ids:
            raise ValueError("ID en double : " + key)
        ids.add(key)
        if only and key != only:
            continue
        paragraphs = entry.get("paragraphs")
        if (
            isinstance(paragraphs, list)
            and paragraphs
            and all(isinstance(p, dict) for p in paragraphs)
        ):
            narration = " ".join(str(p.get("text", "")) for p in paragraphs)
            content = fingerprint(" ".join(narration.casefold().split()))
            if narration.strip() and content in seen and not benchmark:
                raise ValueError("Même narration sous plusieurs identifiants")
            seen.add(content)
        jobs[key] = entry
    if not jobs:
        raise ValueError("Épisode absent")
    return jobs


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def organize(raw, target, key):
    # Nothing becomes exportable before the entire bundle passes validation.
    paths = {
        str(Path(folder) / (key + suffix)): raw / (key + suffix)
        for suffix, folder in LAYOUT.items()
    }
    qa = read(raw / (key + "-qa.json"))
    if qa["id"] != key or qa["quality"]["sha256"] != sha(raw / (key + ".mp4")):
        raise ValueError("Film différent du rapport QA")
    checks = {k: sha(p) for k, p in paths.items()}
    for name, p in paths.items():
        dest = target / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        p.rename(dest)
    return checks


def usage():
    import resource  # Linux render workers only. OAuth setup also runs on Windows.

    own = resource.getrusage(resource.RUSAGE_SELF)
    children = resource.getrusage(resource.RUSAGE_CHILDREN)
    return (
        own.ru_utime + children.ru_utime,
        own.ru_stime + children.ru_stime,
        max(own.ru_maxrss, children.ru_maxrss),
    )


def worker(entry, benchmark=0):
    key = identifier(entry["id"])
    target = OUT / key
    target.parent.mkdir(parents=True, exist_ok=True)
    stats = Path("output/metrics")
    stats.mkdir(parents=True, exist_ok=True)
    metrics = dict(
        id=key,
        manifest=fingerprint(entry),
        benchmark=benchmark,
        status="failed",
        started=datetime.now(timezone.utc).isoformat(),
        attempts=0,
    )
    start = time.monotonic()
    try:
        if target.exists():
            receipt = read(target / "checksums.json")
            expected = {str(Path(folder) / (key + s)) for s, folder in LAYOUT.items()}
            if (
                receipt["manifest"] != metrics["manifest"]
                or set(receipt["files"]) != expected
                or any(sha(target / k) != v for k, v in receipt["files"].items())
            ):
                raise ValueError("Sortie existante différente, choisir un nouvel ID")
            metrics.update(status="reused")
            return
        with TemporaryDirectory(dir=OUT) as tmp:
            work = Path(tmp)
            manifest = work / "episode.json"
            manifest.write_text(json.dumps(entry, ensure_ascii=False))
            raw = work / "raw"
            for attempt in (1, 2):
                metrics["attempts"] = attempt
                proc = subprocess.run(
                    [sys.executable, "-m", "v3", str(manifest), "--output", str(raw)],
                    timeout=2400,
                )
                if proc.returncode == 0:
                    break
                # Only a transient I/O failure is eligible for a second render.
                if proc.returncode != 75 or attempt == 2:
                    raise RuntimeError(f"Échec du rendu {key}, code {proc.returncode}")
                time.sleep(3)
            bundle = work / "bundle"
            checks = organize(raw, bundle, key)
            (bundle / "checksums.json").write_text(
                json.dumps(dict(manifest=metrics["manifest"], files=checks), indent=2)
            )
            metrics["bytes"] = sum((bundle / k).stat().st_size for k in checks)
            metrics["video_sha256"] = checks[f"video/{key}.mp4"]
            if entry.get("version") == 4:
                # STORE artifact overhead + checksum receipt, conservative 100 KB reserve.
                if metrics["bytes"] + (bundle/"checksums.json").stat().st_size + 100_000 >= 49_000_000:
                    raise ValueError("Bundle V4 trop lourd pour Drive : sortie non publiée")
            bundle.rename(target)
            metrics["status"] = "success"
    finally:
        user, system, rss = usage()
        metrics.update(
            seconds=round(time.monotonic() - start, 2),
            cpu_user_s=round(user, 2),
            cpu_system_s=round(system, 2),
            peak_process_kib=rss,
            finished=datetime.now(timezone.utc).isoformat(),
        )
        (stats / (key + ".json")).write_text(json.dumps(metrics, indent=2))
        summary = os.environ.get("GITHUB_STEP_SUMMARY")
        if summary:
            with open(summary, "a") as f:
                print(
                    f"**{key}** · {metrics['status']} · {metrics['seconds']} s · CPU {user + system:.1f} s · pic par processus {rss / 1024:.1f} Mio · {metrics['attempts']} tentative(s)",
                    file=f,
                )


def run_local(jobs, parallel):
    # Copy the validated plan once, so an edit during a batch cannot change a queued episode.
    from .summary import summarize

    def launch(item):
        key, entry = item
        return subprocess.run(
            [sys.executable, "-m", "v3.batch", "isolated", "--id", key],
            input=json.dumps(entry).encode(),
            env={**os.environ, "V3_SHARED_CACHE": "1"},
        ).returncode

    with ThreadPoolExecutor(max_workers=parallel) as pool:
        results = list(pool.map(launch, jobs.items()))
    rows = [
        read(p)
        for key in jobs
        if (p := Path("output/metrics") / (key + ".json")).is_file()
    ]
    print(summarize(rows, list(jobs)))
    if any(results):
        raise SystemExit(1)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["plan", "worker", "run", "isolated"])
    parser.add_argument("--names", default=os.getenv("NAMES", ""))
    parser.add_argument("--only", default=os.getenv("ONLY", ""))
    parser.add_argument("--benchmark", type=int, default=int(os.getenv("BENCH") or 0))
    parser.add_argument("--id", default=os.getenv("EPISODE_ID"))
    parser.add_argument("--parallel", type=int, choices=(1, 2, 3), default=3)
    args = parser.parse_args()
    if args.action == "isolated":
        entry = json.load(sys.stdin)
        if entry["id"] != args.id:
            raise ValueError("ID de tâche différent")
        worker(entry)
        return
    jobs = plan(args.names, args.only, args.benchmark)
    if args.action == "run":
        if args.benchmark:
            parser.error("Mesure dédiée via GitHub uniquement")
        run_local(jobs, args.parallel)
    elif args.action == "plan":
        matrix = json.dumps(list(jobs), separators=(",", ":"))
        print(matrix)
        if "GITHUB_OUTPUT" in os.environ:
            with open(os.environ["GITHUB_OUTPUT"], "a") as f:
                print("ids=" + matrix, file=f)
    else:
        worker(jobs[identifier(args.id)], args.benchmark)


if __name__ == "__main__":
    main()
