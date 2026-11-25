import argparse
import re
from dataclasses import dataclass
from functools import cache
from json import loads
from os.path import relpath
from pathlib import Path
from string import Template
from textwrap import indent

IDENTIFIER = r"[a-z_][A-Za-z0-9_]*"
TYPE_NAME = r"[A-Z][A-Za-z0-9_]*"
ENUM = re.compile(rf"enum\s+({TYPE_NAME})\s*=\s*({TYPE_NAME}(?:\s*\|\s*{TYPE_NAME})*)")
DECLARATION = re.compile(rf"({IDENTIFIER}):\s*(.+)")
FIELD_DECLARATION = re.compile(rf"({IDENTIFIER}):\s*([^=]+?)(?:\s*=\s*(.+))?")
IMPORT = re.compile(r"import\s+([A-Za-z0-9_./-]+\.spec)")
OPERATION = re.compile(rf"({IDENTIFIER})\((.*)\)\s*->\s*(.+):")
ASSIGNMENT = re.compile(rf"self\.({IDENTIFIER})\s*=(?!=)\s*(.+)")
BINDING = rf"({IDENTIFIER})\s*=(?!=)\s*(.+)"
LOCAL_BINDING = re.compile(rf"let\s+{BINDING}")
ACTION_BINDING = re.compile(rf"(?:let\s+)?{BINDING}")
METHOD_NAME = rf"({IDENTIFIER})\.({IDENTIFIER})"
OBJECT_CALL = re.compile(rf"{METHOD_NAME}\((.*)\)")
FLOW = re.compile(rf"{METHOD_NAME}:\s*{METHOD_NAME}")
MATCH_CONDITION = re.compile(r"match\s*\((.+),\s*(.+)\)")
CONS_PATTERN = re.compile(rf"\(\s*({IDENTIFIER})\s*:\s*({IDENTIFIER})\s*\)")
JUST_PATTERN = re.compile(rf"Just\s*\(\s*({IDENTIFIER})\s*\)")
ENTRY_TARGET = re.compile(r"([A-Za-z0-9_][A-Za-z0-9_-]*):")
SYNC_CALL = re.compile(rf"([A-Z][A-Za-z0-9_]*)\.({IDENTIFIER})\((.*)\)")
GUARD_CALL = re.compile(r"([A-Z][A-Za-z0-9_]*)\(\s*self\s*\)")
CV_CONDITION = re.compile(r"CV\s*==\s*\(" + ",".join([r"\s*(-?[0-9]+)\s*"] * 4) + r"\)")
GUARDS = {
    "GuardSpinLock": "guardSpinLock",
    "GuardSmpAtomic": "guardSmpAtomic",
}
VISIBILITIES = {
    "FULLSCOPE_CV": "fullScopeCV",
    "CPUSCOPE_CV": "cpuScopeCV",
}
SYNC_PRIMITIVES = {
    "LocalIrq.enable": "localIrqEnable",
    "LocalIrq.disable": "localIrqDisable",
    "Preemption.enable": "preemptionEnable",
    "Preemption.disable": "preemptionDisable",
    "LocalMultiTasks.enable": "localMultiTasksEnable",
    "RemoteCpus.enable": "remoteCpusEnable",
}
STRING = r'"(?:\\.|[^"\\])*"'
QUOTED = STRING + r"|'(?:\\.|[^'\\])*'"
ARGUMENT_SEPARATORS = re.compile(rf"{QUOTED}|([(),\[\]])")
VALUE_NAMES = {"show", "length", "last", "True", "False", "Nothing", "Just"}
BINDING_KEYWORDS = {
    "case", "class", "data", "default", "deriving", "do", "else", "if", "import",
    "in", "infix", "infixl", "infixr", "instance", "let", "module", "newtype",
    "of", "then", "type", "where", "self", "match", "_",
}
TOKEN = re.compile(
    QUOTED + rf"|(?P<object>{IDENTIFIER})\.(?P<field>{IDENTIFIER})"
    rf"|(?P<enum>{TYPE_NAME})\.(?P<variant>{TYPE_NAME})"
    r"|(?P<name>[A-Za-z_][A-Za-z0-9_]*)"
    r"|[0-9]+(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?"
    r"|==|/=|<=|>=|&&|\|\||\+\+|[-+*/<>(),\[\]]|\s+"
)

