import subprocess
import sys
from pathlib import Path


def contains_in_order(log, events):
    for event in events:
        _, found, log = log.partition(event)
        if not found:
            return False
    return True


def check_paths(runs, target, verifier, workers, *, early_release=False):
    for base, race in (workers, workers[::-1]):
        serial = f"{target}_{verifier}_check__{base}_run_then_{race}_run"
        if "completed successfully" not in runs.get(serial, ""):
            print(f"[ FAIL ] expected {serial} to complete successfully", file=sys.stderr)
            return False

        if early_release:
            point = "early_release_file.write [branch 0, before action 5]"
            events = (
                f"{base}.run entering ..", "inode[0].write exited!", "spinlock.release exited!",
                f"[ RACE ] after {point}", f"{race}.run entering ..", "spinlock.acquire exited!",
                f"{race}.run exited!", f"[ RESUME ] after {point}", f"{base}.run exited!",
                f"{verifier}.check entering ..", "condition: writtenOffset == expectedLen",
            )
        else:
            point = "inode.write [branch 0, before action 2]"
            events = (
                f"[ RACE ] after {point}", f"{race}.run entering ..",
                f'[ YIELD ] breakhop in ObjectFlow "{race}"', f"[ RESUME ] after {point}",
                "spinlock.release exited!", "spinlock.acquire exited!", f"{race}.run exited!",
                f"{verifier}.check entering ..", "completed successfully",
            )
        prefix = f"{serial}__race_{race}_run__"
        interleaved = [log for name, log in runs.items() if name.startswith(prefix)]
        if not any(contains_in_order(log, events) for log in interleaved):
            print(f"[ FAIL ] expected {race} to interrupt {base} at {point} and reach {events[-1]!r}", file=sys.stderr)
            return False

        if not early_release:
            resume = "file.write [branch 0, before action 6]"
            events = (
                f"[ RACE ] after {point}", f'[ YIELD ] breakhop in ObjectFlow "{race}"',
                "spinlock.release exited!", "spinlock.acquire exited!", "spinlock.release exited!",
                f"[ RACE ] after {resume}", f"[ RESUME ] after {resume}", "completed successfully",
            )
            if not any(contains_in_order(log, events) for log in interleaved):
                print(
                    f"[ FAIL ] expected {race} to reach the planned resumption after {base} releases the lock",
                    file=sys.stderr,
                )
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
    if not check_paths(runs, "file_write", "verify", ("worker1", "worker2")):
        return 1
    if not check_paths(
        runs, "file_write_early_release", "early_release_verify", ("offset_worker1", "offset_worker2"),
        early_release=True,
    ):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
