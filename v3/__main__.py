import argparse
import logging
from pathlib import Path
from tempfile import TemporaryDirectory
from .delivery import cover, deliver
from .manifest import load
from .renderer import prepare, film


def main():
    parser = argparse.ArgumentParser(description="Un manifeste, un épisode")
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--check", action="store_true", help="Prévol sans synthèse")
    parser.add_argument("--output", type=Path, default=Path("output/v3"))
    args = parser.parse_args()
    ep = load(args.manifest)
    logging.basicConfig(level=logging.INFO)
    args.output.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=args.output) as folder:
        work = Path(folder)
        media = prepare(ep, work)
        art = cover(ep, media, work)
        if args.check:
            print(ep.id, "Prévol réussi", art)
            return
        tl, stats = film(ep, work, media)
        deliver(ep, work, media, tl, stats, art, args.output)


if __name__ == "__main__":
    from .remote import TemporaryDownload

    try:
        main()
    except TemporaryDownload as exc:
        logging.warning("%s", exc)
        raise SystemExit(75) from None
