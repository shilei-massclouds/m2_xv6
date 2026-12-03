import subprocess
import sys
from pathlib import Path


def main():
    programs = [Path(arg) for arg in sys.argv[1:]]
    project = Path(__file__).resolve().parents[2]
    main_dir = programs[0].parent.parent / "main"
    result = subprocess.run(
        [sys.executable, "-B", project / "translator/run_programs.py", "test", main_dir / "results.json", *programs],
        stdout=subprocess.PIPE, text=True, check=False,
    )
    print(result.stdout, end="")
    if result.returncode:
        return result.returncode

    successes = {
        line.removesuffix(": completed successfully") for line in result.stdout.splitlines()
        if line.endswith(": completed successfully")
    }
    built = {program.name for program in programs}
    candidates = {
        order: built & {source.stem for source in (main_dir / f"entries{order}").glob("*.hs")}
        for order in range(3, 6)
    }
    if not all(candidates.values()):
        print("[ FAIL ] expected programs at each order from three through five", file=sys.stderr)
        return 1
    if not candidates[5] & successes:
        print("[ FAIL ] fifth order did not produce the expected alternating writes", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
