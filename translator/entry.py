"""Plan and render the executable targets described by an entry specification."""

import re
from dataclasses import dataclass
from json import loads

from .haskell import constant_expression, haskell_string, load_template
from .spec import (
    IDENTIFIER, METHOD_NAME, OBJECT_CALL, STRING, SpecType,
    call_arguments, module_name, visible_enums,
)

FLOW = re.compile(rf"({IDENTIFIER})(\.curr_proc)?\.({IDENTIFIER}):\s*{METHOD_NAME}")
ENTRY_TARGET = re.compile(r"([A-Za-z0-9_][A-Za-z0-9_-]*):")


@dataclass
class EntryCall:
    module: str
    binding: str
    label: str
    arguments: list[str]
    returns_unit: bool
    uses_enums: bool
    has_nexthop: bool
    current_proc_cpu: str | None = None
    flow_name: str | None = None


@dataclass
class FlowSegment:
    call: EntryCall
    boundary: str | None = None


@dataclass
class EntryProgram:
    segments: tuple[FlowSegment, ...]
    recursion_limit: int
    result_check: str = ""


def entry_targets(source, lines):
    if (
        lines
        and lines[0].indent == 0
        and lines[0].text.startswith(("contention_vector:", "entry:"))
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
    if spec.instance != "singleton":
        raise ValueError(f"{source}:{number}: {target} has no singleton instance")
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
        f"{target}.{method}",
        [constant_expression(source, number, arg, enums, "Gv.") for arg in args],
        operation.result.name == "()",
        bool(enums),
        operation.has_nexthop,
        flow_name=target if spec.initial_cv is not None else None,
    )


def resolve_current_proc_call(source, number, cpu, method, parent, imports, objects):
    if cpu != parent:
        raise ValueError(f"{source}:{number}: {cpu}.curr_proc must follow a method on {cpu}")
    if cpu not in imports:
        raise ValueError(f"{source}:{number}: entry object {cpu} needs a direct import")
    cpu_spec = objects[cpu]
    field = cpu_spec.fields.get("curr_proc")
    if (
        cpu_spec.instance != "singleton"
        or field is None
        or field.kind != SpecType("Maybe", SpecType("ProcRef"))
    ):
        raise ValueError(f"{source}:{number}: {cpu}.curr_proc must be Maybe<ProcRef>")
    if "proc" not in cpu_spec.imports or "proc_allocator" not in cpu_spec.imports:
        raise ValueError(f"{source}:{number}: {cpu} must import proc and proc_allocator")
    proc = objects["proc"]
    operation = proc.operations.get(method)
    if proc.instance != "dynamic" or operation is None or operation.arguments:
        raise ValueError(f"{source}:{number}: expected a zero-argument method on a dynamic Proc")
    return EntryCall(
        module_name(proc.source), f"proc_{method}", f"{cpu}.curr_proc.{method}",
        [], True, False, False, current_proc_cpu=cpu,
    )


def flow_paths(source, flows, indentation, root, invocation, imports, objects):
    calls = {root: invocation}
    dependencies = {}
    for line in flows:
        flow = FLOW.fullmatch(line.text)
        if line.indent != indentation or not flow:
            raise ValueError(
                f"{source}:{line.number}: expected an indented object.operation or "
                "cpu.curr_proc.operation with an object.operation dependency"
            )
        target, current_proc, method = flow[1], flow[2], flow[3]
        child = target + (current_proc or ""), method
        parent = flow[4], flow[5]
        if child == root:
            raise ValueError(f"{source}:{line.number}: entry cannot depend on another operation")
        if child in calls:
            raise ValueError(f"{source}:{line.number}: duplicate dependency for {'.'.join(child)}")
        if current_proc:
            calls[child] = resolve_current_proc_call(
                source, line.number, target, method, parent[0], imports, objects,
            )
        elif child[0] == parent[0]:
            raise ValueError(f"{source}:{line.number}: use nexthop between methods of the same object")
        else:
            calls[child] = resolve_entry_call(source, line.number, *child, "", imports, objects)
        dependencies[child] = parent, line.number

    reachable = {}
    for start, call in calls.items():
        if call.current_proc_cpu:
            reachable[start] = {start: True}
            continue
        object_name, method = start
        operations = objects[object_name].operations
        methods = {}
        pending = [method]
        while pending:
            name = pending.pop()
            key = object_name, name
            if key in methods:
                continue
            branches = operations[name].branches
            methods[key] = any(branch.nexthop is None for branch in branches)
            pending.extend(branch.nexthop.text for branch in branches if branch.nexthop)
        reachable[start] = methods

    children = {}
    boundaries = {}
    for child, (parent, number) in dependencies.items():
        if parent in calls:
            start = parent
        else:
            candidates = [start for start, methods in reachable.items() if parent in methods]
            if len(candidates) != 1:
                message = "has multiple flow entries" if candidates else "is not in the entry tree"
                raise ValueError(f"{source}:{number}: {'.'.join(parent)} {message}")
            start = candidates[0]
        children.setdefault(start, []).append(child)
        boundaries.setdefault(start, set()).add(parent)

    paths = {root: ()}
    pending = [root]
    while pending:
        start = pending.pop()
        for child in children.get(start, ()):
            parent, _ = dependencies[child]
            segment = FlowSegment(calls[start], ".".join(parent))
            paths[child] = (*paths[start], segment)
            pending.append(child)

    programs = []
    for start, call in calls.items():
        if start not in paths:
            _, number = dependencies[start]
            raise ValueError(
                f"{source}:{number}: dependency cycle disconnected from entry at {'.'.join(start)}"
            )
        stops = boundaries.get(start, set())
        leaves = [key for key, terminal in reachable[start].items() if terminal and key not in stops]
        if leaves or not stops:
            leaf = leaves[0] if len(leaves) == 1 else start
            programs.append(("_".join(leaf).replace(".", "_"), (*paths[start], FlowSegment(call))))
    return programs


