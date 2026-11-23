import argparse
import re
from dataclasses import dataclass
from os.path import relpath
from pathlib import Path
from string import Template
from textwrap import indent

IDENTIFIER = r"[a-z_][A-Za-z0-9_]*"
TYPE = r"(?:[A-Z][A-Za-z0-9_]*|\(\))"
DECLARATION = re.compile(rf"({IDENTIFIER}):\s*({TYPE})")
FIELD_DECLARATION = re.compile(rf"({IDENTIFIER}):\s*({TYPE})(?:\s*=\s*(.+))?")
IMPORT = re.compile(r"import\s+([A-Za-z0-9_./-]+\.spec)")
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
VALUE_NAMES = {"show", "True", "False"}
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

initialGv :: ContentionVector -> Gv
initialGv initialCV = Gv
    { cv = initialCV
$initial_objects
    }
""")

MAIN_MODULE = Template("""-- Generated from $source
import $module ($binding)
${void_import}import Control.Monad.State.Strict (evalStateT)
import Gv (initialGv)
import Runtime.Contention ($contention_vector)

main :: IO ()
main = ${void_call}evalStateT $entry (initialGv $contention_vector)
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


@dataclass
class Field:
    type_name: str
    default: str | None
    number: int


@dataclass
class ObjectSpec:
    source: Path
    imports: dict[str, Path]
    fields: dict[str, Field]
    operations: dict[str, Operation]


def module_name(source):
    if not re.fullmatch(r"[a-z][A-Za-z0-9_]*", source.stem):
        raise ValueError(f"{source}: expected a lowercase object name")
    if source.stem in {
        "cv",
        "gv",
        "main",
        "initialGv",
        "operation_hooks",
        "operationHooks",
    }:
        raise ValueError(f"{source}: reserved object name {source.stem}")
    return source.stem[0].upper() + source.stem[1:]


def read_spec(source):
    lines = [
        Line(number, len(raw) - len(raw.lstrip(" ")), raw.strip())
        for number, raw in enumerate(source.read_text(encoding="utf-8").splitlines(), 1)
        if raw.strip()
    ]
    imports = {}
    for index, line in enumerate(lines):
        if line.text.split()[0] != "import":
            return imports, lines[index:]
        declaration = IMPORT.fullmatch(line.text)
        if line.indent or not declaration:
            raise ValueError(
                f"{source}:{line.number}: expected import path/to/object.spec"
            )
        target = (source.parent / declaration[1]).resolve()
        if not target.is_file():
            raise ValueError(f"{source}:{line.number}: missing import {declaration[1]}")
        module_name(target)
        if imports.setdefault(target.stem, target) != target:
            raise ValueError(
                f"{source}:{line.number}: conflicting imports named {target.stem}"
            )
    return imports, []


def expression_tokens(source, number, value):
    offset = 0
    while offset < len(value):
        token = TOKEN.match(value, offset)
        if not token or value.startswith("--", offset):
            raise ValueError(
                f"{source}:{number}: unsupported expression near {value[offset:]!r}"
            )
        yield token
        offset = token.end()


def constant_expression(source, number, value):
    for token in expression_tokens(source, number, value):
        if token["field"] or (token["name"] and token["name"] not in VALUE_NAMES):
            raise ValueError(
                f"{source}:{number}: expected a constant expression, got {token[0]}"
            )
    return value


def call_arguments(source, number, parameters):
    args = []
    if parameters.strip():
        start = 0
        for separator in ARGUMENT_SEPARATORS.finditer(parameters):
            if separator[1]:
                args.append(parameters[start : separator.start()].strip())
                start = separator.end()
        args.append(parameters[start:].strip())
        if not all(args):
            raise ValueError(f"{source}:{number}: empty object call argument")
    return args


def parse_spec(source):
    imports, lines = read_spec(source)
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
        field, number = take(
            4, FIELD_DECLARATION, "a field declaration (name: Type = value)"
        )
        name, type_name, default = field.groups()
        if name in fields:
            raise ValueError(f"{source}:{number}: duplicate field {name}")
        if default is not None:
            constant_expression(source, number, default)
        fields[name] = Field(type_name, default, number)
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
    return ObjectSpec(source, imports, fields, operations)


def render_operation(spec, operation, state_imports, qualified_imports):
    source = spec.source
    fields = spec.fields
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
        if stem != source.stem and stem in spec.imports:
            qualified_imports.add("Gv")
            return f"Gv.{type_name}"
        return type_name

    def expression(line, value, state):
        pieces = []
        reads_self = False
        for token in expression_tokens(source, line.number, value):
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
            elif identifier and identifier not in VALUE_NAMES:
                raise ValueError(f"{source}:{line.number}: unknown name {identifier}")
            pieces.append(text)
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
            target_source = (
                source if target == source.stem else spec.imports.get(target)
            )
            if target_source is None:
                raise ValueError(
                    f"{source}:{line.number}: object {target} needs a direct import"
                )
            target_module = module_name(target_source)
            qualified_imports.add(target_module)
            args = call_arguments(source, line.number, parameters)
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


def translate(spec):
    module = module_name(spec.source)
    state_imports = {"StateT"}
    qualified_imports = set()
    rendered = [
        render_operation(spec, operation, state_imports, qualified_imports)
        for operation in spec.operations.values()
    ]
    return MODULE.substitute(
        pragma="{-# LANGUAGE MultiWayIf #-}\n\n"
        if any(guarded for _, guarded, _ in rendered)
        else "",
        source=spec.source.name,
        module=module,
        exports=", ".join(name for name, _, _ in rendered),
        state_imports=", ".join(sorted(state_imports)),
        qualified_imports="".join(
            f"\nimport qualified {name}"
            for name in sorted(qualified_imports - {module})
        ),
        operations="\n\n".join(code for _, _, code in rendered),
    )


