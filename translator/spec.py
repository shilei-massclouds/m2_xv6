"""Parse object specifications and resolve their imports."""

import re
from dataclasses import dataclass
from pathlib import Path

IDENTIFIER = r"[a-z_][A-Za-z0-9_]*"
TYPE_NAME = r"[A-Z][A-Za-z0-9_]*"
ENUM = re.compile(rf"enum\s+({TYPE_NAME})\s*=\s*(.+)")
ENUM_MEMBER = re.compile(rf"({TYPE_NAME})(?:\s*=\s*(-?[0-9]+))?")
TYPE_ALIAS = re.compile(rf"type\s+({TYPE_NAME})\s*=\s*(.+)")
STRUCT = re.compile(rf"struct\s+({TYPE_NAME}):")
INSTANCE = re.compile(r"instance:\s*(singleton|dynamic|abstract)")
DECLARATION = re.compile(rf"({IDENTIFIER}):\s*(.+)")
FIELD_DECLARATION = re.compile(rf"({IDENTIFIER}):\s*([^=]+?)(?:\s*=\s*(.+))?")
IMPORT = re.compile(r"import\s+([A-Za-z0-9_./-]+\.spec)")
EXTENDS = re.compile(r"extends\s+([A-Za-z0-9_./-]+\.spec)")
STORED_IN = re.compile(rf"stored_in:\s*({IDENTIFIER})\.({IDENTIFIER})")
OPERATION = re.compile(rf"(?:(query)\s+)?({IDENTIFIER})\((.*)\)\s*->\s*(.+):")
METHOD_NAME = rf"({IDENTIFIER})\.({IDENTIFIER})"
OBJECT_CALL = re.compile(rf"{METHOD_NAME}\((.*)\)")
NEXT_HOP = re.compile(rf"nexthop:\s*(?:self\.)?({IDENTIFIER})\((.*)\)")
VISIBILITIES = {
    "FULLSCOPE_CV": "fullScopeCV",
    "CPUSCOPE_CV": "cpuScopeCV",
    "TASKPRIVATE_CV": "taskPrivateCV",
}
STRING = r'"(?:\\.|[^"\\])*"'
QUOTED = STRING + r"|'(?:\\.|[^'\\])*'"
ARGUMENT_SEPARATORS = re.compile(rf"{QUOTED}|([(),\[\]])")
VALUE_NAMES = {"show", "length", "last", "replicate", "take", "drop", "True", "False", "Nothing", "Just"}
TOKEN_TYPES = {"StringToken", "TokenLength"}
TOKEN_CONSTANTS = {"emptyToken", "zeroLength"}
TOKEN_FUNCTIONS = {
    "tokenLength": (1, "TokenLength"),
    "addLength": (2, "TokenLength"),
    "lengthAtMost": (2, "Bool"),
    "concatTokens": (1, "StringToken"),
    "writeToken": (3, "StringToken"),
    "readToken": (3, "StringToken"),
}
LIST_FUNCTIONS = {
    "elemIndex": "Data.List.elemIndex",
    "index_of": "Data.List.elemIndex",
    "list_at": "(!!)",
    "replace_at": "Runtime.List.replaceAt",
}
BINDING_KEYWORDS = {
    "case", "class", "data", "default", "deriving", "do", "else", "if", "import",
    "in", "infix", "infixl", "infixr", "instance", "let", "module", "newtype",
    "of", "then", "type", "where", "self", "current", "match", "_",
}
RESERVED_BINDINGS = BINDING_KEYWORDS | VALUE_NAMES | LIST_FUNCTIONS.keys() | TOKEN_CONSTANTS | TOKEN_FUNCTIONS.keys()
TOKEN = re.compile(
    QUOTED + rf"|(?P<object>{IDENTIFIER})\.(?P<field>{IDENTIFIER})"
    rf"|(?P<enum>{TYPE_NAME})\.(?:(?P<variant>{TYPE_NAME})(?P<enum_code>\.code\b)?|(?P<decode>decode)\b)"
    rf"|(?P<member>\.{IDENTIFIER})"
    r"|(?P<name>[A-Za-z_][A-Za-z0-9_]*)"
    r"|[0-9]+(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?"
    r"|==|/=|<=|>=|&&|\|\||\+\+|(?P<assignment>=)|[-+*/<>&(),\[\]]|\s+"
)


