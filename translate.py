import argparse
import re
from dataclasses import dataclass
from pathlib import Path
from string import Template
from textwrap import indent

IDENTIFIER = r"[a-z_][A-Za-z0-9_]*"
TYPE = r"(?:[A-Z][A-Za-z0-9_]*|\(\))"
DECLARATION = re.compile(rf"({IDENTIFIER}):\s*({TYPE})")
OPERATION = re.compile(rf"({IDENTIFIER})\((.*)\)\s*->\s*({TYPE}):")
ASSIGNMENT = re.compile(rf"self\.({IDENTIFIER})\s*=(?!=)\s*(.+)")
OBJECT_CALL = re.compile(rf"({IDENTIFIER})\.({IDENTIFIER})\((.*)\)")
SYNC_CALL = re.compile(rf"([A-Z][A-Za-z0-9_]*)\.({IDENTIFIER})\((.*)\)")
SPIN_LOCK_GUARD = re.compile(r"GuardSpinLock\(\s*self\s*\)")
SYNC_PRIMITIVES = {
    "LocalIrq.enable": "localIrqEnable",
    "LocalIrq.disable": "localIrqDisable",
    "Preemption.enable": "preemptionEnable",
    "Preemption.disable": "preemptionDisable",
    "LocalMultiTasks.enable": "localMultiTasksEnable",
    "RemoteCpus.enable": "remoteCpusEnable",
}
QUOTED = r""""(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'"""
ARGUMENT_SEPARATORS = re.compile(rf"{QUOTED}|(,)")
TOKEN = re.compile(
    QUOTED + rf"|self\.(?P<field>{IDENTIFIER})|(?P<name>[A-Za-z_][A-Za-z0-9_]*)"
    r"|[0-9]+(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?"
    r"|==|/=|<=|>=|&&|\|\||[-+*/<>()]|\s+"
)

MODULE = Template("""${pragma}-- Generated from $source
module $module ($module(..), $exports) where

import Control.Monad.State.Strict ($state_imports)
import Gv (Gv, $module(..))$qualified_imports
import OperationHooks (withOperation)

$operations
""")

GLOBAL_MODULE = Template("""-- Generated from $sources
module Gv where

import Runtime.Contention (ContentionVector)

$objects

$global_record
""")

RECORD = Template("""data $name = $name$fields deriving (Show)""")

OPERATION_CODE = Template("""$name :: $signature
$binding = withOperation "$object_name" "$operation_name" [$guards] $$ do
$body""")

GUARDED_CODE = Template('''${initial_state}    let $branches
    if
$dispatch
        | otherwise -> error "$label: no matching requires"''')

BRANCH_CODE = Template("""requires$index = $requires
${ensures_definition}        action$index = do
$body""")

ENSURES_CODE = Template('''if $condition
    then pure result
    else error "$label: branch $index ensures failed"''')

ASSIGNMENT_CODE = Template(r"""state $$ \gv ->
    let self = $object_field gv
        updated = $expression
    in (updated, gv {$object_field = self {$field = updated}})""")

DISPATCH = Template("        | requires$index -> action$index")


@dataclass
class Line:
    number: int
    indent: int
    text: str


@dataclass
class Branch:
    requires: list[Line]
    actions: list[Line]
    ensures: list[Line]


@dataclass
class Operation:
    name: str
    arguments: dict[str, str]
    result: str
    guards: list[Line]
    branches: list[Branch]


