import subprocess
import sys
from pathlib import Path


def contains_in_order(log, events):
    for event in events:
        _, found, log = log.partition(event)
        if not found:
            return False
    return True


def check_paths(runs, target, workers, outcome):
    for base, race in (workers, workers[::-1]):
        serial = f"{target}_verify_check__{base}_run_then_{race}_run"
        if "completed successfully" not in runs.get(serial, ""):
            print(f"[ FAIL ] expected {serial} to complete successfully", file=sys.stderr)
            return False

        point = "inode.write [branch 0, before action 2]"
        events = (
            f"[ RACE ] after {point}", f"{race}.run entering ..",
            f'[ YIELD ] breakhop in ObjectFlow "{race}"', f"[ RESUME ] after {point}",
            "spinlock.release exited!", "spinlock.acquire exited!", f"{race}.run exited!",
            "verify.check entering ..", outcome,
        )
        prefix = f"{serial}__race_{race}_run__"
        if not any(contains_in_order(log, events) for name, log in runs.items() if name.startswith(prefix)):
            print(f"[ FAIL ] expected {race} to wait for {base}'s lock and reach {outcome!r}", file=sys.stderr)
            return False
    return True


def main():
    programs = [Path(arg) for arg in sys.argv[1:]]
    project = Path(__file__).resolve().parents[2]
    manifest = programs[0].parent.parent / "main" / "results.json"
    result = subprocess.run(
        [sys.executable, "-B", project / "translator/run_programs.py", "test", manifest, *programs],
        stdout=subprocess.PIPE, text=True, check=False,
    )
    print(result.stdout, end="")
    if result.returncode:
        return result.returncode

    runs = dict(run.split("\n", 1) for run in result.stdout.split("[ RUN  ] ")[1:])
    if not check_paths(runs, "file_write", ("worker1", "worker2"), "completed successfully"):
        return 1
    if not check_paths(
        runs, "file_write_offset_outside_lock", ("offset_worker1", "offset_worker2"),
        "condition: writtenOffset == expectedLen",
    ):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