@dataclass(frozen=True)
class SpecType:
    name: str
    element: "SpecType | None" = None

    def render(self, resolve):
        if self.element is None:
            return resolve(self.name)
        value = self.element.render(resolve)
        return f"[{value}]" if self.name == "[]" else f"(Maybe {value})"


@dataclass
class Line:
    number: int
    indent: int
    text: str


@dataclass
class NextHop:
    method: str
    arguments: list[str]
    number: int


@dataclass
class Branch:
    requires: list[Line]
    actions: list[Line]
    ensures: list[Line]
    nexthop: NextHop | None = None


@dataclass
class Operation:
    source: Path
    name: str
    query: bool
    arguments: dict[str, SpecType]
    result: SpecType
    visibility: str | None
    guards: list[Line]
    protected_by: list[Line]
    branches: list[Branch]

    @property
    def has_nexthop(self):
        return any(branch.nexthop is not None for branch in self.branches)


@dataclass
class Field:
    kind: SpecType
    default: str | None
    number: int
    source: Path


@dataclass
class ObjectSpec:
    source: Path
    imports: dict[str, Path]
    instance: str
    initial_cv: tuple[list[int], list[str]] | None
    initial_current: dict[str, Field] | None
    visibility: str | None
    guards: list[Line]
    enums: dict[str, dict[str, int]]
    aliases: dict[str, SpecType]
    structs: dict[str, dict[str, Field]]
    fields: dict[str, Field]
    operations: dict[str, Operation]
    parent: Path | None
    stored_in: tuple[str, str] | None

    @property
    def declares_flow(self):
        return self.initial_cv is not None or self.initial_current is not None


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


def module_name(source):
    if not re.fullmatch(r"[a-z][A-Za-z0-9_]*", source.stem):
        raise ValueError(f"{source}: expected a lowercase object name")
    if source.stem in {
        "cv",
        "activeFlow",
        "flowStates",
        "spinLocks",
        "nextTokenId",
        "freshStringToken",
        *TOKEN_CONSTANTS,
        "globals",
        "current",
        "flowTarget",
        "initialFlowCV",
        "setCV",
        "activateFlow",
        "forgetProcFlow",
        "gv",
        "main",
        "initialGv",
        "operation_hooks",
        "operationHooks",
    }:
        raise ValueError(f"{source}: reserved object name {source.stem}")
    name = "".join(part[0].upper() + part[1:] for part in source.stem.split("_") if part)
    if name in {"Gv", "Main", "OperationHooks", "RuntimeState", "FlowLocal", "Current"}:
        raise ValueError(f"{source}: reserved generated name {name}")
    return name


