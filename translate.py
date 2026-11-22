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
QUOTED = r""""(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'"""
ARGUMENT_SEPARATORS = re.compile(rf"{QUOTED}|(,)")
TOKEN = re.compile(
    QUOTED + rf"|self\.(?P<field>{IDENTIFIER})|(?P<name>[A-Za-z_][A-Za-z0-9_]*)"
    r"|[0-9]+(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?"
    r"|==|/=|<=|>=|&&|\|\||[-+*/<>()]|\s+"
)

MODULE = Template(r"""{-# LANGUAGE MultiWayIf #-}

-- Generated from $source
module $module ($module(..), $exports) where

import Control.Monad.State.Strict ($state_imports)
import Gv (Gv, $module(..))
import qualified Gv$object_imports

$operations
""")

GLOBAL_MODULE = Template("""-- Generated from $sources
module Gv where

$objects

$global_record
""")

RECORD = Template("""data $name = $name$fields deriving (Show)""")

OPERATION_CODE = Template(r'''$name :: $signature
$binding = state $$ \gv ->
    let $self_binding$branches
    in if
$dispatch
        | otherwise -> error "$label: no matching requires"''')

BRANCH_CODE = Template("""requires$index = $requires
        ensures$index $final = $ensures
        action$index =
$body""")

RETURN_CODE = Template('''if ensures$index $final_object
    then ($result, $final_state)
    else error "$label: branch $index ensures failed"''')

CALL_CODE = Template("""case runState ($call) $before of
    (callResult, afterCall) ->
$body""")

UPDATE = Template("$after = $before {$field = $expression}")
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

        branches = [
            Branch(section("requires:"), section("actions:"), section("ensures:"))
        ]
        while index < len(lines) and lines[index].indent == 4:
            branches.append(
                Branch(section("requires:"), section("actions:"), section("ensures:"))
            )
        operations[name] = Operation(name, arguments, result, branches)
    if not operations:
        raise ValueError(f"{source}: expected at least one operation")
    return fields, operations.values()


def render_operation(source, fields, operation):
    label = f"{source.stem}.{operation.name}"
    name = f"{source.stem}_{operation.name}"
    local_names = {
        "gv",
        "final",
        "state",
        "otherwise",
        "error",
        "runState",
        "callResult",
        "afterCall",
    }
    local_names.update(
        f"{prefix}{index}"
        for index in range(len(operation.branches))
        for prefix in ("requires", "action", "ensures")
    )
    local_names.update(
        f"after{index}"
        for index in range(1, max(len(branch.actions) for branch in operation.branches))
    )
    arguments = {
        arg: f"{arg}'" if arg in local_names else arg for arg in operation.arguments
    }
    object_field = f"Gv.{source.stem}"

    def type_reference(type_name):
        stem = type_name[0].lower() + type_name[1:]
        if stem != source.stem and source.with_name(f"{stem}.spec").is_file():
            return f"Gv.{type_name}"
        return type_name

    def expression(line, value, state):
        pieces = []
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
                text = f"(Gv.{source.stem}_{field} {state})"
            elif identifier in arguments:
                text = arguments[identifier]
            elif identifier and identifier not in {"show", "True", "False"}:
                raise ValueError(f"{source}:{line.number}: unknown name {identifier}")
            pieces.append(text)
            offset = token.end()
        return "".join(pieces)

    def conditions(lines, state):
        expressions = [expression(line, line.text, state) for line in lines]
        if len(expressions) <= 1:
            return next(iter(expressions), "True")
        return " && ".join(f"({value})" for value in expressions)

    branches = []
    callees = set()
    initial_object = "self" if fields else f"({object_field} gv)"
    for index, branch in enumerate(operation.branches):
        if not branch.actions:
            raise ValueError(
                f"{source}: {label} branch {index} needs a result expression"
            )
        result_line = branch.actions[-1]
        if ASSIGNMENT.fullmatch(result_line.text):
            raise ValueError(
                f"{source}:{result_line.number}: expected a result expression after field assignments"
            )
        current_object = initial_object
        updates = []
        for step, line in enumerate(branch.actions[:-1], 1):
            assignment = ASSIGNMENT.fullmatch(line.text)
            if not assignment or assignment[1] not in fields:
                raise ValueError(
                    f"{source}:{line.number}: expected an assignment to a declared field"
                )
            updated = f"after{step}"
            updates.append(
                UPDATE.substitute(
                    after=updated,
                    before=current_object,
                    field=f"Gv.{source.stem}_{assignment[1]}",
                    expression=expression(line, assignment[2], current_object),
                )
            )
            current_object = updated
        current_global = (
            f"gv {{{object_field} = {current_object}}}" if updates else "gv"
        )
        call = OBJECT_CALL.fullmatch(result_line.text)
        if call:
            target, method, parameters = call.groups()
            target_source = source.with_name(f"{target}.spec")
            if not target_source.is_file():
                raise ValueError(
                    f"{source}:{result_line.number}: unknown global object {target}"
                )
            target_module = module_name(target_source)
            callees.add(target_module)
            final_state = "afterCall"
            final_object = f"({object_field} afterCall)"
            return_value = "callResult"
        else:
            final_state = current_global
            final_object = current_object
            return_value = expression(result_line, result_line.text, current_object)

        body = RETURN_CODE.substitute(
            index=index,
            final_object=final_object,
            final_state=final_state,
            result=return_value,
            label=label,
        )
        if call:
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
                        f"{source}:{result_line.number}: empty object call argument"
                    )
            callee = f"{target_module}.{target}_{method}"
            body = CALL_CODE.substitute(
                call=" ".join(
                    [
                        callee,
                        *(
                            f"({expression(result_line, arg, current_object)})"
                            for arg in args
                        ),
                    ]
                ),
                before=f"({current_global})" if updates else current_global,
                body=indent(body, "        "),
            )
        if updates:
            body = "let " + "\n    ".join(updates) + "\nin " + body
        branches.append(
            BRANCH_CODE.substitute(
                index=index,
                requires=conditions(branch.requires, initial_object),
                ensures=conditions(branch.ensures, "final"),
                final="final" if branch.ensures else "_",
                body=indent(body, "            "),
            )
        )

    return (
        name,
        callees,
        OPERATION_CODE.substitute(
            name=name,
            signature=" -> ".join(
                [
                    *(type_reference(kind) for kind in operation.arguments.values()),
                    f"State Gv {type_reference(operation.result)}",
                ]
            ),
            binding=" ".join([name, *arguments.values()]),
            self_binding=f"self = {object_field} gv\n        " if fields else "",
            branches="\n\n        ".join(branches),
            dispatch="\n".join(
                DISPATCH.substitute(index=index) for index in range(len(branches))
            ),
            label=label,
        ),
    )


def module_name(source):
    if not re.fullmatch(r"[a-z][A-Za-z0-9_]*", source.stem) or source.stem == "gv":
        raise ValueError(f"{source}: expected a lowercase object name other than gv")
    return source.stem[0].upper() + source.stem[1:]


def translate(source):
    module = module_name(source)
    fields, operations = parse_spec(source)
    rendered = [render_operation(source, fields, operation) for operation in operations]
    callees = set().union(*(calls for _, calls, _ in rendered))
    return MODULE.substitute(
        source=source.name,
        module=module,
        exports=", ".join(name for name, _, _ in rendered),
        state_imports="State, runState, state" if callees else "State, state",
        object_imports="".join(
            f"\nimport qualified {name}" for name in sorted(callees - {module})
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
    globals_fields = []
    for source in sources:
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
