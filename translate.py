import argparse
import re
from dataclasses import dataclass
from pathlib import Path
from string import Template

IDENTIFIER = r"[a-z_][A-Za-z0-9_]*"
TYPE = r"(?:[A-Z][A-Za-z0-9_]*|\(\))"
DECLARATION = re.compile(rf"({IDENTIFIER}):\s*({TYPE})")
OPERATION = re.compile(rf"({IDENTIFIER})\((.*)\)\s*->\s*({TYPE}):")
ASSIGNMENT = re.compile(rf"self\.({IDENTIFIER})\s*=(?!=)\s*(.+)")
RETURN = re.compile(r"return\s+(.+)")
TOKEN = re.compile(
    r""""(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'"""
    rf"|self\.(?P<field>{IDENTIFIER})|(?P<name>[A-Za-z_][A-Za-z0-9_]*)"
    r"|[0-9]+(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?"
    r"|==|/=|<=|>=|&&|\|\||[-+*/<>()]|\s+"
)

MODULE = Template(r"""{-# LANGUAGE MultiWayIf #-}

-- Generated from $source
module $module ($module(..), $exports) where

import Control.Monad.State.Strict (State, state)

data $module = $module
    { $fields
    } deriving (Show)

$operations
""")

OPERATION_CODE = Template(r'''$name :: $signature
$binding = $state_function $$ \gv ->
    let $branches
    in if
$dispatch
        | $otherwise -> $error "$label: no matching requires"''')

BRANCH_CODE = Template('''requires$index = $requires
        ensures$index $final = $ensures
        action$index =
${updates}if ensures$index $final_state
                then ($result, $final_state)
                else $error "$label: branch $index ensures failed"''')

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
    if not fields:
        raise ValueError(f"{source}: expected at least one field under props:")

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


def render_operation(source, module, fields, operation):
    label = f"{source.stem}.{operation.name}"
    name = f"{source.stem}_{operation.name}"
    local_names = {"gv", "final", "state", "otherwise", "error"}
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
    prelude = {
        name: f"Prelude.{name}" if name in fields else name
        for name in ("show", "otherwise", "error")
    }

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
                text = f"({module}.{field} {state})"
            elif identifier in arguments:
                text = arguments[identifier]
            elif identifier == "show":
                text = prelude["show"]
            elif identifier and identifier not in {"True", "False"}:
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
    for index, branch in enumerate(operation.branches):
        if not branch.actions or not (
            result := RETURN.fullmatch(branch.actions[-1].text)
        ):
            raise ValueError(f"{source}: {label} branch {index} must end with return")
        state = "gv"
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
                    before=state,
                    field=f"{module}.{assignment[1]}",
                    expression=expression(line, assignment[2], state),
                )
            )
            state = updated
        updates_code = "            "
        if updates:
            updates_code += (
                "let " + "\n                ".join(updates) + "\n            in "
            )
        branches.append(
            BRANCH_CODE.substitute(
                index=index,
                requires=conditions(branch.requires, "gv"),
                ensures=conditions(branch.ensures, "final"),
                final="final" if branch.ensures else "_",
                updates=updates_code,
                final_state=state,
                result=expression(branch.actions[-1], result[1], state),
                label=label,
                error=prelude["error"],
            )
        )

    return name, OPERATION_CODE.substitute(
        name=name,
        signature=" -> ".join(
            [*operation.arguments.values(), f"State {module} {operation.result}"]
        ),
        state_function="Control.Monad.State.Strict.state"
        if "state" in fields
        else "state",
        binding=" ".join([name, *arguments.values()]),
        branches="\n\n        ".join(branches),
        dispatch="\n".join(
            DISPATCH.substitute(index=index) for index in range(len(branches))
        ),
        label=label,
        otherwise=prelude["otherwise"],
        error=prelude["error"],
    )


def translate(source):
    if not re.fullmatch(r"[a-z][A-Za-z0-9_]*", source.stem):
        raise ValueError(
            f"{source}: expected a file stem beginning with a lowercase letter"
        )
    module = source.stem[0].upper() + source.stem[1:]
    fields, operations = parse_spec(source)
    rendered = [
        render_operation(source, module, fields, operation) for operation in operations
    ]
    return MODULE.substitute(
        source=source.name,
        module=module,
        exports=", ".join(name for name, _ in rendered),
        fields="\n    , ".join(
            f"{name} :: {type_name}" for name, type_name in fields.items()
        ),
        operations="\n\n".join(code for _, code in rendered),
    )


def main():
    parser = argparse.ArgumentParser(
        description="Translate an object specification to Haskell."
    )
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    try:
        args.output.write_text(translate(args.source), encoding="utf-8")
    except (OSError, ValueError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