def read_spec(source):
    def indentation(raw):
        width = len(raw) - len(raw.lstrip(" \t"))
        return len(raw[:width].expandtabs(4))

    lines = [
        Line(number, indentation(raw), raw.strip())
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


def expression_tokens(source, number, value, *, allow_assignment=False):
    offset = 0
    while offset < len(value):
        token = TOKEN.match(value, offset)
        if (
            not token
            or value.startswith("--", offset)
            or (token["assignment"] and not allow_assignment)
        ):
            raise ValueError(
                f"{source}:{number}: unsupported expression near {value[offset:]!r}"
            )
        yield token
        offset = token.end()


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


def enum_members(source, number, name, declaration):
    members = {}
    for part in declaration.split("|"):
        member = ENUM_MEMBER.fullmatch(part.strip())
        if not member:
            raise ValueError(f"{source}:{number}: invalid member in {name}: {part.strip()!r}")
        variant, code = member.groups()
        if variant in members:
            raise ValueError(f"{source}:{number}: duplicate variant in {name}: {variant}")
        members[variant] = int(code) if code is not None else None
    explicit = {variant: code for variant, code in members.items() if code is not None}
    if not explicit:
        return {variant: index for index, variant in enumerate(members)}
    if len(explicit) != len(members):
        raise ValueError(f"{source}:{number}: specify a code for every member of {name}")
    if len(explicit) != len(set(explicit.values())):
        raise ValueError(f"{source}:{number}: duplicate code in {name}")
    return explicit


def parse_spec(source, *, abstract=False):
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

    def section(header, indentation=4, *, nested=False):
        nonlocal index
        take(indentation, re.compile(header), header)
        start = index
        while index < len(lines) and lines[index].indent > indentation:
            if not nested and lines[index].indent != indentation + 4:
                break
            index += 1
        return lines[start:index]

    def branch(query):
        requires = section("requires:")
        actions = section("actions:")
        ensures = section("ensures:")
        hop = None
        if index < len(lines) and lines[index].indent == 4 and lines[index].text.startswith("nexthop:"):
            target, number = take(4, NEXT_HOP, "nexthop: method(...) on the same object")
            if query:
                raise ValueError(f"{source}:{number}: a query cannot declare a nexthop")
            hop = NextHop(target[1], call_arguments(source, number, target[2]), number)
        return Branch(requires, actions, ensures, hop)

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
                sections[heading] = section(f"{heading}:", indentation, nested=heading == "types")
            else:
                break
        return visibility, sections

    parent = None
    if lines and lines[0].text.split()[0] == "extends":
        declaration, number = take(0, EXTENDS, "extends path/to/parent.spec")
        if abstract:
            raise ValueError(f"{source}:{number}: an abstract specification cannot extend another")
        target = (source.parent / declaration[1]).resolve()
        if not target.is_file():
            raise ValueError(f"{source}:{number}: missing parent specification {declaration[1]}")
        parent = parse_spec(target, abstract=True)
        for name, path in parent.imports.items():
            if imports.setdefault(name, path) != path:
                raise ValueError(f"{source}:{number}: conflicting import {name} from parent {target}")

    instance = "singleton"
    if index < len(lines) and lines[index].text.startswith("instance:"):
        declaration, _ = take(0, INSTANCE, "instance: singleton, dynamic, or abstract")
        instance = declaration[1]
    if abstract and instance != "abstract":
        raise ValueError(f"{source}: an extends target must declare instance: abstract")
    if not abstract and instance == "abstract":
        raise ValueError(f"{source}: use extends to reference an abstract specification")
    if parent and instance != "singleton":
        raise ValueError(f"{source}: only a singleton specification can extend an abstract specification")
    stored_in = None
    if index < len(lines) and lines[index].text.startswith("stored_in:"):
        declaration, number = take(0, STORED_IN, "stored_in: object.field")
        stored_in = declaration.groups()
        if instance != "dynamic" or stored_in[0] not in imports:
            raise ValueError(f"{source}:{number}: stored_in requires a dynamic instance and a direct table import")
    object_visibility, object_sections = metadata(0, {"guards", "types", "initial_cv", "initial_current"})
    if stored_in and {"initial_cv", "initial_current"}.intersection(object_sections):
        raise ValueError(f"{source}: stored instances use the caller's flow state")
    if abstract and (object_visibility is not None or object_sections):
        raise ValueError(f"{source}: an abstract specification can declare only imports, props, and methods")
    initial_cv = None
    if "initial_cv" in object_sections:
        rows = object_sections["initial_cv"]
        if len(rows) != 2:
            raise ValueError(f"{source}: initial_cv needs a counts tuple and a protections tuple")
        parsed = []
        for row, item in zip(rows, (r"-?[0-9]+", r"Global|self|Nothing")):
            pattern = r"\(\s*" + r"\s*,\s*".join([f"({item})"] * 4) + r"\s*\)"
            match = re.fullmatch(pattern, row.text)
            if not match:
                raise ValueError(f"{source}:{row.number}: expected an initial_cv tuple of four {item} values")
            parsed.append(match.groups())
        initial_cv = ([int(value) for value in parsed[0]], list(parsed[1]))
    enums = {}
    aliases = {}
    structs = {}

    def add_field(fields, line):
        declaration = FIELD_DECLARATION.fullmatch(line.text)
        if not declaration:
            raise ValueError(f"{source}:{line.number}: expected a field declaration (name: Type = value)")
        name, type_name, default = declaration.groups()
        if name in fields:
            raise ValueError(f"{source}:{line.number}: duplicate field {name}")
        fields[name] = Field(parse_type(source, line.number, type_name), default, line.number, source)

    initial_current = None
    if "initial_current" in object_sections:
        initial_current = {}
        for row in object_sections["initial_current"]:
            add_field(initial_current, row)
        for name, field in initial_current.items():
            if field.default is None:
                raise ValueError(f"{source}:{field.number}: missing initial value for current.{name}")

    type_lines = iter(object_sections.get("types", []))
    line = next(type_lines, None)
    while line is not None:
        enum = ENUM.fullmatch(line.text)
        alias = TYPE_ALIAS.fullmatch(line.text)
        struct = STRUCT.fullmatch(line.text)
        declaration = enum or alias or struct
        if line.indent != 4 or not declaration:
            raise ValueError(f"{source}:{line.number}: expected an indented enum, struct or type alias")
        name = declaration[1]
        if name in enums or name in aliases or name in structs:
            raise ValueError(f"{source}:{line.number}: duplicate type {name}")
        if enum:
            enums[name] = enum_members(source, line.number, name, enum[2])
        elif alias:
            aliases[name] = parse_type(source, line.number, alias[2])
        else:
            fields = structs[name] = {}
            line = next(type_lines, None)
            while line is not None and line.indent == 8:
                add_field(fields, line)
                line = next(type_lines, None)
            continue
        line = next(type_lines, None)

    fields = parent.fields.copy() if parent else {}
    if parent is None or (index < len(lines) and lines[index].text == "props:"):
        take(0, re.compile("props:"), "props:")
        while index < len(lines) and lines[index].indent == 4:
            add_field(fields, lines[index])
            index += 1
    operations = {}
    if instance == "dynamic" and (object_visibility is not None or "guards" in object_sections):
        raise ValueError(f"{source}: object visibility and guards require a singleton instance")
    while index < len(lines):
        header, number = take(
            0, OPERATION, "an operation signature (op(arg: Type) -> Type:)"
        )
        query, name, parameters, result = header.groups()
        if name in operations or (parent and name in parent.operations):
            raise ValueError(f"{source}:{number}: duplicate operation {name}")
        arguments = {}
        for parameter in parameters.split(",") if parameters.strip() else []:
            declaration = DECLARATION.fullmatch(parameter.strip())
            if not declaration:
                raise ValueError(
                    f"{source}:{number}: expected an argument declaration (name: Type)"
                )
            argument, type_name = declaration.groups()
            if argument in arguments or argument in RESERVED_BINDINGS:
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

        branches = [branch(query)]
        while index < len(lines) and lines[index].indent == 4:
            branches.append(branch(query))
        if instance == "dynamic" and query:
            raise ValueError(f"{source}:{number}: dynamic methods do not support query")
        if stored_in and any(arm.nexthop for arm in branches):
            raise ValueError(f"{source}:{number}: stored instance operations cannot declare a nexthop")
        operations[name] = Operation(
            source, name, query is not None, arguments, parse_type(source, number, result),
            visibility, guards, protected_by, branches,
        )
    if parent:
        operations.update(parent.operations)
    if not operations and instance == "singleton":
        raise ValueError(f"{source}: expected at least one operation")
    for operation in operations.values():
        for arm in operation.branches:
            hop = arm.nexthop
            if hop is None:
                continue
            target = operations.get(hop.method)
            if target is None or len(target.arguments) != len(hop.arguments):
                raise ValueError(
                    f"{operation.source}:{hop.number}: nexthop {hop.method} must match a method on the same object"
                )
    return ObjectSpec(
        source,
        imports,
        instance,
        initial_cv,
        initial_current,
        object_visibility,
        object_sections.get("guards", []),
        enums,
        aliases,
        structs,
        fields,
        operations,
        parent.source if parent else None,
        stored_in,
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
        if spec.stored_in:
            owner, field = spec.stored_in
            table = objects[owner]
            expected = SpecType("[]", SpecType("Maybe", SpecType(module_name(spec.source))))
            if table.instance != "singleton" or field not in table.fields or table.fields[field].kind != expected:
                raise ValueError(f"{spec.source}: stored_in needs a singleton {owner}.{field} of type {expected.render(str)}")
        for operation in spec.operations.values():
            for line in operation.protected_by:
                if line.text not in objects:
                    raise ValueError(
                        f"{operation.source}:{line.number}: unknown protected_by object {line.text}"
                    )
                if objects[line.text].instance != "singleton":
                    raise ValueError(f"{operation.source}:{line.number}: protected_by needs a singleton object")
    return dict(sorted(objects.items()))


def visible_specs(spec, objects):
    return [spec, *(objects[name] for name in spec.imports if name != spec.source.stem)]


def visible_enums(specs):
    return {name: variants for spec in specs for name, variants in spec.enums.items()}
