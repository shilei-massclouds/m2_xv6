"""Plan and render the executable targets described by an entry specification."""

import re
from dataclasses import dataclass
from itertools import groupby, permutations
from json import loads
from textwrap import indent

from .haskell import constant_expression, has_action_boundaries, haskell_string, load_template
from .spec import (
    IDENTIFIER, OBJECT_CALL, STRING, SpecType,
    call_arguments, module_name, visible_enums,
)

FLOW_METHOD = rf"{IDENTIFIER}(?:\.curr_proc)?\.{IDENTIFIER}"
FLOW = re.compile(rf"({FLOW_METHOD}):\s*(.+)")
ENTRY_TARGET = re.compile(r"([A-Za-z0-9_][A-Za-z0-9_-]*):")
RESULT_ALTERNATIVE = re.compile(rf"\s*(?:Ok|Err\(\s*({STRING})\s*\))\s*(\|\||$)")


@dataclass
class EntryCall:
    module: str
    binding: str
    label: str
    arguments: list[str]
    parameter_types: tuple[SpecType, ...]
    result: SpecType
    uses_enums: bool
    has_nexthop: bool
    has_action_boundaries: bool
    current_proc_cpu: str | None = None
    flow_name: str | None = None
    operator_imports: frozenset[str] = frozenset()


@dataclass
class FlowSegment:
    call: EntryCall
    boundary: EntryCall | None = None
    select_proc: bool = False
    forward_input: bool = False


