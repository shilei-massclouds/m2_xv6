import subprocess
import sys
from pathlib import Path


def main():
    programs = [Path(arg) for arg in sys.argv[1:]]
    points = {
        program.name.split("__in_", 1)[1]
        for program in programs if "__before_action_" in program.name
    }
    expected_points = {
        f"{flow}_flow_increment__branch_0__before_action_{action}"
        for flow in ("base", "race") for action in (2, 3)
    }
    if points != expected_points:
        print(f"[ FAIL ] expected {sorted(expected_points)}, got {sorted(points)}", file=sys.stderr)
        return 1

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
    for program in programs:
        name = program.name
        if "__before_action_" not in name:
            continue
        boundary, action = name.rsplit("__before_action_", 1)
        flow = boundary.rsplit("__in_", 1)[1].removesuffix("_increment__branch_0")
        point = f"{flow}.increment [branch 0, before action {action}]"
        outcome = (
            "received expected error: adder.check: branch 0 ensures failed"
            if action == "2" else "completed successfully"
        )
        run = runs.get(name, "")
        if f"[ RESUME ] after {point}" not in run or outcome not in run:
            print(f"[ FAIL ] {name}: did not resume with the expected result", file=sys.stderr)
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