def load_objects(imports):
    objects = {}
    pending = list(imports.values())
    while pending:
        source = pending.pop()
        existing = objects.get(source.stem)
        if existing is not None:
            if existing.source != source:
                raise ValueError(
                    f"conflicting object name {source.stem}: {existing.source} and {source}"
                )
            continue
        spec = parse_spec(source)
        objects[source.stem] = spec
        pending.extend(spec.imports.values())
    return dict(sorted(objects.items()))


def translate_main(source, lines, imports, objects):
    if len(lines) != 2 or any(line.indent for line in lines):
        raise ValueError(
            f"{source}: expected contention_vector and entry after imports"
        )
    cv, entry = lines
    initializer = re.fullmatch(r"contention_vector:\s*(zeroCV)", cv.text)
    if not initializer:
        raise ValueError(f"{source}:{cv.number}: expected contention_vector: zeroCV")
    call = re.fullmatch(rf"entry:\s*{OBJECT_CALL.pattern}", entry.text)
    if not call:
        raise ValueError(
            f"{source}:{entry.number}: expected entry: object.operation(...)"
        )
    target, method, parameters = call.groups()
    if target not in imports:
        raise ValueError(
            f"{source}:{entry.number}: entry object {target} needs a direct import"
        )
    spec = objects[target]
    operation = spec.operations.get(method)
    if operation is None:
        raise ValueError(
            f"{source}:{entry.number}: unknown entry operation {target}.{method}"
        )
    args = call_arguments(source, entry.number, parameters)
    if len(args) != len(operation.arguments):
        raise ValueError(
            f"{source}:{entry.number}: {target}.{method} expects {len(operation.arguments)} arguments"
        )
    binding = f"{target}_{method}"
    invocation = binding
    if args:
        values = " ".join(
            f"({constant_expression(source, entry.number, arg)})" for arg in args
        )
        invocation = f"({binding} {values})"
    returns_unit = operation.result == "()"
    return MAIN_MODULE.substitute(
        source=source.name,
        module=module_name(spec.source),
        binding=binding,
        entry=invocation,
        contention_vector=initializer[1],
        void_import="" if returns_unit else "import Control.Monad (void)\n",
        void_call="" if returns_unit else "void $ ",
    )


def translate_global(source, specs):
    def record(name, fields):
        declarations = "\n    , ".join(
            f"{field} :: {type_name}" for field, type_name in fields
        )
        return RECORD.substitute(
            name=name, fields=f"\n    {{ {declarations}\n    }}" if declarations else ""
        )

    objects = []
    globals_fields = [("cv", "ContentionVector")]
    initial_objects = []
    object_types = {module_name(spec.source): name for name, spec in specs.items()}
    for name, spec in specs.items():
        module = module_name(spec.source)
        fields = []
        defaults = []
        for field_name, field in spec.fields.items():
            if field.default is None:
                raise ValueError(
                    f"{spec.source}:{field.number}: missing default for {field_name}"
                )
            target = object_types.get(field.type_name)
            if target is not None and target != name and target not in spec.imports:
                raise ValueError(
                    f"{spec.source}:{field.number}: type {field.type_name} needs a direct import"
                )
            selector = f"{name}_{field_name}"
            fields.append((selector, field.type_name))
            defaults.append(f"{selector} = {field.default}")
        objects.append(record(module, fields))
        globals_fields.append((name, module))
        initializer = module + (" {" + ", ".join(defaults) + "}" if defaults else "")
        initial_objects.append(f"    , {name} = {initializer}")
    return GLOBAL_MODULE.substitute(
        sources=", ".join(
            relpath(spec.source, source.parent) for spec in specs.values()
        ),
        objects="\n\n".join(objects),
        global_record=record("Gv", globals_fields),
        initial_objects="\n".join(initial_objects),
    )


def make_dependencies(objects):
    sources = " ".join(relpath(spec.source) for spec in objects.values())
    modules = " ".join(f"{name}.hs" for name in objects)
    # Empty rules let Make refresh the import list when a dependency is removed.
    removed_sources = f"\n{sources}:\n" if sources else ""
    return (
        f"IMPORTED_SPECS := {sources}\nOBJECT_MODULES := {modules}\n{removed_sources}"
    )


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
    parser.add_argument("output", type=Path, nargs="?")
    args = parser.parse_args()
    if args.project and args.output is not None:
        parser.error("--project takes only the entry specification")
    if not args.project and args.output is None:
        parser.error("an output path is required")
    try:
        if args.project or args.make_deps:
            source = args.source.resolve()
            imports, lines = read_spec(source)
            objects = load_objects(imports)
            if args.make_deps:
                args.output.write_text(make_dependencies(objects), encoding="utf-8")
            else:
                files = {
                    "main.hs": translate_main(source, lines, imports, objects),
                    "gv.hs": translate_global(source, objects),
                    **{f"{name}.hs": translate(spec) for name, spec in objects.items()},
                }
                for name, code in files.items():
                    source.with_name(name).write_text(code, encoding="utf-8")
        else:
            code = translate(parse_spec(args.source))
            args.output.write_text(code, encoding="utf-8")
    except (OSError, ValueError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