@dataclass
class EntryProgram:
    segments: tuple[FlowSegment, ...]
    recursion_limit: int
    expected_results: tuple[str | None, ...] = ()
    target: str = ""
    derivation_order: int = 1
    result_name: str = ""
    joined_workers: range = range(0)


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
    text = line.text.removeprefix("expect_result:")
    expected = []
    pos = 0
    while match := RESULT_ALTERNATIVE.match(text, pos):
        try:
            message = loads(match[1]) if match[1] is not None else None
        except ValueError as error:
            raise ValueError(
                f"{source}:{line.number}: invalid error message string"
            ) from error
        if message == "":
            break
        expected.append(message)
        if not match[2]:
            return tuple(dict.fromkeys(expected))
        pos = match.end()
    raise ValueError(
        f'{source}:{line.number}: expected Ok or Err("nonempty message"), separated by ||'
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
    args = [] if parameters is None else call_arguments(source, number, parameters)
    if parameters is not None and len(args) != len(operation.arguments):
        raise ValueError(
            f"{source}:{number}: {target}.{method} expects {len(operation.arguments)} arguments"
        )
    enums = visible_enums(objects[name] for name in imports) if args else {}
    operator_imports = set()
    arguments = [
        constant_expression(source, number, arg, enums, "Gv.", operator_imports=operator_imports)
        for arg in args
    ]
    return EntryCall(
        module_name(spec.source),
        f"{target}_{method}",
        f"{target}.{method}",
        arguments,
        tuple(operation.arguments.values()),
        operation.result,
        bool(enums) or any("Gv." in arg for arg in arguments),
        operation.has_nexthop,
        has_action_boundaries(operation),
        flow_name=target if spec.declares_flow else None,
        operator_imports=frozenset(operator_imports),
    )


def resolve_flow_call(source, number, label, imports, objects):
    parts = label.split(".")
    owner, method = parts[0], parts[-1]
    if len(parts) == 2:
        return resolve_entry_call(source, number, owner, method, None, imports, objects)
    if owner not in imports:
        raise ValueError(f"{source}:{number}: entry object {owner} needs a direct import")
    cpu = objects[owner]
    field = cpu.fields.get("curr_proc")
    if cpu.instance != "singleton" or field is None or field.kind != SpecType("Maybe", SpecType("ProcRef")):
        raise ValueError(f"{source}:{number}: {owner}.curr_proc must be Maybe<ProcRef>")
    if "proc" not in cpu.imports or "proc_allocator" not in cpu.imports:
        raise ValueError(f"{source}:{number}: {owner} must import proc and proc_allocator")
    proc = objects["proc"]
    operation = proc.operations.get(method)
    if proc.instance != "dynamic" or operation is None:
        raise ValueError(f"{source}:{number}: expected a method on a dynamic Proc")
    return EntryCall(
        module_name(proc.source), f"proc_{method}", label, [],
        tuple(operation.arguments.values()), operation.result, False, operation.has_nexthop,
        has_action_boundaries(operation),
        current_proc_cpu=owner,
    )


def flow_paths(source, flows, indentation, root, invocation, imports, objects):
    calls = {root: invocation}
    dependencies = {}
    joins = []
    for line in flows:
        flow = FLOW.fullmatch(line.text)
        if line.indent != indentation or not flow:
            raise ValueError(f"{source}:{line.number}: expected a flow dependency A: B")
        child, predecessors = flow.groups()
        if "," in predecessors:
            raise ValueError(f"{source}:{line.number}: use && to join flow predecessors")
        joined = "&&" in predecessors
        if joined and "||" in predecessors:
            raise ValueError(f"{source}:{line.number}: use either && or || in a flow dependency")
        parents = [parent.strip() for parent in predecessors.split("&&" if joined else "||")]
        if not all(re.fullmatch(FLOW_METHOD, parent) for parent in parents):
            raise ValueError(f"{source}:{line.number}: expected method names as flow predecessors")
        if len(set(parents)) != len(parents):
            raise ValueError(f"{source}:{line.number}: duplicate predecessor for {child}")
        if child in calls:
            raise ValueError(f"{source}:{line.number}: duplicate dependency or entry for {child}")
        calls[child] = resolve_flow_call(source, line.number, child, imports, objects)
        dependencies[child] = parents, line.number
        if joined:
            joins.append(child)

    aliases = {name: kind for spec in objects.values() for name, kind in spec.aliases.items()}
    if joins:
        join = joins[0]
        _, number = dependencies[join]
        if len(joins) != 1:
            raise ValueError(f"{source}:{number}: expected one flow join per entry")
        return joined_flow_paths(source, root, imports, objects, calls, dependencies, join, aliases)
    return [(leaf, path, range(0)) for leaf, path in tree_flow_paths(
        source, root, imports, objects, calls, dependencies, aliases
    )]


def check_flow_arguments(source, number, boundary, child, aliases):
    def canonical(kind, seen=frozenset()):
        if kind.element is not None:
            return SpecType(kind.name, canonical(kind.element, seen))
        if kind.name in aliases and kind.name not in seen:
            return canonical(aliases[kind.name], seen | {kind.name})
        return kind

    result = canonical(boundary.result)
    parameters = tuple(map(canonical, child.parameter_types))
    if parameters != (result,) and not (not parameters and result.name == "()"):
        expected = boundary.result.render(str)
        raise ValueError(f"{source}:{number}: {child.label} cannot receive {expected} from {boundary.label}")


def joined_flow_paths(source, root, imports, objects, calls, dependencies, join, aliases):
    workers, number = dependencies[join]
    if any(worker == join or worker not in dependencies for worker in workers):
        raise ValueError(f"{source}:{number}: join predecessors must be flow entries")
    first, *others = workers
    fork_parents, _ = dependencies[first]
    if len(fork_parents) != 1 or any(dependencies[worker][0] != fork_parents for worker in others):
        raise ValueError(f"{source}:{number}: join predecessors must start at the same fork")
    worker_set = set(workers)
    if any(worker_set.intersection(parents) for child, (parents, _) in dependencies.items() if child != join):
        raise ValueError(f"{source}:{number}: joined flows must lead directly to the join")
    fork = fork_parents[0]
    fork_owner = fork.rsplit(".", 1)[0]
    join_owner = join.rsplit(".", 1)[0]
    worker_owners = {worker.rsplit(".", 1)[0] for worker in workers}
    if len(worker_owners) != len(workers) or worker_owners.intersection({fork_owner, join_owner}):
        raise ValueError(f"{source}:{number}: each joined flow must use a separate worker object")
    fork_call = calls.get(fork) or resolve_flow_call(source, number, fork, imports, objects)
    for worker in workers:
        call = calls[worker]
        if call.has_nexthop or call.current_proc_cpu or call.result != SpecType("()"):
            raise ValueError(f"{source}:{number}: joined flow {worker} must be a single object operation returning ()")
        check_flow_arguments(source, dependencies[worker][1], fork_call, call, aliases)
    if calls[join].parameter_types or calls[join].current_proc_cpu:
        raise ValueError(f"{source}:{number}: flow join {join} must be a zero-argument object operation")

    # Plan the shared prefix and continuation through one representative worker.
    tree_calls = {name: call for name, call in calls.items() if name not in others}
    tree_dependencies = {name: edge for name, edge in dependencies.items() if name not in others}
    tree_dependencies[join] = [first], number
    paths = tree_flow_paths(source, root, imports, objects, tree_calls, tree_dependencies, aliases)
    programs = []
    for leaf, path in paths:
        for index, segment in enumerate(path):
            if segment.call.label == first:
                for order in permutations(workers):
                    steps = tuple(
                        FlowSegment(calls[name], calls[name], forward_input=bool(calls[name].parameter_types))
                        for name in order
                    )
                    schedule = "_then_".join(name.replace(".", "_") for name in order)
                    programs.append((
                        f"{leaf}__{schedule}", path[:index] + steps + path[index + 1:],
                        range(index, index + len(steps)),
                    ))
                break
        else:
            programs.append((leaf, path, range(0)))
    return programs


def tree_flow_paths(source, root, imports, objects, calls, dependencies, aliases):
    reachable = {}
    for start, call in calls.items():
        prefix, method = start.rsplit(".", 1)
        spec = objects["proc" if call.current_proc_cpu else prefix]
        methods = {}
        pending = [method]
        while pending:
            name = pending.pop()
            key = f"{prefix}.{name}"
            if key in methods:
                continue
            branches = spec.operations[name].branches
            methods[key] = any(branch.nexthop is None for branch in branches)
            pending.extend(branch.nexthop.method for branch in branches if branch.nexthop)
        reachable[start] = methods

    children = {start: [] for start in calls}

    def explicitly_follows(start, predecessor):
        pending = [start]
        seen = set()
        while pending:
            method = pending.pop()
            if method == predecessor:
                return True
            if method not in seen and method in dependencies:
                seen.add(method)
                pending.extend(dependencies[method][0])
        return False

    for child, (parents, number) in dependencies.items():
        for parent in parents:
            if child.rsplit(".", 1)[0] == parent.rsplit(".", 1)[0]:
                raise ValueError(f"{source}:{number}: use nexthop between methods of the same object")
            candidates = [parent] if parent in calls else [
                start for start, methods in reachable.items() if parent in methods
            ]
            # A continuation after this child can visit the same boundary again.
            if len(candidates) > 1:
                candidates = [start for start in candidates if not explicitly_follows(start, child)]
            if len(candidates) != 1:
                message = "has multiple flow entries" if candidates else "is not in the entry tree"
                raise ValueError(f"{source}:{number}: {parent} {message}")
            boundary = calls.get(parent) or resolve_flow_call(source, number, parent, imports, objects)
            check_flow_arguments(source, number, boundary, calls[child], aliases)
            children[candidates[0]].append((child, boundary, number))

    programs = []
    visited_edges = set()
    edges = {(child, parent) for child, (parents, _) in dependencies.items() for parent in parents}
    pending = [(root, (), None, False, frozenset())]
    while pending:
        start, path, cpu, select_proc, ancestors = pending.pop()
        call = calls[start]
        stops = set()
        for child, boundary, number in children[start]:
            next_cpu = calls[child].current_proc_cpu
            if next_cpu and cpu and next_cpu != cpu:
                continue
            if next_cpu and not cpu and boundary.label.rsplit(".", 1)[0] != next_cpu:
                raise ValueError(f"{source}:{number}: {child} needs a preceding handoff from {next_cpu}")
            if child == start or child in ancestors:
                raise ValueError(f"{source}:{number}: flow dependency cycle at {child}")
            visited_edges.add((child, boundary.label))
            stops.add(boundary.label)
            segment = FlowSegment(call, boundary, select_proc)
            pending.append((child, (*path, segment), next_cpu or cpu, bool(next_cpu and not cpu), ancestors | {start}))

        leaves = [key for key, terminal in reachable[start].items() if terminal and key not in stops]
        if leaves or not stops:
            leaf = leaves[0] if len(leaves) == 1 else start
            programs.append((leaf.replace(".", "_"), (*path, FlowSegment(call, select_proc=select_proc))))
    if edges - visited_edges:
        child, parent = sorted(edges - visited_edges)[0]
        _, number = dependencies[child]
        raise ValueError(f"{source}:{number}: flow {child}: {parent} is unreachable from entry")
    return list(reversed(programs))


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

        derivation_order = 1
        if tail and tail[0].text.startswith("derivation_order:"):
            order = tail.pop(0)
            value = re.fullmatch(r"derivation_order:\s*([1-9][0-9]*)", order.text)
            if order.indent != indentation or not value:
                raise ValueError(f"{source}:{order.number}: expected derivation_order: positive integer")
            derivation_order = int(value[1])

        expected = ()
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
            source, flows, indentation + 4, invocation.label, invocation, imports, objects
        )
        for leaf, path, joined_workers in paths:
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
            programs[program_name] = EntryProgram(
                path, recursion_limit, expected, name, derivation_order, result_name, joined_workers
            )
    return programs


