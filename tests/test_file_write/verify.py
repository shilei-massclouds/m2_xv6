import subprocess
import sys
from pathlib import Path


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
    for base, race in (("worker1", "worker2"), ("worker2", "worker1")):
        serial = f"file_write_verify_check__{base}_run_then_{race}_run"
        if "completed successfully" not in runs.get(serial, ""):
            print(f"[ FAIL ] expected {serial} to complete successfully", file=sys.stderr)
            return 1
        races = [log for name, log in runs.items() if name.startswith(f"{serial}__race_{race}_run__")]
        point = "inode.write [branch 0, before action 2]"
        lock_events = (
            f"[ RACE ] after {point}", f'{race}.run entering ..',
            f'[ YIELD ] breakhop in ObjectFlow "{race}"', f"[ RESUME ] after {point}",
            "spinlock.release exited!", "spinlock.acquire exited!", f"{race}.run exited!",
            "verify.check entering ..", "condition: writtenOffset == expectedLen",
        )
        for log in races:
            offset = 0
            for event in lock_events:
                offset = log.find(event, offset)
                if offset < 0:
                    break
                offset += len(event)
            else:
                break
        else:
            print(f"[ FAIL ] expected {race} to yield, acquire the released lock, and finish", file=sys.stderr)
            return 1
        point = "file.write [branch 0, before action 4]"
        for log in races:
            if f"[ RACE ] after {point}" not in log:
                continue
            events = (
                "verify.start exited!", f"{base}.run entering ..", f"[ RACE ] after {point}",
                f"{race}.run entering ..", f"{race}.run exited!", f"[ RESUME ] after {point}",
                f"{base}.run exited!", "verify.check entering ..",
                "received expected error: verify.check: branch 0 ensures failed",
                "condition: writtenOffset == expectedLen",
            )
            positions = [log.find(event) for event in events]
            if -1 not in positions and positions == sorted(positions) and all(log.count(e) == 1 for e in events):
                break
        else:
            print(f"[ FAIL ] expected {race} to interrupt {base} before the offset update", file=sys.stderr)
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