def parse_spec(source):
    lines = [
        Line(number, len(raw) - len(raw.lstrip(" ")), raw.strip())
        for number, raw in enumerate(source.read_text(encoding="utf-8").splitlines(), 1)
        if raw.strip()
    ]
    index = 0

    def take(indent, pattern, expected):
        nonlocal index
        if index == len(lines):
            raise ValueError(f"{source}: expected {expected} at end of file")
        line = lines[index]
        match = pattern.fullmatch(line.text)
        if line.indent != indent or not match:
            raise ValueError(f"{source}:{line.number}: expected {expected}")
        index += 1
        return match, line.number

    def section(header):
        nonlocal index
        take(4, re.compile(header), header)
        start = index
        while index < len(lines) and lines[index].indent == 8:
            index += 1
        return lines[start:index]

    take(0, re.compile("props:"), "props:")
    fields = {}
    while index < len(lines) and lines[index].indent == 4:
        field, number = take(4, DECLARATION, "a field declaration (name: Type)")
        name, type_name = field.groups()
        if name in fields:
            raise ValueError(f"{source}:{number}: duplicate field {name}")
        fields[name] = type_name
    operations = {}
    while index < len(lines):
        header, number = take(
            0, OPERATION, "an operation signature (op(arg: Type) -> Type:)"
        )
        name, parameters, result = header.groups()
        if name in operations:
            raise ValueError(f"{source}:{number}: duplicate operation {name}")
        arguments = {}
        for parameter in parameters.split(",") if parameters.strip() else []:
            declaration = DECLARATION.fullmatch(parameter.strip())
            if not declaration:
                raise ValueError(
                    f"{source}:{number}: expected an argument declaration (name: Type)"
                )
            argument, type_name = declaration.groups()
            if argument in arguments or argument in {"self", "show"}:
                raise ValueError(
                    f"{source}:{number}: invalid or duplicate argument {argument}"
                )
            arguments[argument] = type_name

        guards = []
        if index < len(lines) and lines[index].text == "guards:":
            guards = section("guards:")

        branches = [
            Branch(section("requires:"), section("actions:"), section("ensures:"))
        ]
        while index < len(lines) and lines[index].indent == 4:
            branches.append(
                Branch(section("requires:"), section("actions:"), section("ensures:"))
            )
        operations[name] = Operation(name, arguments, result, guards, branches)
    if not operations:
        raise ValueError(f"{source}: expected at least one operation")
    return fields, operations.values()