def translate_main(source, name, program, insertion=None, delayed=None, joined=None):
    segments = program.segments
    uses_flow = bool(insertion) or len(segments) > 1 or segments[0].call.has_nexthop
    plans = (program, insertion.race) if insertion else (program,)
    all_segments = [segment for plan in plans for segment in plan.segments]
    selects_proc = any(segment.select_proc for segment in all_segments)
    selects_flow = joined is not None or selects_proc or any(segment.call.flow_name for segment in all_segments)
    imports = {}
    definitions = []

    def qualified(call, name):
        imports.setdefault(call.module, set()).add(name)
        return f"{call.module}.{name}"

    def invoke(call, args, handlers=None, *, flow=False, nested_hook=False):
        if handlers is not None:
            name = qualified(call, call.binding + "'step")
            args = ["_actionHook", handlers, *args]
        elif flow and call.has_action_boundaries and call.has_nexthop:
            name = qualified(call, call.binding + "'step")
            follow = qualified(call, "followHops")
            invocation = " ".join([name, "_actionHook", f"({follow} id)", *args])
            return f"(OperationHooks.finishCall =<< {invocation})"
        elif (flow and call.has_action_boundaries) or nested_hook:
            name = qualified(call, call.binding + "'actions")
            args = ["_actionHook", *args]
        else:
            name = qualified(call, call.binding)
        invocation = " ".join([name, *args])
        return f"(OperationHooks.flowResult <$> {invocation})" if handlers is not None else invocation

    def stage_label(name):
        return haskell_string(f"proc.{name.rsplit('.', 1)[-1]}" if ".curr_proc." in name else name)

    def label(call):
        return stage_label(call.label)

    def next_step(steps, index, namespace, proc_selected):
        next_index = index + (2 if joined and index == joined.segment else 1)
        args = [f"{namespace}step{next_index}"]
        if proc_selected:
            args.append("procRef")
        passes_value = bool(steps[next_index].call.parameter_types)
        if passes_value:
            args.append("incoming" if steps[index].forward_input else "value")
        return " ".join(args), passes_value

    def handlers_for(call, boundary, name, proc_selected, boundary_action, alternate=None):
        follow = qualified(call, "followHops")
        if boundary is None:
            return f"({follow} id)"
        imports[call.module].add("HopHandlers(..)")
        method = boundary.label.rsplit(".", 1)[-1]
        parameters = [f"arg{n}" for n in range(len(boundary.parameter_types))]
        capture = " procRef" if proc_selected else ""
        callback = f"{name}Boundary{capture}"
        hops = f"{name}Hops{capture}"
        bindings = [f"{call.module}.hopTo_{method} = {callback}"]
        if alternate:
            other_method = alternate.label.rsplit(".", 1)[-1]
            args = " ".join("_" for _ in alternate.parameter_types)
            skip = f"FlowStep {label(alternate)} (\\_ -> pure Nothing)"
            if args:
                skip = f"\\{args} -> {skip}"
            bindings.append(f"{call.module}.hopTo_{other_method} = {skip}")
        definitions.append(
            f"{hops} = {follow} $ \\hops ->\n"
            f"    hops {{{', '.join(bindings)}}}"
        )
        parameters_decl = "".join(f" {arg}" for arg in parameters)
        definitions.append(
            f"{callback}{parameters_decl} = FlowStep {label(boundary)} $ \\_actionHook ->\n"
            + indent(boundary_action(boundary, parameters), "    ")
        )
        return f"({hops})" if capture else hops

    def advance(steps, index, namespace, proc_selected, call, args):
        next_call, passes_value = next_step(steps, index, namespace, proc_selected)
        if joined and index == joined.segment:
            race = steps[index + 1].call
            base_flow, race_flow = (haskell_string(worker.label.split(".")[0]) for worker in (call, race))
            def render_point(point):
                operation, path, (branch, action) = point
                sites = ", ".join(f"({b}, {line})" for _, (b, line) in path)
                return f"{haskell_string(operation)} [{sites}] ({branch}, {action})"

            base_run = invoke(call, args, nested_hook=True)
            flows = f"(ObjectFlow {base_flow}) (ObjectFlow {race_flow})"
            point = render_point(joined.start)
            if joined.delays:
                schedule = []
                for cut, slot in joined.delays:
                    resume = f"Just (ActionPoint {render_point(slot)})" if slot else "Nothing"
                    schedule.append(f"(ActionPoint {render_point(cut)}, {resume})")
                race_run = invoke(race, args, nested_hook=True)
                invocation = (
                    f"runScheduledJoinedActions {flows} (ActionPoint {point}) "
                    f"[{', '.join(schedule)}] "
                    rf"(\_actionHook -> {base_run}) (\_actionHook -> {race_run})"
                )
            else:
                race_run = invoke(race, args)
                invocation = (
                    f"runJoinedActions {flows} {point} "
                    rf"(\_actionHook -> {base_run}) ({race_run})"
                )
        else:
            invocation = invoke(call, args, flow=True)
        if passes_value and not steps[index].forward_input:
            return rf"{invocation} >>= \value -> pure (Just ({next_call}))"
        return f"Just ({next_call}) <$ {invocation}"

    def at_fork(call, args, proc_selected):
        local = None
        continuations = []
        index = insertion.segment
        for plan, namespace in ((insertion.base, "base"), (insertion.race, "race")):
            lane = plan.segments[index]
            if lane.boundary == insertion.fork:
                next_call, passes_value = next_step(plan.segments, index, namespace, proc_selected)
                continuations.append((f"(Just ({next_call}))", passes_value))
            else:
                local = (plan, namespace, lane)
                continuations.append(("hop", False))

        result_name = "value" if any(takes_value for _, takes_value in continuations) else "_"
        if local:
            plan, namespace, lane = local

            def leave_local_segment(boundary, parameters):
                return advance(plan.segments, index, namespace, proc_selected, boundary, parameters)

            handlers = handlers_for(call, lane.boundary, namespace, proc_selected, leave_local_segment)
            assignment = f"({result_name}, hop) <- {invoke(call, args, handlers)}"
        else:
            assignment = f"{result_name} <- {invoke(call, args, flow=True)}"
        paths = " ".join(path for path, _ in continuations)
        return f"do\n    {assignment}\n    pure (Just (FlowFork {paths}))"

    def render_steps(steps, namespace="", start=0, stop=None):
        proc_selected = any(segment.select_proc for segment in steps[:start])
        end = stop + 1 if stop is not None else len(steps)
        for index in range(start, end):
            if joined and index == joined.segment + 1:
                continue
            segment = steps[index]
            call = segment.call
            at_last = index == stop
            boundary = insertion.fork if at_last else segment.boundary
            takes_value = index > 0 and bool(call.parameter_types)
            args = ["incoming"] if takes_value else [f"({arg})" for arg in call.arguments]
            before_select = proc_selected
            proc_selected |= segment.select_proc

            def at_boundary(call, parameters):
                if at_last:
                    return at_fork(call, parameters, proc_selected)
                return advance(steps, index, namespace, proc_selected, call, parameters)

            if boundary and boundary.label == call.label:
                action = at_boundary(call, args)
            elif call.has_nexthop:
                alternate = insertion.alternate_fork if at_last else None
                handlers = handlers_for(
                    call, boundary, f"{namespace}step{index}", proc_selected, at_boundary, alternate,
                )
                action = "snd <$> " + invoke(call, args, handlers)
            else:
                action = "Nothing <$ " + invoke(call, args, flow=True)

            if call.flow_name and not (joined and index == joined.segment):
                selection = f"selectFlow (ObjectFlow {haskell_string(call.flow_name)})"
                action = f"do\n    {selection}\n" + indent(action, "    ")
            if call.current_proc_cpu and not segment.select_proc:
                action = 'do\n    selectFlow (InstanceFlow "proc" procRef)\n' + indent(action, "    ")
            if segment.select_proc:
                imports.setdefault("ProcAllocator", set()).add("proc_allocator_get")
                action = load_template("current-proc", fragment=True).substitute(
                    cpu=call.current_proc_cpu, action=action.replace("\n", "\n                    "),
                    label=haskell_string(call.label),
                    step=f"pure $ Just $ FlowStep {label(call)} $ \\_actionHook -> " if delayed else "",
                )
            parameters = (" procRef" if before_select else "") + (" incoming" if takes_value else "")
            step = (
                "FlowChoice $" if delayed and segment.select_proc
                else f"FlowStep {label(call)} $ \\_actionHook ->"
            )
            definitions.append(
                f"{namespace}step{index}{parameters} = {step}\n" + indent(action, "    ")
            )

    if insertion:
        render_steps(segments, stop=insertion.segment)
        render_steps(segments, "base", insertion.segment + 1)
        render_steps(insertion.race.segments, "race", insertion.segment + 1)
        run = "runInterleaved"
        splice = f"{program.recursion_limit} {stage_label(insertion.after)} {insertion.visit}"
        if insertion.before_action is not None:
            run = "runInterleavedActions"
            branch, action = insertion.before_action
            splice += f" ({branch}, {action})"
        if delayed:
            run = "runScheduled"
            batches = []
            for point, stages in groupby(delayed.points):
                boundary = "Nothing"
                if point is not None:
                    name, visit = point
                    boundary = f"Just ({stage_label(name)}, {visit})"
                batches.append(f"({boundary}, {sum(1 for _ in stages)})")
            splice += f" {delayed.prefix_length} {stage_label(delayed.final_stage)} [{', '.join(batches)}]"
        entry = f"({run} {splice} step0)"
        where = "\n  where\n" + indent("\n\n".join(definitions), "    ")
    elif uses_flow:
        render_steps(segments)
        entry = f"(runFlow {program.recursion_limit} step0)"
        where = "\n  where\n" + indent("\n\n".join(definitions), "    ")
    else:
        call = segments[0].call
        entry = invoke(call, [f"({argument})" for argument in call.arguments])
        if call.flow_name:
            entry = f"selectFlow (ObjectFlow {haskell_string(call.flow_name)}) >> {entry}"
        entry = f"({entry})"
        where = ""

    operation_imports = "\n".join(
        f"import qualified {module} ({', '.join(sorted(bindings))})"
        for module, bindings in imports.items()
    )
    uses_enums = any(segment.call.uses_enums for segment in segments)
    operator_imports = set().union(*(segment.call.operator_imports for segment in all_segments))
    uses_numeric_operators = "Runtime.IntToken" in operator_imports
    hook_imports = []
    if uses_flow:
        hook_imports.extend(("FlowStep(..)", run if insertion else "runFlow"))
    if joined:
        hook_imports.extend(("runScheduledJoinedActions", "ActionPoint(..)") if joined.delays else ("runJoinedActions",))
    if selects_flow:
        hook_imports.append("selectFlow")
    run_entry = "runEntry"
    if program.expected_results:
        expected = ", ".join(
            "Ok" if fragment is None else f"Err {haskell_string(fragment)}"
            for fragment in program.expected_results
        )
        result_name = haskell_string(name if insertion or joined else program.result_name)
        run_entry = f"checkResult {result_name} [{expected}]"
    return load_template("main").substitute(
        source=source.name,
        pragma="{-# LANGUAGE ExtendedDefaultRules #-}\n\n" if uses_numeric_operators else "",
        operator_imports="".join(f"import qualified {module}\n" for module in sorted(operator_imports)),
        defaults="default (Integer, Double)\n\n" if uses_numeric_operators else "",
        operation_imports=operation_imports,
        entry=entry,
        where=where,
        gv_imports="FlowId(..), initialRuntimeState" if selects_flow else "initialRuntimeState",
        state_imports=", gets" if selects_proc else "",
        qualified_gv_import="import qualified Gv\n" if uses_enums or selects_proc else "",
        flow_import=(f"import OperationHooks ({', '.join(hook_imports)})\n" if hook_imports else "")
        + ("import qualified OperationHooks\n" if uses_flow else ""),
        result_imports="ExpectedResult(..), checkResult" if program.expected_results else "runEntry",
        run_entry=run_entry,
    )
