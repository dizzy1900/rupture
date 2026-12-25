"""Run the audit from the repository root::

    uv run python -m rupture.pipelines.regional_mc_audit build-california --raw RAW --out CALIFORNIA
    uv run python -m rupture.pipelines.regional_mc_audit measure --nepal DIR --turkiye DIR \\
        --california CALIFORNIA --raw RAW --out reports/regional-mc-audit.json
    uv run python -m rupture.reporting.regional_mc_audit

The first verb and the ComCat counts of the second use the network; both keep what they fetched
under ``RAW``. The built catalogues are not in git.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from rupture.adapters.sources.regions import load_region
from rupture.pipelines.regional_mc_audit.measure import measure, write
from rupture.pipelines.regional_mc_audit.network import build_california, comcat_counts

REGIONS_DIR = Path("data/regions")


def main() -> int:
    parser = argparse.ArgumentParser(description="Audit the published regional Mc values.")
    sub = parser.add_subparsers(dest="verb", required=True)
    build = sub.add_parser("build-california", help="rebuild the California catalogue (network)")
    run = sub.add_parser("measure", help="measure everything and write the evidence JSON")
    for name in ("nepal", "turkiye", "california"):
        run.add_argument(f"--{name}", type=Path, required=True, help="built catalogue directory")
    for verb in (build, run):
        verb.add_argument("--raw", type=Path, required=True, help="cache of raw responses")
        verb.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    california = load_region(REGIONS_DIR, "california")
    if args.verb == "build-california":
        notes = build_california(california, args.raw, args.out)
        sys.stdout.write("".join(f"{note}\n" for note in notes))
    else:
        catalogues = {
            "nepal-himalaya": args.nepal,
            "turkiye-eaf": args.turkiye,
            "california": args.california,
        }
        write(measure(catalogues, comcat_counts(california, args.raw)), args.out)
        sys.stdout.write(f"wrote {args.out}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
