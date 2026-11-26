"""Plan and render the executable targets described by an entry specification."""

import re
from dataclasses import dataclass
from json import loads

from .haskell import constant_expression, haskell_string, load_template
from .spec import METHOD_NAME, OBJECT_CALL, STRING, call_arguments, module_name, visible_enums

FLOW = re.compile(rf"{METHOD_NAME}:\s*{METHOD_NAME}")
ENTRY_TARGET = re.compile(r"([A-Za-z0-9_][A-Za-z0-9_-]*):")


@dataclass
class EntryCall:
    module: str
    binding: str
    arguments: list[str]
    returns_unit: bool
    uses_enums: bool


@dataclass
class EntryProgram:
    contention_vector: str
    calls: tuple[EntryCall, ...]
    result_check: str = ""


def entry_targets(source, lines):
    if (
        lines
        and lines[0].indent == 0
        and lines[0].text.startswith("contention_vector:")
    ):
        return {"hello": (0, lines)}

    targets = {}
    block = None
    for line in lines:
        if line.indent and block is not None:
            block.append(line)
            continue
        header = ENTRY_TARGET.fullmatch(line.text)
        if line.indent or not header:
            raise ValueError(
                f"{source}:{line.number}: expected a target name followed by ':'"
            )
        name = header[1]
        if name in targets:
            raise ValueError(f"{source}:{line.number}: duplicate target {name}")
        block = []
        targets[name] = (4, block)
    if not targets:
        raise ValueError(f"{source}: expected at least one target")
    return targets


def result_expectation(source, line):
    if re.fullmatch(r"expect_result:\s*Ok", line.text):
        return "Ok"
    match = re.fullmatch(rf"expect_result:\s*Err\(\s*({STRING})\s*\)", line.text)
    if match:
        try:
            message = loads(match[1])
        except ValueError as error:
            raise ValueError(
                f"{source}:{line.number}: invalid error message string"
            ) from error
        if message:
            return f"(Err {haskell_string(message)})"
    raise ValueError(
        f'{source}:{line.number}: expected expect_result: Ok or Err("nonempty message")'
    )


def resolve_entry_call(source, number, target, method, parameters, imports, objects):
    if target not in imports:
        raise ValueError(
            f"{source}:{number}: entry object {target} needs a direct import"
        )
    spec = objects[target]
    operation = spec.operations.get(method)
    if operation is None:
        raise ValueError(
            f"{source}:{number}: unknown entry operation {target}.{method}"
        )
    args = call_arguments(source, number, parameters)
    if len(args) != len(operation.arguments):
        raise ValueError(
            f"{source}:{number}: {target}.{method} expects {len(operation.arguments)} arguments"
        )
    enums = visible_enums(objects[name] for name in imports) if args else {}
    return EntryCall(
        module_name(spec.source),
        f"{target}_{method}",
        [constant_expression(source, number, arg, enums, "Gv.") for arg in args],
        operation.result.name == "()",
        bool(enums),
    )


def flow_paths(source, flows, indentation, root, invocation, imports, objects):
    calls = {root: invocation}
    children = {}
    locations = {}
    for line in flows:
        flow = FLOW.fullmatch(line.text)
        if line.indent != indentation or not flow:
            raise ValueError(
                f"{source}:{line.number}: expected an indented object.operation: object.operation"
            )
        child = flow[1], flow[2]
        parent = flow[3], flow[4]
        if child == root:
            raise ValueError(f"{source}:{line.number}: entry cannot depend on another operation")
        if child in calls:
            raise ValueError(f"{source}:{line.number}: duplicate dependency for {'.'.join(child)}")
        calls[child] = resolve_entry_call(source, line.number, *child, "", imports, objects)
        children.setdefault(parent, []).append(child)
        locations[child] = line.number

    for parent, dependents in children.items():
        if parent not in calls:
            raise ValueError(
                f"{source}:{locations[dependents[0]]}: {'.'.join(parent)} is not in the entry tree"
            )

    paths = {root: (invocation,)}
    pending = [root]
    while pending:
        parent = pending.pop()
        for child in children.get(parent, ()):
            paths[child] = (*paths[parent], calls[child])
            pending.append(child)

    for node in calls:
        if node not in paths:
            raise ValueError(
                f"{source}:{locations[node]}: dependency cycle disconnected from entry at {'.'.join(node)}"
            )
    return [paths[node] for node in calls if node not in children]