def entry_programs(source, lines, imports, objects):
    targets = entry_targets(source, lines)
    programs = {}
    for name, (indentation, block) in targets.items():
        if block and block[0].text.startswith("contention_vector:"):
            cv, *block = block
            if cv.indent != indentation or not re.fullmatch(r"contention_vector:\s*zeroCV", cv.text):
                raise ValueError(f"{source}:{cv.number}: expected contention_vector: zeroCV")
        if not block:
            raise ValueError(f"{source}: target {name} needs entry")
        entry, *tail = block
        call = re.fullmatch(rf"entry:\s*{OBJECT_CALL.pattern}", entry.text)
        if entry.indent != indentation or not call:
            raise ValueError(
                f"{source}:{entry.number}: expected entry: object.operation(...)"
            )
        target, method, parameters = call.groups()
        invocation = resolve_entry_call(
            source, entry.number, target, method, parameters, imports, objects
        )

        recursion_limit = 1
        if tail and tail[0].text.startswith("recursion_limit:"):
            limit = tail.pop(0)
            value = re.fullmatch(r"recursion_limit:\s*([1-9][0-9]*)", limit.text)
            if limit.indent != indentation or not value:
                raise ValueError(f"{source}:{limit.number}: expected recursion_limit: positive integer")
            recursion_limit = int(value[1])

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
        for leaf, path in paths:
            program_name = name
            result_name = f"{target}.{method}({parameters})"
            if flows:
                base = f"{name}_{leaf}"
                program_name = base
                suffix = 2
                while program_name in targets or program_name in programs:
                    program_name = f"{base}_{suffix}"
                    suffix += 1
                result_name = program_name
            result_check = f"checkResult {haskell_string(result_name)} {expected}" if expected else ""
            programs[program_name] = EntryProgram(path, recursion_limit, result_check)
    return programs


def translate_main(source, program):
    def needs_step(segment):
        return segment.call.has_nexthop and segment.boundary != segment.call.label

    follow_hops = any(needs_step(segment) for segment in program.segments)
    uses_current_proc = any(segment.call.current_proc_cpu for segment in program.segments)
    selects_flow = uses_current_proc or any(segment.call.flow_name for segment in program.segments)
    imports = {}
    for segment in program.segments:
        call = segment.call
        binding = f"{call.binding}'step" if needs_step(segment) else call.binding
        imports.setdefault(call.module, set()).add(binding)
    if uses_current_proc:
        imports.setdefault("ProcAllocator", set()).add("proc_allocator_get")
    qualified = "qualified " if len(imports) > 1 else ""
    operation_imports = "\n".join(
        f"import {qualified}{module} ({', '.join(sorted(bindings))})"
        for module, bindings in imports.items()
    )
    invocations = []
    for segment in program.segments:
        call = segment.call
        binding = f"{call.binding}'step" if needs_step(segment) else call.binding
        invocation = f"{call.module}.{binding}" if qualified else binding
        if call.arguments:
            arguments = " ".join(f"({argument})" for argument in call.arguments)
            invocation = f"({invocation} {arguments})"
        if call.current_proc_cpu:
            invocation = load_template("current-proc", fragment=True).substitute(
                cpu=call.current_proc_cpu, operation=invocation, label=haskell_string(call.label),
            )
        elif call.flow_name:
            invocation = f"(selectFlow (ObjectFlow {haskell_string(call.flow_name)}) >> {invocation})"
        if follow_hops:
            label = haskell_string(call.label)
            action = f"snd <$> {invocation}" if needs_step(segment) else f"Nothing <$ {invocation}"
            boundary = "Nothing"
            if segment.boundary is not None:
                boundary = f"Just {haskell_string(segment.boundary)}"
            invocation = f"(FlowStep {label} ({action}), {boundary})"
        invocations.append(invocation)
    if follow_hops:
        entry = f"(runFlow {program.recursion_limit} [{', '.join(invocations)}])"
    else:
        entry = invocations[0] if len(invocations) == 1 else f"({' >> '.join(invocations)})"
    returns_unit = follow_hops or program.segments[-1].call.returns_unit
    uses_enums = any(segment.call.uses_enums for segment in program.segments)
    hook_imports = []
    if follow_hops:
        hook_imports.extend(("FlowStep(..)", "runFlow"))
    if selects_flow:
        hook_imports.append("selectFlow")
    return load_template("main").substitute(
        source=source.name,
        operation_imports=operation_imports,
        entry=entry,
        gv_imports="FlowId(..), initialGv" if selects_flow else "initialGv",
        state_imports=", gets" if uses_current_proc else "",
        qualified_gv_import="import qualified Gv\n" if uses_enums or uses_current_proc else "",
        flow_import=f"import OperationHooks ({', '.join(hook_imports)})\n" if hook_imports else "",
        void_import="" if returns_unit else "import Control.Monad (void)\n",
        void_call="" if returns_unit else "void $ ",
        result_imports="ExpectedResult(..), checkResult" if program.result_check else "runEntry",
        run_entry=program.result_check or "runEntry",
    )
