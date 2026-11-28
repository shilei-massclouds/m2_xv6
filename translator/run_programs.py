"""Run derived programs and count the results reported by their entry points."""

import argparse
import json
import os
import subprocess
import sys
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory


def run_programs(mode, manifest, programs):
    targets = manifest["entries"]
    expected = manifest["expected"]
    counts = {target: Counter() for target in expected}
    label = "OK" if mode == "run" else "PASS"
    with TemporaryDirectory(prefix="m2-xv6-results-") as directory:
        result_file = Path(directory) / "result"
        env = {**os.environ, "M2_XV6_RESULT_FILE": str(result_file)}
        for program in programs:
            name = program.name
            target = targets[name]
            print(f"\n[ RUN  ] {name}", flush=True)
            result_file.unlink(missing_ok=True)
            try:
                status = subprocess.run([program], env=env, check=False).returncode
            except OSError as error:
                print(f"[ FAIL ] {name}: {error}", file=sys.stderr)
                return 1
            if status:
                print(f"[ FAIL ] {name} (exit {status})", file=sys.stderr)
                return status if status > 0 else 128 - status

            outcome = result_file.read_text(encoding="utf-8") if result_file.is_file() else ""
            if outcome == "skip":
                counts[target]["skip"] += 1
                continue
            if not outcome.isdecimal() or int(outcome) >= len(expected[target]):
                print(f"[ FAIL ] {name}: no valid result reported", file=sys.stderr)
                return 1
            counts[target][int(outcome)] += 1
            print(f"[ {label:<4} ] {name}", flush=True)

    for target, alternatives in expected.items():
        print(f"\nSummary ({target})")
        for index, fragment in enumerate(alternatives):
            result = "Ok" if fragment is None else f"Err({json.dumps(fragment, ensure_ascii=False)})"
            print(f"  {result}: {counts[target][index]}")
        if counts[target]["skip"]:
            print(f"  Skipped: {counts[target]['skip']}")
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("run", "test"))
    parser.add_argument("manifest", type=Path)
    parser.add_argument("programs", nargs="+", type=Path)
    args = parser.parse_args()
    manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    return run_programs(args.mode, manifest, args.programs)


if __name__ == "__main__":
    sys.exit(main())