def render_operation(source, fields, operation, state_imports, qualified_imports):
    object_name = source.stem
    label = f"{object_name}.{operation.name}"
    name = f"{object_name}_{operation.name}"
    guards = []
    for line in operation.guards:
        if not SPIN_LOCK_GUARD.fullmatch(line.text):
            raise ValueError(f"{source}:{line.number}: expected GuardSpinLock(self)")
        qualified_imports.add("Runtime.SyncPrimitives")
        guards.append(f'Runtime.SyncPrimitives.guardSpinLock "{object_name}"')

    local_names = {
        "gv",
        "final",
        "result",
        "updated",
        "gets",
        "pure",
        "state",
        "withOperation",
        "otherwise",
        "error",
    }
    local_names.update(
        f"{prefix}{index}"
        for index in range(len(operation.branches))
        for prefix in ("requires", "action", "ensures")
    )
    arguments = {
        arg: f"{arg}'" if arg in local_names else arg for arg in operation.arguments
    }
    object_field = f"Gv.{source.stem}"

    def type_reference(type_name):
        stem = type_name[0].lower() + type_name[1:]
        if stem != source.stem and source.with_name(f"{stem}.spec").is_file():
            qualified_imports.add("Gv")
            return f"Gv.{type_name}"
        return type_name

    def expression(line, value, state):
        pieces = []
        reads_self = False
        offset = 0
        while offset < len(value):
            token = TOKEN.match(value, offset)
            if not token or value.startswith("--", offset):
                raise ValueError(
                    f"{source}:{line.number}: unsupported expression near {value[offset:]!r}"
                )
            text = token[0]
            field = token["field"]
            identifier = token["name"]
            if field:
                if field not in fields:
                    raise ValueError(f"{source}:{line.number}: unknown field {field}")
                reads_self = True
                qualified_imports.add("Gv")
                text = f"(Gv.{source.stem}_{field} {state})"
            elif identifier in arguments:
                text = arguments[identifier]
            elif identifier and identifier not in {"show", "True", "False"}:
                raise ValueError(f"{source}:{line.number}: unknown name {identifier}")
            pieces.append(text)
            offset = token.end()
        return "".join(pieces), reads_self

    def conditions(lines, state):
        rendered = [expression(line, line.text, state) for line in lines]
        expressions = [value for value, _ in rendered]
        if len(expressions) <= 1:
            condition = next(iter(expressions), "True")
        else:
            condition = " && ".join(f"({value})" for value in expressions)
        return condition, any(reads_self for _, reads_self in rendered)

    def render_action(line):
        assignment = ASSIGNMENT.fullmatch(line.text)
        if assignment:
            field, value = assignment.groups()
            if field not in fields:
                raise ValueError(f"{source}:{line.number}: unknown field {field}")
            rendered, _ = expression(line, value, "self")
            state_imports.add("state")
            qualified_imports.add("Gv")
            return ASSIGNMENT_CODE.substitute(
                object_field=object_field,
                field=f"Gv.{source.stem}_{field}",
                expression=rendered,
            )

        sync_call = SYNC_CALL.fullmatch(line.text)
        if sync_call:
            primitive, method, parameters = sync_call.groups()
            sync_name = f"{primitive}.{method}"
            if sync_name not in SYNC_PRIMITIVES:
                raise ValueError(
                    f"{source}:{line.number}: unknown sync primitive {sync_name}"
                )
            if parameters.strip():
                raise ValueError(
                    f"{source}:{line.number}: {sync_name} takes no arguments"
                )
            qualified_imports.add("Runtime.SyncPrimitives")
            return f"Runtime.SyncPrimitives.{SYNC_PRIMITIVES[sync_name]}"

        call = OBJECT_CALL.fullmatch(line.text)
        if call:
            target, method, parameters = call.groups()
            target_source = source.with_name(f"{target}.spec")
            if not target_source.is_file():
                raise ValueError(
                    f"{source}:{line.number}: unknown global object {target}"
                )
            target_module = module_name(target_source)
            qualified_imports.add(target_module)
            args = []
            if parameters.strip():
                start = 0
                for separator in ARGUMENT_SEPARATORS.finditer(parameters):
                    if separator[1]:
                        args.append(parameters[start : separator.start()].strip())
                        start = separator.end()
                args.append(parameters[start:].strip())
                if not all(args):
                    raise ValueError(
                        f"{source}:{line.number}: empty object call argument"
                    )
            rendered_args = [expression(line, arg, "self") for arg in args]
            invocation = " ".join(
                [
                    f"{target_module}.{target}_{method}",
                    *(f"({arg})" for arg, _ in rendered_args),
                ]
            )
            if any(reads_self for _, reads_self in rendered_args):
                state_imports.add("gets")
                return rf"gets {object_field} >>= \self -> {invocation}"
            return invocation

        value, reads_self = expression(line, line.text, f"({object_field} gv)")
        if reads_self:
            state_imports.add("gets")
            return rf"gets $ \gv -> {value}"
        return "pure ()" if value == "()" else f"pure ({value})"

    branches = []
    first = operation.branches[0]
    direct = len(operation.branches) == 1 and not (first.requires or first.ensures)
    reads_initial_state = False
    for index, branch in enumerate(operation.branches):
        if not branch.actions:
            raise ValueError(f"{source}: {label} branch {index} needs an action")
        actions = [f"_ <- {render_action(line)}" for line in branch.actions[:-1]]
        last_action = render_action(branch.actions[-1])
        ensures_definition = ""
        if branch.ensures:
            ensures, reads_final_state = conditions(branch.ensures, "final")
            actions.append(f"result <- {last_action}")
            condition = f"ensures{index}"
            argument = " final" if reads_final_state else ""
            ensures_definition = f"        {condition}{argument} = {ensures}\n"
            if reads_final_state:
                state_imports.add("gets")
                actions.append(f"final <- gets {object_field}")
            actions.append(
                ENSURES_CODE.substitute(
                    index=index, condition=condition + argument, label=label
                )
            )
        else:
            actions.append(last_action)
        action_body = "\n".join(actions)
        if direct:
            body = indent(action_body, "    ")
            continue
        requires, reads_self = conditions(branch.requires, "self")
        reads_initial_state |= reads_self
        branches.append(
            BRANCH_CODE.substitute(
                index=index,
                requires=requires,
                ensures_definition=ensures_definition,
                body=indent(action_body, "            "),
            )
        )
    if not direct:
        initial_state = ""
        if reads_initial_state:
            state_imports.add("gets")
            initial_state = f"    self <- gets {object_field}\n"
        body = GUARDED_CODE.substitute(
            initial_state=initial_state,
            branches="\n\n        ".join(branches),
            dispatch="\n".join(
                DISPATCH.substitute(index=index) for index in range(len(branches))
            ),
            label=label,
        )

    return (
        name,
        not direct,
        OPERATION_CODE.substitute(
            name=name,
            signature=" -> ".join(
                [
                    *(type_reference(kind) for kind in operation.arguments.values()),
                    f"StateT Gv IO {type_reference(operation.result)}",
                ]
            ),
            binding=" ".join([name, *arguments.values()]),
            object_name=object_name,
            operation_name=operation.name,
            guards=", ".join(guards),
            body=body,
        ),
    )