TEMPLATE_DIR = Path(__file__).resolve().with_name("templates")


@cache
def load_template(name, *, fragment=False):
    source = (TEMPLATE_DIR / f"{name}.hs.tmpl").read_text(encoding="utf-8")
    return Template(source.removesuffix("\n") if fragment else source)


@dataclass(frozen=True)
class SpecType:
    name: str
    element: "SpecType | None" = None

    def render(self, resolve):
        if self.element is None:
            return resolve(self.name)
        value = self.element.render(resolve)
        return f"[{value}]" if self.name == "[]" else f"(Maybe {value})"


def parse_type(source, number, text):
    text = text.strip()
    if text.startswith("[") and text.endswith("]"):
        return SpecType("[]", parse_type(source, number, text[1:-1]))
    maybe = re.fullmatch(r"Maybe\s*<(.+)>", text)
    if maybe:
        return SpecType("Maybe", parse_type(source, number, maybe[1]))
    if text == "()" or re.fullmatch(TYPE_NAME, text) and text != "Maybe":
        return SpecType(text)
    raise ValueError(f"{source}:{number}: invalid type {text!r}")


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
    arguments: dict[str, SpecType]
    result: SpecType
    visibility: str | None
    guards: list[Line]
    protected_by: list[Line]
    branches: list[Branch]


@dataclass
class Field:
    kind: SpecType
    default: str | None
    number: int


@dataclass
class ObjectSpec:
    source: Path
    imports: dict[str, Path]
    visibility: str | None
    guards: list[Line]
    enums: dict[str, list[str]]
    fields: dict[str, Field]
    operations: dict[str, Operation]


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
    name = "".join(part[0].upper() + part[1:] for part in source.stem.split("_") if part)
    if name in {"Gv", "Main", "OperationHooks"}:
        raise ValueError(f"{source}: reserved generated name {name}")
    return name


