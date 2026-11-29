"""Run the freeway simulations and verification used by the final paper."""
import argparse
import json
from pathlib import Path

from freeway.run import run_experiments

ROOT = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    freeway = commands.add_parser("freeway", help="run paired freeway cases and export logs")
    freeway.add_argument("--config", type=Path, default=ROOT / "freeway/configs/default.json")
    freeway.add_argument("--output", type=Path, default=ROOT / "results/freeway")
    check = commands.add_parser("check", help="verify the freeway simulation")
    check.add_argument("branch", choices=["freeway"])
    args = parser.parse_args()

    if args.command == "check":
        if not __debug__:
            parser.error("Verification uses assertions. Run Python without -O.")
        from freeway.verify import verify

        return 0 if verify() else 1

    config = json.loads(args.config.read_text(encoding="utf-8"))
    run_experiments(config, args.output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