def module_name(source):
    if not re.fullmatch(r"[a-z][A-Za-z0-9_]*", source.stem) or source.stem == "gv":
        raise ValueError(f"{source}: expected a lowercase object name other than gv")
    return source.stem[0].upper() + source.stem[1:]


def translate(source):
    module = module_name(source)
    fields, operations = parse_spec(source)
    state_imports = {"StateT"}
    qualified_imports = set()
    rendered = [
        render_operation(source, fields, operation, state_imports, qualified_imports)
        for operation in operations
    ]
    return MODULE.substitute(
        pragma="{-# LANGUAGE MultiWayIf #-}\n\n"
        if any(guarded for _, guarded, _ in rendered)
        else "",
        source=source.name,
        module=module,
        exports=", ".join(name for name, _, _ in rendered),
        state_imports=", ".join(sorted(state_imports)),
        qualified_imports="".join(
            f"\nimport qualified {name}"
            for name in sorted(qualified_imports - {module})
        ),
        operations="\n\n".join(code for _, _, code in rendered),
    )


def translate_global(sources):
    def record(name, fields):
        declarations = "\n    , ".join(
            f"{field} :: {type_name}" for field, type_name in fields
        )
        return RECORD.substitute(
            name=name, fields=f"\n    {{ {declarations}\n    }}" if declarations else ""
        )

    objects = []
    globals_fields = [("cv", "ContentionVector")]
    for source in sources:
        if source.stem == "cv":
            raise ValueError(f"{source}: cv is the built-in contention vector field")
        module = module_name(source)
        fields, _ = parse_spec(source)
        objects.append(
            record(
                module,
                ((f"{source.stem}_{field}", kind) for field, kind in fields.items()),
            )
        )
        globals_fields.append((source.stem, module))
    return GLOBAL_MODULE.substitute(
        sources=", ".join(source.name for source in sources),
        objects="\n\n".join(objects),
        global_record=record("Gv", globals_fields),
    )


def main():
    parser = argparse.ArgumentParser(
        description="Translate an object specification to Haskell."
    )
    parser.add_argument("--global", action="store_true", dest="global_state")
    parser.add_argument("sources", type=Path, nargs="+")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    try:
        if args.global_state:
            code = translate_global(args.sources)
        else:
            if len(args.sources) != 1:
                parser.error("expected one source unless --global is specified")
            code = translate(args.sources[0])
        args.output.write_text(code, encoding="utf-8")
    except (OSError, ValueError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