def read_spec(source):
    lines = [
        Line(number, len(raw) - len(raw.lstrip(" ")), raw.strip())
        for number, raw in enumerate(source.read_text(encoding="utf-8").splitlines(), 1)
        if raw.strip() and not raw.lstrip().startswith("#")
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


def enum_constructor(source, number, token, enums):
    name, variant = token["enum"], token["variant"]
    if variant not in enums.get(name, ()):
        raise ValueError(f"{source}:{number}: unknown enum value {token[0]}")
    return name + variant


def constant_expression(source, number, value, enums, qualifier=""):
    pieces = []
    for token in expression_tokens(source, number, value):
        if token["field"] or (token["name"] and token["name"] not in VALUE_NAMES):
            raise ValueError(
                f"{source}:{number}: expected a constant expression, got {token[0]}"
            )
        if token["enum"]:
            pieces.append(qualifier + enum_constructor(source, number, token, enums))
        else:
            pieces.append(token[0])
    return "".join(pieces)


def call_arguments(source, number, parameters):
    args = []
    if parameters.strip():
        start = 0
        brackets = []
        for separator in ARGUMENT_SEPARATORS.finditer(parameters):
            mark = separator[1]
            if mark in {"(", "["}:
                brackets.append(")" if mark == "(" else "]")
            elif mark in {")", "]"}:
                if not brackets or brackets.pop() != mark:
                    raise ValueError(f"{source}:{number}: unbalanced call arguments")
            elif mark == "," and not brackets:
                args.append(parameters[start : separator.start()].strip())
                start = separator.end()
        if brackets:
            raise ValueError(f"{source}:{number}: unbalanced call arguments")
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

    def section(header, indentation=4):
        nonlocal index
        take(indentation, re.compile(header), header)
        start = index
        while index < len(lines) and lines[index].indent == indentation + 4:
            index += 1
        return lines[start:index]

    def metadata(indentation, headings):
        visibility = None
        sections = {}
        while index < len(lines) and lines[index].indent == indentation:
            line = lines[index]
            heading, separator, _ = line.text.partition(":")
            if not separator:
                break
            if heading == "visibility":
                if visibility is not None:
                    raise ValueError(f"{source}:{line.number}: duplicate visibility:")
                expected = " or ".join(VISIBILITIES)
                match, _ = take(
                    indentation,
                    re.compile(r"visibility:\s*([A-Z][A-Z0-9_]*)"),
                    f"visibility: {expected}",
                )
                visibility = match[1]
                if visibility not in VISIBILITIES:
                    raise ValueError(
                        f"{source}:{line.number}: unknown visibility {visibility}"
                        f"; expected {expected}"
                    )
            elif heading in headings:
                if heading in sections:
                    raise ValueError(f"{source}:{line.number}: duplicate {heading}:")
                sections[heading] = section(f"{heading}:", indentation)
            else:
                break
        return visibility, sections

    object_visibility, object_sections = metadata(0, {"guards", "types"})
    enums = {}
    for line in object_sections.get("types", []):
        declaration = ENUM.fullmatch(line.text)
        if not declaration:
            raise ValueError(f"{source}:{line.number}: expected enum Type = Variant | Variant")
        name, variants = declaration.groups()
        values = [value.strip() for value in variants.split("|")]
        if name in enums or len(values) != len(set(values)):
            raise ValueError(f"{source}:{line.number}: duplicate enum or variant in {name}")
        enums[name] = values
    take(0, re.compile("props:"), "props:")
    fields = {}
    while index < len(lines) and lines[index].indent == 4:
        field, number = take(
            4, FIELD_DECLARATION, "a field declaration (name: Type = value)"
        )
        name, type_name, default = field.groups()
        if name in fields:
            raise ValueError(f"{source}:{number}: duplicate field {name}")
        fields[name] = Field(parse_type(source, number, type_name), default, number)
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
            if argument in arguments or argument in BINDING_KEYWORDS | VALUE_NAMES:
                raise ValueError(
                    f"{source}:{number}: invalid or duplicate argument {argument}"
                )
            arguments[argument] = parse_type(source, number, type_name)

        visibility, sections = metadata(4, {"guards", "protected_by"})
        guards = sections.get("guards", [])
        protected_by = sections.get("protected_by", [])
        for line in protected_by:
            if not re.fullmatch(IDENTIFIER, line.text):
                raise ValueError(
                    f"{source}:{line.number}: expected an object name in protected_by"
                )

        branches = [
            Branch(section("requires:"), section("actions:"), section("ensures:"))
        ]
        while index < len(lines) and lines[index].indent == 4:
            branches.append(
                Branch(section("requires:"), section("actions:"), section("ensures:"))
            )
        operations[name] = Operation(
            name, arguments, parse_type(source, number, result),
            visibility, guards, protected_by, branches,
        )
    if not operations:
        raise ValueError(f"{source}: expected at least one operation")
    return ObjectSpec(
        source,
        imports,
        object_visibility,
        object_sections.get("guards", []),
        enums,
        fields,
        operations,
    )


def visible_specs(spec, objects):
    return [spec, *(objects[name] for name in spec.imports if name != spec.source.stem)]


def visible_enums(specs):
    return {name: variants for spec in specs for name, variants in spec.enums.items()}


def render_operation(spec, operation, state_imports, qualified_imports, objects):
    source = spec.source
    fields = spec.fields
    object_name = source.stem
    label = f"{object_name}.{operation.name}"
    name = f"{object_name}_{operation.name}"
    visibility = operation.visibility or spec.visibility or "FULLSCOPE_CV"
    qualified_imports.add("Runtime.Contention")
    guards = []
    for line in [*spec.guards, *operation.guards]:
        call = GUARD_CALL.fullmatch(line.text)
        if not call or call[1] not in GUARDS:
            expected = " or ".join(f"{guard}(self)" for guard in GUARDS)
            raise ValueError(f"{source}:{line.number}: expected {expected}")
        qualified_imports.add("Runtime.SyncPrimitives")
        guards.append(f'Runtime.SyncPrimitives.{GUARDS[call[1]]} "{object_name}"')

    scope = visible_specs(spec, objects)
    enums = visible_enums(scope)
    own_module = module_name(source)
    imported_types = {module_name(item.source) for item in scope} | enums.keys()

    local_names = {
        "gv",
        "before",
        "after",
        "result",
        "updated",
        "get",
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
    bindings = arguments.copy()
    object_field = f"Gv.{source.stem}"

    def type_reference(type_name):
        if type_name != own_module and type_name in imported_types:
            qualified_imports.add("Gv")
            return f"Gv.{type_name}"
        return type_name

    def bind(line, name):
        if name in bindings or name in BINDING_KEYWORDS | VALUE_NAMES:
            raise ValueError(f"{source}:{line.number}: invalid or duplicate binding {name}")
        bindings[name] = f"{name}'" if name in local_names else name
        return bindings[name]

    def expression(line, value, self_state, *, snapshot=None):
        pieces = []
        reads_state = False
        for token in expression_tokens(source, line.number, value):
            text = token[0]
            field = token["field"]
            identifier = token["name"]
            if field:
                target = token["object"]
                if target == "self":
                    if field not in fields:
                        raise ValueError(
                            f"{source}:{line.number}: unknown field {field}"
                        )
                    text = f"(Gv.{object_name}_{field} {self_state})"
                else:
                    if snapshot is None:
                        raise ValueError(
                            f"{source}:{line.number}: {text} is only allowed in requires or ensures"
                        )
                    target_source = spec.imports.get(target)
                    if target_source is None:
                        raise ValueError(
                            f"{source}:{line.number}: object {target} needs a direct import"
                        )
                    target_spec = (
                        objects[target]
                        if objects is not None
                        else parse_spec(target_source)
                    )
                    if field not in target_spec.fields:
                        raise ValueError(
                            f"{source}:{line.number}: unknown field {text}"
                        )
                    text = f"(Gv.{target}_{field} (Gv.{target} {snapshot}))"
                reads_state = True
                qualified_imports.add("Gv")
            elif token["enum"]:
                qualified_imports.add("Gv")
                text = f"Gv.{enum_constructor(source, line.number, token, enums)}"
            elif identifier in bindings:
                text = bindings[identifier]
            elif identifier and identifier not in VALUE_NAMES:
                raise ValueError(f"{source}:{line.number}: unknown name {identifier}")
            pieces.append(text)
        return "".join(pieces), reads_state

    def contract_expression(line, value, snapshot):
        return expression(line, value, f"({object_field} {snapshot})", snapshot=snapshot)

    def contract_condition(line, snapshot):
        if re.match(r"CV\b", line.text):
            comparison = CV_CONDITION.fullmatch(line.text)
            if not comparison:
                raise ValueError(f"{source}:{line.number}: expected CV == (a, b, c, d)")
            qualified_imports.update(("Gv", "Runtime.Contention"))
            expected = ", ".join(comparison.groups())
            return f"Runtime.Contention.cvLevels (Gv.cv {snapshot}) == ({expected})", True
        return contract_expression(line, line.text, snapshot)

    def contract_binding(line, local, snapshot):
        name, value = local.groups()
        rendered, reads = contract_expression(line, value, snapshot)
        return f"let {bind(line, name)} = {rendered}", reads

    def conditions(lines, snapshot):
        expressions = []
        declarations = []
        reads_state = False
        for line in lines:
            local = LOCAL_BINDING.fullmatch(line.text)
            if local:
                declaration, reads = contract_binding(line, local, snapshot)
                declarations.append(declaration)
            else:
                value, reads = contract_condition(line, snapshot)
                expressions.append(value)
            reads_state |= reads
        if reads_state:
            state_imports.add("get")
        if len(expressions) <= 1:
            condition = next(iter(expressions), "True")
        else:
            condition = " && ".join(f"({value})" for value in expressions)
        return condition, declarations, reads_state

    def branch_guards(lines):
        guards = []
        reads_state = False
        for line in lines:
            local = LOCAL_BINDING.fullmatch(line.text)
            match = MATCH_CONDITION.fullmatch(line.text)
            if local:
                guard, reads = contract_binding(line, local, "before")
            elif match:
                value, pattern = (part.strip() for part in match.groups())
                value, reads = contract_expression(line, value, "before")
                cons = CONS_PATTERN.fullmatch(pattern)
                just = JUST_PATTERN.fullmatch(pattern)
                if cons:
                    head, tail = (bind(line, variable) for variable in cons.groups())
                    pattern = f"({head} : {tail})"
                elif just:
                    pattern = f"Just {bind(line, just[1])}"
                elif pattern not in {"[]", "Nothing"}:
                    raise ValueError(f"{source}:{line.number}: unsupported match pattern {pattern}")
                guard = f"{pattern} <- {value}"
            else:
                condition, reads = contract_condition(line, "before")
                guard = f"({condition})"
            guards.append(guard)
            reads_state |= reads
        if reads_state:
            state_imports.add("get")
        return ", ".join(guards), reads_state

    def render_action(line):
        assignment = ASSIGNMENT.fullmatch(line.text)
        if assignment:
            field, value = assignment.groups()
            if field not in fields:
                raise ValueError(f"{source}:{line.number}: unknown field {field}")
            rendered, _ = expression(line, value, "self")
            state_imports.add("state")
            qualified_imports.add("Gv")
            return load_template("assignment", fragment=True).substitute(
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
            if target == "self":
                target = source.stem
            target_source = source if target == source.stem else spec.imports.get(target)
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
    dispatch = []
    first = operation.branches[0]
    direct = len(operation.branches) == 1 and not (first.requires or first.ensures)
    reads_before = False
    fallback_guard = "otherwise"
    for index, branch in enumerate(operation.branches):
        bindings = arguments.copy()
        guard_bindings = any(
            LOCAL_BINDING.fullmatch(line.text) or MATCH_CONDITION.fullmatch(line.text)
            for line in branch.requires
        )
        if guard_bindings:
            qualified_imports.add("GHC.Exts")
            fallback_guard = "otherwise, GHC.Exts.considerAccessible"
            guard, reads = branch_guards(branch.requires)
            requires_definition = ""
        else:
            requires, _, reads = conditions(branch.requires, "before")
            guard = f"requires{index}"
            requires_definition = f"requires{index} = {requires}\n        "
        reads_before |= reads
        action = f"action{index}" + "".join(
            f" {bindings[name]}" for name in bindings if name not in arguments
        )

        if not branch.actions:
            raise ValueError(f"{source}: {label} branch {index} needs an action")
        actions = []
        for line in branch.actions[:-1]:
            local = ACTION_BINDING.fullmatch(line.text)
            if local:
                value = render_action(Line(line.number, line.indent, local[2]))
                actions.append(f"{bind(line, local[1])} <- {value}")
            else:
                actions.append(f"_ <- {render_action(line)}")
        last = branch.actions[-1]
        if ACTION_BINDING.fullmatch(last.text):
            raise ValueError(f"{source}:{last.number}: return a value after the local binding")
        last_action = render_action(last)
        ensures_definition = ""
        if branch.ensures:
            ensures, declarations, reads_after = conditions(branch.ensures, "after")
            actions.append(f"result <- {last_action}")
            condition = f"ensures{index}" + "".join(
                f" {bindings[name]}" for name in bindings if name not in arguments
            )
            if reads_after:
                condition += " after"
                actions.append("after <- get")
            actions.extend(declarations)
            ensures_definition = f"{condition} = {ensures}\n        "
            actions.append(
                load_template("ensures", fragment=True).substitute(
                    index=index, condition=condition, label=label
                )
            )
        else:
            actions.append(last_action)
        action_body = "\n".join(actions)
        if direct:
            body = indent(action_body, "    ")
            continue
        branches.append(
            load_template("branch", fragment=True).substitute(
                requires_definition=requires_definition,
                ensures_definition=ensures_definition,
                action=action,
                body=indent(action_body, "            "),
            )
        )
        dispatch.append(load_template("dispatch", fragment=True).substitute(
            guard=guard, action=action
        ))
    if not direct:
        body = load_template("branch-selection", fragment=True).substitute(
            initial_state="    before <- get\n" if reads_before else "",
            branches="\n\n        ".join(branches),
            dispatch="\n".join(dispatch),
            fallback_guard=fallback_guard,
            label=label,
        )

    return (
        name,
        not direct,
        load_template("operation", fragment=True).substitute(
            name=name,
            signature=" -> ".join(
                [
                    *(kind.render(type_reference) for kind in operation.arguments.values()),
                    f"StateT Gv IO {operation.result.render(type_reference)}",
                ]
            ),
            binding=" ".join([name, *arguments.values()]),
            object_name=object_name,
            operation_name=operation.name,
            visibility=f"Runtime.Contention.{VISIBILITIES[visibility]}",
            guards=", ".join(guards),
            protected_by=", ".join(
                haskell_string(line.text) for line in operation.protected_by
            ),
            body=body,
        ),
    )


def translate(spec, objects=None):
    if objects is None:
        objects = {**load_objects(spec.imports), spec.source.stem: spec}
    module = module_name(spec.source)
    state_imports = {"StateT"}
    qualified_imports = set()
    rendered = [
        render_operation(spec, operation, state_imports, qualified_imports, objects)
        for operation in spec.operations.values()
    ]
    return load_template("object").substitute(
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
    for spec in objects.values():
        for operation in spec.operations.values():
            for line in operation.protected_by:
                if line.text not in objects:
                    raise ValueError(
                        f"{spec.source}:{line.number}: unknown protected_by object {line.text}"
                    )
    return dict(sorted(objects.items()))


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


def haskell_string(value):
    escaped = []
    for char in value:
        if char in '\\"':
            escaped.append("\\" + char)
        elif not char.isprintable():
            escaped.append(f"\\{ord(char)}\\&")
        else:
            escaped.append(char)
    return '"' + "".join(escaped) + '"'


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

        result_check = ""
        if tail and tail[-1].indent == indentation and tail[-1].text.startswith("expect_result:"):
            expected = result_expectation(source, tail.pop())
            entry_name = haskell_string(f"{target}.{method}({parameters})")
            result_check = f"checkResult {entry_name} {expected}"
        programs[name] = EntryProgram(contention_vector, (invocation,), result_check)

        flows = []
        if tail:
            header, *flows = tail
            if header.indent != indentation or header.text != "flows:":
                raise ValueError(f"{source}:{header.number}: expected flows: or expect_result:")
            if not flows:
                raise ValueError(f"{source}:{header.number}: flows needs at least one declaration")

        for line in flows:
            flow = FLOW.fullmatch(line.text)
            if line.indent != indentation + 4 or not flow:
                raise ValueError(
                    f"{source}:{line.number}: expected an indented object.operation: object.operation"
                )
            target, method, before_target, before_method = flow.groups()
            after = resolve_entry_call(
                source, line.number, target, method, "", imports, objects
            )
            before = resolve_entry_call(
                source, line.number, before_target, before_method, "", imports, objects
            )
            base = f"{name}_{after.binding}"
            flow_name = base
            suffix = 2
            while flow_name in targets or flow_name in programs:
                flow_name = f"{base}_{suffix}"
                suffix += 1
            programs[flow_name] = EntryProgram(contention_vector, (before, after))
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


def translate_global(source, specs):
    def record(name, fields, deriving):
        declarations = "\n    , ".join(
            f"{field} :: {type_name}" for field, type_name in fields
        )
        return load_template("record", fragment=True).substitute(
            name=name, fields=f"\n    {{ {declarations}\n    }}" if declarations else "",
            deriving=deriving,
        )

    objects = []
    globals_fields = [("cv", "ContentionVector")]
    initial_objects = []
    type_owners = {"Gv": source, "ContentionVector": source}
    constructors = {"Gv"}
    for spec in specs.values():
        module = module_name(spec.source)
        for name in [module, *spec.enums]:
            if name in type_owners:
                raise ValueError(f"{spec.source}: duplicate generated type {name} from {type_owners[name]}")
            type_owners[name] = spec.source
        constructors.add(module)
    for spec in specs.values():
        for name, variants in spec.enums.items():
            variants = [name + variant for variant in variants]
            for variant in variants:
                if variant in constructors:
                    raise ValueError(f"{spec.source}: duplicate generated constructor {variant}")
                constructors.add(variant)
            objects.append(load_template("enum", fragment=True).substitute(
                name=name, variants=" | ".join(variants)
            ))
    for name, spec in specs.items():
        module = module_name(spec.source)
        scope = visible_specs(spec, specs)
        enums = visible_enums(scope)
        visible_sources = {item.source for item in scope}
        fields = []
        defaults = []
        for field_name, field in spec.fields.items():
            if field.default is None:
                raise ValueError(
                    f"{spec.source}:{field.number}: missing default for {field_name}"
                )
            def resolve(type_name):
                target = type_owners.get(type_name)
                if target is not None and target != source and target not in visible_sources:
                    raise ValueError(
                        f"{spec.source}:{field.number}: type {type_name} needs a direct import"
                    )
                return type_name

            selector = f"{name}_{field_name}"
            fields.append((selector, field.kind.render(resolve)))
            value = constant_expression(spec.source, field.number, field.default, enums)
            defaults.append(f"{selector} = {value}")
        objects.append(record(module, fields, "Eq, Show"))
        globals_fields.append((name, module))
        initializer = module + (" {" + ", ".join(defaults) + "}" if defaults else "")
        initial_objects.append(f"    , {name} = {initializer}")
    return load_template("gv").substitute(
        sources=", ".join(
            relpath(spec.source, source.parent) for spec in specs.values()
        ),
        objects="\n\n".join(objects),
        global_record=record("Gv", globals_fields, "Show"),
        initial_objects="\n".join(initial_objects),
    )


def make_dependencies(objects, programs):
    sources = " ".join(relpath(spec.source) for spec in objects.values())
    modules = " ".join(f"{name}.hs" for name in objects)
    # Empty rules let Make refresh the import list when a dependency is removed.
    removed_sources = f"\n{sources}:\n" if sources else ""
    return (
        f"IMPORTED_SPECS := {sources}\nOBJECT_MODULES := {modules}\n"
        f"PROGRAMS := {' '.join(programs)}\n{removed_sources}"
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
            if args.make_deps:
                args.output.write_text(
                    make_dependencies(objects, programs), encoding="utf-8"
                )
            else:
                files = {
                    "gv.hs": translate_global(source, objects),
                    **{
                        f"{name}.hs": translate(spec, objects)
                        for name, spec in objects.items()
                    },
                    **{
                        f"entries/{name}.hs": translate_main(source, program)
                        for name, program in programs.items()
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
