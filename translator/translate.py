"""Command-line entry point for the specification translator."""

import argparse
import sys
from json import dumps
from os.path import relpath
from pathlib import Path

if not __package__:
    # Support running this file directly as well as running it with -m.
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    __package__ = "translator"

from .entry import entry_programs, translate_main
from .haskell import translate, translate_global
from .interleave import higher_order_programs, interleaved_programs, joined_insertions
from .spec import load_objects, parse_spec, read_spec


def make_dependencies(objects, orders):
    dependencies = {spec.source for spec in objects.values()}
    dependencies.update(spec.parent for spec in objects.values() if spec.parent is not None)
    sources = " ".join(sorted(relpath(path) for path in dependencies))
    modules = " ".join(f"{name}.hs" for name in objects)
    # Empty rules let Make refresh the import list when a dependency is removed.
    removed_sources = f"\n{sources}:\n" if sources else ""
    order_numbers = " ".join(str(order) for order in orders)
    targets = "".join(f"PROGRAMS{order} := {' '.join(plans)}\n" for order, plans in orders.items())
    return (
        f"IMPORTED_SPECS := {sources}\nOBJECT_MODULES := {modules}\n"
        f"PROGRAM_ORDERS := {order_numbers}\n{targets}{removed_sources}"
    )


def result_manifest(programs, interleaved, higher, joined):
    entries = {name: program.target for name, program in programs.items()}
    entries.update((name, plan.base.target) for name, plan in interleaved.items())
    for plans in higher.values():
        entries.update((name, plan.insertion.base.target) for name, plan in plans.items())
    for plans in joined.values():
        entries.update((name, plan.base.target) for name, plan in plans.items())
    expected = {program.target: program.expected_results or (None,) for program in programs.values()}
    return dumps({"entries": entries, "expected": expected}, indent=2) + "\n"


def main():
    parser = argparse.ArgumentParser(
        description="Translate an object specification to Haskell."
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--project", action="store_true", help="generate the project from main.spec"
    )
    mode.add_argument(
        "--make-deps", action="store_true", help="list imported specifications for Make"
    )
    parser.add_argument("source", type=Path)
    parser.add_argument(
        "output",
        type=Path,
        nargs="?",
        help="output file, or output directory in project mode (default: build/main beside the entry spec)",
    )
    args = parser.parse_args()
    if not args.project and args.output is None:
        parser.error("an output path is required")
    try:
        if args.project or args.make_deps:
            source = args.source.resolve()
            imports, lines = read_spec(source)
            objects = load_objects(imports)
            programs = entry_programs(source, lines, imports, objects)
            interleaved = interleaved_programs(programs, objects)
            higher = higher_order_programs(programs, interleaved, objects)
            used_names = set(programs) | set(interleaved)
            for plans in higher.values():
                used_names.update(plans)
            joined, hooked_calls = joined_insertions(programs, used_names, objects)
            orders = {1: programs, 2: interleaved, **higher}
            for order, plans in joined.items():
                orders[order] = {**orders.get(order, {}), **plans}
            orders = {order: orders[order] for order in sorted(orders) if orders[order]}
            if args.make_deps:
                args.output.write_text(
                    make_dependencies(objects, orders), encoding="utf-8"
                )
            else:
                files = {
                    "gv.hs": translate_global(source, objects),
                    "results.json": result_manifest(programs, interleaved, higher, joined),
                    **{
                        f"{name}.hs": translate(spec, objects, hooked_calls)
                        for name, spec in objects.items()
                    },
                    **{
                        f"entries1/{name}.hs": translate_main(source, name, program)
                        for name, program in programs.items()
                    },
                    **{
                        f"entries2/{name}.hs": translate_main(source, name, plan.base, plan)
                        for name, plan in interleaved.items()
                    },
                    **{
                        f"entries{order}/{name}.hs": translate_main(source, name, plan.base, joined=plan)
                        for order, plans in joined.items() for name, plan in plans.items()
                    },
                    **{
                        f"entries{order}/{name}.hs": translate_main(source, name, plan.insertion.base, plan.insertion, plan)
                        for order, plans in higher.items() for name, plan in plans.items()
                    },
                }
                output_dir = args.output or source.parent / "build" / "main"
                for name, code in files.items():
                    path = output_dir / name
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_text(code, encoding="utf-8")
        else:
            code = translate(parse_spec(args.source))
            args.output.write_text(code, encoding="utf-8")
    except (OSError, ValueError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