def entry_programs(source, lines, imports, objects):
    targets = entry_targets(source, lines)
    programs = {}
    for name, (indentation, block) in targets.items():
        if len(block) < 2:
            raise ValueError(f"{source}: target {name} needs contention_vector and entry")
        cv, entry, *tail = block
        initializer = re.fullmatch(r"contention_vector:\s*(zeroCV)", cv.text)
        if cv.indent != indentation or not initializer:
            raise ValueError(f"{source}:{cv.number}: expected contention_vector: zeroCV")
        call = re.fullmatch(rf"entry:\s*{OBJECT_CALL.pattern}", entry.text)
        if entry.indent != indentation or not call:
            raise ValueError(
                f"{source}:{entry.number}: expected entry: object.operation(...)"
            )
        target, method, parameters = call.groups()
        invocation = resolve_entry_call(
            source, entry.number, target, method, parameters, imports, objects
        )
        contention_vector = initializer[1]

        expected = ""
        if tail and tail[-1].indent == indentation and tail[-1].text.startswith("expect_result:"):
            expected = result_expectation(source, tail.pop())

        flows = []
        if tail:
            header, *flows = tail
            if header.indent != indentation or header.text != "flows:":
                raise ValueError(f"{source}:{header.number}: expected flows: or expect_result:")
            if not flows:
                raise ValueError(f"{source}:{header.number}: flows needs at least one declaration")

        paths = flow_paths(
            source, flows, indentation + 4, (target, method), invocation, imports, objects
        )
        for path in paths:
            program_name = name
            result_name = f"{target}.{method}({parameters})"
            if len(path) > 1:
                base = f"{name}_{path[-1].binding}"
                program_name = base
                suffix = 2
                while program_name in targets or program_name in programs:
                    program_name = f"{base}_{suffix}"
                    suffix += 1
                result_name = program_name
            result_check = f"checkResult {haskell_string(result_name)} {expected}" if expected else ""
            programs[program_name] = EntryProgram(contention_vector, path, result_check)
    return programs


def translate_main(source, program):
    imports = {}
    for call in program.calls:
        imports.setdefault(call.module, set()).add(call.binding)
    qualified = "qualified " if len(imports) > 1 else ""
    operation_imports = "\n".join(
        f"import {qualified}{module} ({', '.join(sorted(bindings))})"
        for module, bindings in imports.items()
    )
    invocations = []
    for call in program.calls:
        invocation = f"{call.module}.{call.binding}" if qualified else call.binding
        if call.arguments:
            arguments = " ".join(f"({argument})" for argument in call.arguments)
            invocation = f"({invocation} {arguments})"
        invocations.append(invocation)
    entry = invocations[0] if len(invocations) == 1 else f"({' >> '.join(invocations)})"
    returns_unit = program.calls[-1].returns_unit
    uses_enums = any(call.uses_enums for call in program.calls)
    return load_template("main").substitute(
        source=source.name,
        operation_imports=operation_imports,
        entry=entry,
        contention_vector=program.contention_vector,
        enum_import="import qualified Gv\n" if uses_enums else "",
        void_import="" if returns_unit else "import Control.Monad (void)\n",
        void_call="" if returns_unit else "void $ ",
        result_imports="ExpectedResult(..), checkResult" if program.result_check else "runEntry",
        run_entry=program.result_check or "runEntry",
    )
