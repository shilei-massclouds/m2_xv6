"""Render Haskell expressions, objects, and global state using templates."""

import re
from functools import cache
from itertools import product
from os.path import relpath
from pathlib import Path
from string import Template
from textwrap import indent

from .spec import (
    IDENTIFIER,
    LIST_FUNCTIONS,
    OBJECT_CALL,
    RESERVED_BINDINGS,
    TOKEN_CONSTANTS,
    TOKEN_FUNCTIONS,
    TOKEN_OPERATORS,
    TOKEN_TYPES,
    TYPE_NAME,
    VALUE_NAMES,
    VISIBILITIES,
    Line,
    SpecType,
    call_arguments,
    expression_tokens,
    load_objects,
    module_name,
    visible_enums,
    visible_specs,
)

ASSIGNMENT = re.compile(rf"self\.({IDENTIFIER})(?:\[(.+)\])?\s*=(?!=)\s*(.+)")
CURRENT_ASSIGNMENT = re.compile(rf"current\.({IDENTIFIER})\s*=(?!=)\s*(.+)")
BINDING = rf"({IDENTIFIER})\s*=(?!=)\s*(.+)"
NAMED_ARGUMENT = re.compile(BINDING)
RECORD_CONSTRUCTOR = re.compile(rf"({TYPE_NAME})\s*\(.*\)")
TOKEN_CONSTRUCTOR = re.compile(r"StringToken\s*\(\s*\)")
TOKEN_READ = re.compile(rf"({IDENTIFIER}(?:\.{IDENTIFIER})*)\.read\((.*)\)")
TOKEN_WRITE = re.compile(rf"self\.({IDENTIFIER})\.write\((.*)\)")
FIELD_ACCESS = re.compile(rf"({IDENTIFIER})\.({IDENTIFIER})")
CURRENT_ACCESS = re.compile(rf"current\.{IDENTIFIER}(?:\.{IDENTIFIER})*")
STORED_CALL = re.compile(rf"({IDENTIFIER})\[(.+)\]\.({IDENTIFIER})\((.*)\)")
REFERENCE_CALL = re.compile(rf"((?:self\.)?{IDENTIFIER})\s*->\s*({IDENTIFIER})\((.*)\)")
LOCAL_BINDING = re.compile(rf"let\s+{BINDING}")
ACTION_BINDING = re.compile(rf"(?:let\s+)?{BINDING}")
MATCH_CONDITION = re.compile(r"match\s*\((.+),\s*(.+)\)")
CONS_PATTERN = re.compile(rf"\(\s*({IDENTIFIER})\s*:\s*({IDENTIFIER})\s*\)")
JUST_PATTERN = re.compile(rf"Just\s*\(\s*({IDENTIFIER})\s*\)")
SYNC_CALL = re.compile(rf"([A-Z][A-Za-z0-9_]*)\.({IDENTIFIER})\((.*)\)")
LOCK_QUERIES = {"lock_held": "spinLockHeld", "lock_owned": "spinLockOwned"}
LOCK_ACTIONS = {
    "claim": "spinLockClaim", "reject_acquire": "spinLockRejectAcquire",
    "drop": "spinLockDrop", "drop_implicit": "spinLockDropImplicit",
    "reject_release": "spinLockRejectRelease",
}
LOCK_CALL = re.compile(r"(SpinLock|SleepLock)\.(acquire|release)\((.*)\)")
GUARD_CALL = re.compile(r"([A-Z][A-Za-z0-9_]*)\(\s*self\s*\)")
CV_CONDITION = re.compile(r"CV\s*==\s*\(" + ",".join([r"\s*(-?[0-9]+)\s*"] * 4) + r"\)")
GUARDS = {
    "GuardSpinLock": "guardSpinLock",
    "GuardSmpAtomic": "guardSmpAtomic",
}
SYNC_PRIMITIVES = {
    "LocalIrq.enable": "localIrqEnable",
    "LocalIrq.disable": "localIrqDisable",
    "Preemption.enable": "preemptionEnable",
    "Preemption.disable": "preemptionDisable",
    "LocalMultiTasks.enable": "localMultiTasksEnable",
    "RemoteCpus.enable": "remoteCpusEnable",
}


def action_boundaries(actions):
    """Map each boundary's source line to the one-based action it precedes."""
    retained = []
    for line in actions:
        call = SYNC_CALL.fullmatch(line.text)
        if call and ".".join(call.groups()[:2]) in SYNC_PRIMITIVES:
            continue
        retained.append(line.number)
    return {line: index for index, line in enumerate(retained[1:], 2)}


def has_action_boundaries(operation):
    return not operation.query and any(action_boundaries(branch.actions) for branch in operation.branches)


def action_call(text, bindings):
    stored = STORED_CALL.fullmatch(text)
    if stored:
        return stored.groups()
    call = OBJECT_CALL.fullmatch(text)
    if call and (call[1] not in bindings or call[2] not in {"update", "read"}):
        return call[1], None, call[2], call[3]
    return None


def stored_receivers(table, objects):
    return [
        item for item in objects.values()
        if item.stored_in and item.stored_in[0] == table.source.stem
    ]


def int_reference_alias(kind, aliases):
    """Return the last named alias before Int, retaining the resource type."""
    seen = set()
    while kind and kind.name in aliases and kind.name not in seen:
        underlying = aliases[kind.name]
        if underlying == SpecType("Int"):
            return kind.name
        seen.add(kind.name)
        kind = underlying
    return None


def referenced_instance(alias, objects):
    """Find a stored object whose table declares its conventional reference."""
    for item in objects.values():
        if item.stored_in and alias == module_name(item.source) + "Ref":
            table = objects[item.stored_in[0]]
            if table.aliases.get(alias) == SpecType("Int"):
                return item
    return None


def expand_reference_call(line, spec, operation, aliases, objects):
    local = ACTION_BINDING.fullmatch(line.text)
    call = REFERENCE_CALL.fullmatch(local[2] if local else line.text)
    if not call:
        return line
    ref, method, parameters = call.groups()
    if ref.startswith("self."):
        field = spec.fields.get(ref.removeprefix("self."))
        kind = field.kind if field else None
    else:
        kind = operation.arguments.get(ref)
    receiver = referenced_instance(int_reference_alias(kind, aliases), objects)
    if receiver is None:
        raise ValueError(
            f"{operation.source}:{line.number}: {ref}-> requires a self field or parameter with a stored reference type"
        )
    table, _ = receiver.stored_in
    prefix = line.text[:local.start(2)] if local else ""
    return Line(line.number, line.indent, f"{prefix}{table}[{ref}].{method}({parameters})")


def nested_action_paths(owner, method, objects, path=(), ancestors=frozenset()):
    """Yield the action boundaries in execution order for each combination of branches."""
    operation_key = (owner, method)
    spec = objects[owner]
    operation = spec.operations[method]
    if operation.query or operation_key in ancestors:
        yield ()
        return
    aliases = {alias: kind for item in visible_specs(spec, objects) for alias, kind in item.aliases.items()}
    for branch_index, branch in enumerate(operation.branches):
        boundaries = action_boundaries(branch.actions)
        parts = []
        bindings = set(operation.arguments)
        for line in branch.requires:
            local = LOCAL_BINDING.fullmatch(line.text)
            match = MATCH_CONDITION.fullmatch(line.text)
            if local:
                bindings.add(local[1])
            elif match:
                pattern = match[2].strip()
                captured = CONS_PATTERN.fullmatch(pattern) or JUST_PATTERN.fullmatch(pattern)
                if captured:
                    bindings.update(captured.groups())
        for line in branch.actions:
            if line.number in boundaries:
                point = (f"{owner}.{method}", path, (branch_index, boundaries[line.number]))
                parts.append(((point,),))
            line = expand_reference_call(line, spec, operation, aliases, objects)
            local = ACTION_BINDING.fullmatch(line.text)
            call = action_call(local[2] if local else line.text, bindings)
            if local:
                bindings.add(local[1])
            if not call:
                continue
            target, receiver, name, _ = call
            if target in {"self", owner}:
                called_spec = spec
            elif target in spec.imports:
                called_spec = objects[target]
            else:
                continue
            if receiver is not None:
                receivers = stored_receivers(called_spec, objects)
                if len(receivers) != 1:
                    continue
                called_spec = receivers[0]
            if name in called_spec.operations:
                site = (operation_key, (branch_index, line.number))
                parts.append(nested_action_paths(
                    called_spec.source.stem, name, objects, (*path, site), ancestors | {operation_key}
                ))
        for blocks in product(*parts):
            yield tuple(point for block in blocks for point in block)


TEMPLATE_DIR = Path(__file__).resolve().with_name("templates")


@cache
def load_template(name, *, fragment=False):
    source = (TEMPLATE_DIR / f"{name}.hs.tmpl").read_text(encoding="utf-8")
    return Template(source.removesuffix("\n") if fragment else source)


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


def instance_target_expression(object_name, index):
    return f"(Gv.flowTarget (Gv.InstanceFlow {haskell_string(object_name)} {index}))"


def enum_value(source, number, token, enums, qualifier):
    name, variant = token["enum"], token["variant"]
    if name == "IntToken" and variant == "Zero" and not token["enum_code"]:
        return qualifier + "zeroIntToken"
    members = enums.get(name, {})
    if variant not in members:
        raise ValueError(f"{source}:{number}: unknown enum value {token[0]}")
    if token["enum_code"]:
        return f"({members[variant]} :: Int)"
    return qualifier + name + variant


def constant_expression(source, number, value, enums, qualifier="", *, operator_imports=None):
    pieces = []
    for token in expression_tokens(source, number, value):
        if token["name"] in TOKEN_CONSTANTS:
            pieces.append(qualifier + token[0])
            continue
        if token[0] == "&" or token["member"] or token["field"] or (token["name"] and token["name"] not in VALUE_NAMES):
            raise ValueError(
                f"{source}:{number}: expected a constant expression, got {token[0]}"
            )
        if token["enum"]:
            pieces.append(enum_value(source, number, token, enums, qualifier))
        elif token[0] in TOKEN_OPERATORS:
            module = TOKEN_OPERATORS[token[0]]
            if operator_imports is not None:
                operator_imports.add(module)
            pieces.append(f" {module}.{token[0]} ")
        else:
            pieces.append(token[0])
    return "".join(pieces)


def struct_prefix(name):
    return name[0].lower() + name[1:]


def current_schema(objects):
    fields = {}
    for spec in objects.values():
        for name, field in (spec.initial_current or {}).items():
            other = fields.setdefault(name, field)
            if other.kind != field.kind:
                raise ValueError(f"{field.source}:{field.number}: conflicting type for current.{name}")
    return fields


def current_initializer(field, scope, enums):
    records = {
        name: members for item in scope for name, members in item.structs.items()
    }
    records.update({
        module_name(item.source): item.fields for item in scope if item.instance == "dynamic"
    })

    def render(value):
        constructor = RECORD_CONSTRUCTOR.fullmatch(value)
        if constructor and constructor[1] in records:
            name = constructor[1]
            args = call_arguments(field.source, field.number, value[value.index("(") + 1:-1])
            members = records[name]
            if not args and members and all(member.default is not None for member in members.values()):
                return "default" + name
            if len(args) != len(members):
                raise ValueError(f"{field.source}:{field.number}: {name} expects {len(members)} fields")
            return " ".join([name, *(f"({render(arg)})" for arg in args)])
        return constant_expression(field.source, field.number, value, enums)

    return render(field.default)


def render_operation(spec, operation, state_imports, qualified_imports, objects, current_fields, hooked_calls):
    source = operation.source
    fields = spec.fields
    object_name = spec.source.stem
    label = f"{object_name}.{operation.name}"
    name = f"{object_name}_{operation.name}"
    dynamic = spec.instance == "dynamic"
    stored = spec.stored_in
    active_proc = dynamic and object_name == "proc" and not stored
    instance_target = instance_target_expression(object_name, "receiverIndex")
    visibility = operation.visibility or spec.visibility or "FULLSCOPE_CV"
    qualified_imports.add("Runtime.Contention")
    guards = []
    guard_target = instance_target if stored else "target" if dynamic else haskell_string(object_name)
    for line in [*spec.guards, *operation.guards]:
        call = GUARD_CALL.fullmatch(line.text)
        if not call or call[1] not in GUARDS:
            expected = " or ".join(f"{guard}(self)" for guard in GUARDS)
            raise ValueError(f"{source}:{line.number}: expected {expected}")
        qualified_imports.add("Runtime.SyncPrimitives")
        guards.append(f"Runtime.SyncPrimitives.{GUARDS[call[1]]} {guard_target}")

    scope = visible_specs(spec, objects)
    enums = visible_enums(scope)
    aliases = {alias: kind for item in scope for alias, kind in item.aliases.items()}
    own_module = module_name(spec.source)
    imported_types = {module_name(item.source) for item in scope} | enums.keys() | aliases.keys()
    struct_records = {
        name: (struct_prefix(name), members)
        for item in scope for name, members in item.structs.items()
    }
    value_records = {
        module_name(item.source): (item.source.stem, item.fields)
        for item in scope if item.instance == "dynamic"
    }
    value_records.update(struct_records)
    imported_types.update(value_records)
    imported_types.update(TOKEN_TYPES)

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
        "hops",
    }
    if dynamic:
        local_names.add("receiver")
    if stored:
        local_names.add("receiverIndex")
    local_names.update(
        f"{prefix}{index}"
        for index in range(len(operation.branches))
        for prefix in ("requires", "action", "ensures")
    )
    arguments = {
        arg: f"{arg}'" if arg in local_names else arg for arg in operation.arguments
    }
    bindings = arguments.copy()
    binding_types = operation.arguments.copy()
    object_field = f"Gv.{object_name}"

    def self_at(gv):
        if stored:
            return f"(receiverAt receiverIndex {gv})"
        if active_proc:
            return f"(Gv.currentProc {gv})"
        return "receiver" if dynamic else f"({object_field} (Gv.globals {gv}))"

    def type_reference(type_name):
        if type_name != own_module and type_name in imported_types:
            qualified_imports.add("Gv")
            return f"Gv.{type_name}"
        return type_name

    def bind(line, name, kind=None):
        if name in bindings or name in RESERVED_BINDINGS:
            raise ValueError(f"{source}:{line.number}: invalid or duplicate binding {name}")
        bindings[name] = f"{name}'" if name in local_names else name
        if kind is not None:
            binding_types[name] = kind
        return bindings[name]

    def resolve_alias(kind):
        seen = set()
        while kind and kind.element is None and kind.name in aliases and kind.name not in seen:
            seen.add(kind.name)
            kind = aliases[kind.name]
        return kind

    def object_spec(target):
        if target in {"self", object_name}:
            return spec
        if target in spec.imports:
            return objects[target]
        return None

    def binding_type(value):
        if value in bindings:
            return binding_types.get(value)
        if TOKEN_CONSTRUCTOR.fullmatch(value) or value == "emptyToken":
            return SpecType("StringToken")
        if value == "IntToken.Zero":
            return SpecType("IntToken")
        if value.endswith(".len") and resolve_alias(binding_type(value[:-4])) == SpecType("StringToken"):
            return SpecType("IntToken")
        token_read = TOKEN_READ.fullmatch(value)
        if token_read and resolve_alias(binding_type(token_read[1])) == SpecType("StringToken"):
            return SpecType("StringToken")
        function = value.partition("(")[0].strip()
        if value.endswith(")") and function in TOKEN_FUNCTIONS:
            return SpecType(TOKEN_FUNCTIONS[function][1])
        if CURRENT_ACCESS.fullmatch(value):
            _, field, *members = value.split(".")
            declaration = current_fields.get(field)
            for member in members:
                kind = resolve_alias(declaration.kind) if declaration else None
                _, fields = value_records.get(kind.name if kind else None, (None, {}))
                declaration = fields.get(member)
            return declaration.kind if declaration else None
        constructor = RECORD_CONSTRUCTOR.fullmatch(value)
        if constructor and constructor[1] in value_records:
            return SpecType(constructor[1])
        stored_call = STORED_CALL.fullmatch(value)
        call = OBJECT_CALL.fullmatch(value)
        if stored_call:
            target, _, method, _ = stored_call.groups()
            table = object_spec(target)
            receivers = stored_receivers(table, objects) if table else []
            if len(receivers) == 1 and method in receivers[0].operations:
                return receivers[0].operations[method].result
        elif call:
            target, method, _ = call.groups()
            if target in bindings and method == "update":
                return binding_types.get(target)
            owner = object_spec(target)
            if owner and method in owner.operations:
                return owner.operations[method].result
        access = FIELD_ACCESS.fullmatch(value)
        if access:
            target, field = access.groups()
            if target in bindings:
                kind = resolve_alias(binding_types.get(target))
                _, members = value_records.get(kind.name if kind else None, (None, {}))
            else:
                owner = object_spec(target)
                members = owner.fields if owner else {}
            if field in members:
                return members[field].kind
        return None

    def current_location(line, field):
        return f'{haskell_string(f"{source}:{line.number}")} {haskell_string(field)} Gv.current_{field}'

    def expression(line, value, self_state, *, snapshot=None):
        def fail(message):
            raise ValueError(f"{source}:{line.number}: {message}")

        tokens = list(expression_tokens(source, line.number, value, allow_assignment=True))
        pieces = []
        reads_state = False
        position = 0

        def has_postfix(opener):
            return position < len(tokens) and tokens[position][0] == opener

        def take_postfix(opener, closer):
            nonlocal position
            start = tokens[position].end()
            depth = 1
            position += 1
            while position < len(tokens):
                part = tokens[position]
                position += 1
                if part[0] == opener:
                    depth += 1
                elif part[0] == closer:
                    depth -= 1
                    if depth == 0:
                        return value[start:part.start()]
            fail(f"unclosed {opener} in expression")

        def argument_code():
            nonlocal reads_state
            parameters = take_postfix("(", ")")
            args = call_arguments(source, line.number, parameters)
            rendered = []
            for arg in args:
                code, reads = expression(line, arg, self_state, snapshot=snapshot)
                reads_state |= reads
                rendered.append(f"({code})")
            return rendered

        def token_member(code, member):
            qualified_imports.add("Runtime.StringToken")
            if member == "len" and not has_postfix("("):
                return f"(Runtime.StringToken.tokenLength {code})"
            if member == "read" and has_postfix("("):
                args = argument_code()
                if len(args) != 2:
                    fail("StringToken.read expects an offset and a count")
                return f"(Runtime.StringToken.readToken {' '.join(args)} {code})"
            if member == "write":
                fail("StringToken.write must be an action on a self field")
            fail(f"unsupported StringToken member {member}")

        def token_postfix(code, kind):
            nonlocal position
            while kind == SpecType("StringToken") and position < len(tokens) and tokens[position]["member"]:
                member = tokens[position][0][1:]
                position += 1
                code = token_member(code, member)
                if member == "len":
                    kind = SpecType("IntToken")
            return code

        def record_update(target, kind, receiver):
            nonlocal reads_state
            if kind is None or kind.name not in struct_records:
                fail(f"{target}.update requires a struct value")
            prefix, members = struct_records[kind.name]
            parameters = take_postfix("(", ")")
            args = call_arguments(source, line.number, parameters)
            if not args:
                fail(f"{target}.update requires at least one field")
            updates = {}
            for arg in args:
                assignment = NAMED_ARGUMENT.fullmatch(arg)
                if not assignment:
                    fail(f"{target}.update expects field=value arguments")
                field, value = assignment.groups()
                if field not in members:
                    fail(f"{kind.name}.update has no field {field}")
                if field in updates:
                    fail(f"{kind.name}.update repeats field {field}")
                updates[field], reads = expression(line, value, self_state, snapshot=snapshot)
                reads_state |= reads
            qualified_imports.add("Gv")
            rendered = ", ".join(f"Gv.{prefix}_{field} = {code}" for field, code in updates.items())
            return f"({receiver} {{ {rendered} }})"

        def current_expression(field):
            nonlocal position, reads_state
            name = "current." + field
            if field not in current_fields:
                fail(f"unknown field {name}")
            qualified_imports.add("Gv")
            reads_state = True
            code = f"(Gv.readCurrent {current_location(line, field)} {snapshot or 'gv'})"
            kind = resolve_alias(current_fields[field].kind)
            while position < len(tokens) and tokens[position]["member"]:
                if kind == SpecType("StringToken"):
                    return token_postfix(code, kind)
                member = tokens[position][0][1:]
                position += 1
                if member == "update" and has_postfix("("):
                    return record_update(name, kind, code)
                prefix, fields = value_records.get(kind.name, (None, {}))
                if member not in fields:
                    fail(f"{name} has no visible field {member}")
                code = f"(Gv.{prefix}_{member} {code})"
                name += "." + member
                kind = resolve_alias(fields[member].kind)
            if has_postfix("("):
                fail(f"{name} is a value")
            return code

        while position < len(tokens):
            token = tokens[position]
            position += 1
            text = token[0]
            field = token["field"]
            identifier = token["name"]
            if token["assignment"] or token["member"]:
                fail(f"unsupported expression near {value[token.start():]!r}")
            if text == "&":
                qualified_imports.add("Data.Bits")
                pieces.append(" Data.Bits..&. ")
                continue
            if text in TOKEN_OPERATORS:
                module = TOKEN_OPERATORS[text]
                qualified_imports.add(module)
                pieces.append(f" {module}.{text} ")
                continue
            if field:
                target = token["object"]
                is_call = has_postfix("(")
                if target == "current":
                    text = current_expression(field)
                elif target in bindings and is_call and field == "update":
                    text = record_update(target, resolve_alias(binding_types.get(target)), bindings[target])
                elif target in bindings and resolve_alias(binding_types.get(target)) == SpecType("StringToken"):
                    text = token_member(bindings[target], field)
                    if field == "read":
                        text = token_postfix(text, SpecType("StringToken"))
                elif target in bindings and not is_call:
                    kind = resolve_alias(binding_types.get(target))
                    candidates = [value_records[kind.name]] if kind and kind.name in value_records else value_records.values()
                    owners = [(prefix, members[field]) for prefix, members in candidates if field in members]
                    if len(owners) != 1:
                        fail(f"{text} needs a field of an unambiguous imported dynamic type")
                    prefix, member = owners[0]
                    text = token_postfix(f"(Gv.{prefix}_{field} {bindings[target]})", resolve_alias(member.kind))
                else:
                    if target == "self":
                        target, target_spec = object_name, spec
                    else:
                        if target not in spec.imports:
                            fail(f"object {target} needs a direct import")
                        target_spec = objects[target]
                    if (
                        target_spec.instance != "singleton"
                        and (token["object"] != "self" or is_call)
                    ):
                        fail(f"{target} has no singleton instance")
                    if is_call:
                        query = target_spec.operations.get(field)
                        if snapshot is None or query is None or not query.query:
                            fail(f"{text} is not a snapshot query in this expression")
                        args = argument_code()
                        if len(args) != len(query.arguments):
                            fail(f"{text} expects {len(query.arguments)} arguments")
                        target_module = module_name(target_spec.source)
                        qualified_imports.add(target_module)
                        call = f"{target_module}.{target}_{field}'snapshot"
                        text = "(" + " ".join([call, *args, snapshot]) + ")"
                        text = token_postfix(text, resolve_alias(query.result))
                    else:
                        if field not in target_spec.fields:
                            fail(f"unknown field {text}")
                        if token["object"] == "self":
                            owner = self_state
                        elif snapshot is not None:
                            owner = f"(Gv.{target} (Gv.globals {snapshot}))"
                        else:
                            fail(f"{text} is only allowed in a snapshot expression")
                        text = f"(Gv.{target}_{field} {owner})"
                        text = token_postfix(text, resolve_alias(target_spec.fields[field].kind))
                    reads_state |= target_spec.instance == "singleton" or active_proc or bool(stored)
                qualified_imports.add("Gv")
                if has_postfix("["):
                    index = take_postfix("[", "]").strip()
                    if not index:
                        fail("expected a slot index")
                    code, reads = expression(line, index, self_state, snapshot=snapshot)
                    text = f"({text} !! ({code}))"
                    reads_state |= reads
            elif token["enum"]:
                enum = token["enum"]
                if token["decode"]:
                    qualified_imports.add("Gv")
                    if enum not in enums:
                        fail(f"unknown enum {enum}; its definition needs a direct import")
                    if not has_postfix("("):
                        fail(f"expected {enum}.decode(value)")
                    args = argument_code()
                    if len(args) != 1:
                        fail(f"{enum}.decode expects one argument")
                    text = f"(Gv.decode{enum} {args[0]})"
                else:
                    if not token["enum_code"]:
                        qualified_imports.add("Gv")
                    text = enum_value(source, line.number, token, enums, "Gv.")
            elif identifier in value_records:
                qualified_imports.add("Gv")
                text = f"Gv.{identifier}"
                if has_postfix("("):
                    args = argument_code()
                    _, members = value_records[identifier]
                    trailing = list(members.values())[len(args):]
                    if len(args) > len(members) or any(field.default is None for field in trailing):
                        fail(f"{identifier} expects {len(members)} fields (trailing defaults may be omitted)")
                    if not args and members:
                        text = f"Gv.default{identifier}"
                    elif args:
                        if trailing:
                            owner = next(
                                item for item in scope if identifier in item.structs
                                or (item.instance == "dynamic" and module_name(item.source) == identifier)
                            )
                            default_enums = visible_enums(visible_specs(owner, objects))
                            for field in trailing:
                                default = constant_expression(
                                    field.source, field.number, field.default, default_enums, "Gv.",
                                    operator_imports=qualified_imports,
                                )
                                args.append(f"({default})")
                        text = "(" + " ".join([text, *args]) + ")"
            elif identifier in TOKEN_CONSTANTS:
                qualified_imports.add("Gv")
                text = f"Gv.{identifier}"
            elif identifier in LOCK_QUERIES and object_name == "spinlock":
                if not has_postfix("("):
                    fail(f"expected {identifier}(ref)")
                args = argument_code()
                if len(args) != 1:
                    fail(f"{identifier} expects one lock target")
                reads_state = True
                qualified_imports.add("Runtime.SyncPrimitives")
                text = f"(Runtime.SyncPrimitives.{LOCK_QUERIES[identifier]} {args[0]} {snapshot or 'gv'})"
            elif identifier in TOKEN_FUNCTIONS:
                if not has_postfix("("):
                    fail(f"expected {identifier}(...)")
                args = argument_code()
                arity, _ = TOKEN_FUNCTIONS[identifier]
                if len(args) != arity:
                    fail(f"{identifier} expects {arity} arguments")
                qualified_imports.add("Runtime.StringToken")
                text = "(" + " ".join([f"Runtime.StringToken.{identifier}", *args]) + ")"
            elif identifier == "StringToken":
                fail("StringToken() must be a standalone action or the value of an action binding")
            elif identifier in LIST_FUNCTIONS:
                text = LIST_FUNCTIONS[identifier]
                if "." in text:
                    qualified_imports.add(text.rsplit(".", 1)[0])
                if identifier == "elemIndex" or (identifier == "replace_at" and has_postfix("(")):
                    if not has_postfix("("):
                        fail("expected elemIndex(value, list)")
                    args = argument_code()
                    arity = 2 if identifier == "elemIndex" else 3
                    if len(args) != arity:
                        fail(f"{identifier} expects {arity} arguments")
                    text = "(" + " ".join([text, *args]) + ")"
            elif identifier in bindings:
                text = bindings[identifier]
            elif identifier and identifier not in VALUE_NAMES:
                raise ValueError(f"{source}:{line.number}: unknown name {identifier}")
            pieces.append(text)
        return "".join(pieces), reads_state

    def contract_expression(line, value, snapshot):
        return expression(line, value, self_at(snapshot), snapshot=snapshot)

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
        return f"let {bind(line, name, binding_type(value))} = {rendered}", reads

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
                expressions.append((line, value))
            reads_state |= reads
        if reads_state:
            state_imports.add("get")
        return expressions, declarations, reads_state

    def conjunction(expressions):
        if len(expressions) == 1:
            return expressions[0][1]
        return " && ".join(f"({value})" for _, value in expressions) or "True"

    def with_ensures(expressions, index, result):
        for line, condition in reversed(expressions):
            report = haskell_string(
                f"{label}: branch {index} ensures failed\n"
                f"    source:    {relpath(source)}:{line.number}\n"
                f"    condition: {line.text}"
            )
            result = f"(if {condition} then {result} else error {report})"
        return result

    def branch_guards(lines):
        guards = []
        reads_state = False
        for line in lines:
            local = LOCAL_BINDING.fullmatch(line.text)
            match = MATCH_CONDITION.fullmatch(line.text)
            if local:
                guard, reads = contract_binding(line, local, "before")
            elif match:
                value_text, pattern = (part.strip() for part in match.groups())
                value, reads = contract_expression(line, value_text, "before")
                cons = CONS_PATTERN.fullmatch(pattern)
                just = JUST_PATTERN.fullmatch(pattern)
                if cons:
                    kind = resolve_alias(binding_type(value_text))
                    head = bind(line, cons[1], kind.element if kind and kind.name == "[]" else None)
                    tail = bind(line, cons[2], kind)
                    pattern = f"({head} : {tail})"
                elif just:
                    kind = resolve_alias(binding_type(value_text))
                    element = kind.element if kind and kind.name == "Maybe" else None
                    pattern = f"Just {bind(line, just[1], element)}"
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

    def render_action(line, branch_index):
        if TOKEN_CONSTRUCTOR.fullmatch(line.text):
            state_imports.add("state")
            qualified_imports.add("Gv")
            return "state Gv.freshStringToken"

        current_assignment = CURRENT_ASSIGNMENT.fullmatch(line.text)
        if current_assignment:
            field, value = current_assignment.groups()
            if field not in current_fields:
                raise ValueError(f"{source}:{line.number}: unknown field current.{field}")
            rendered, _ = expression(line, value, self_at("gv"))
            state_imports.add("state")
            qualified_imports.add("Gv")
            return load_template("current-assignment", fragment=True).substitute(
                expression=rendered, location=current_location(line, field), selector=f"current_{field}",
            )

        assignment = ASSIGNMENT.fullmatch(line.text)
        token_write = TOKEN_WRITE.fullmatch(line.text)
        if assignment or token_write:
            if dynamic and not (active_proc or stored):
                raise ValueError(f"{source}:{line.number}: dynamic methods can only read self")
            field, index, value = assignment.groups() if assignment else (token_write[1], None, token_write[2])
            if field not in fields:
                raise ValueError(f"{source}:{line.number}: unknown field {field}")
            selector = f"Gv.{object_name}_{field}"
            if token_write:
                if resolve_alias(fields[field].kind) != SpecType("StringToken"):
                    raise ValueError(f"{source}:{line.number}: self.{field}.write needs a StringToken field")
                args = call_arguments(source, line.number, value)
                if len(args) != 2:
                    raise ValueError(f"{source}:{line.number}: StringToken.write expects an offset and input")
                offset, text = (expression(line, arg, "self")[0] for arg in args)
                qualified_imports.add("Runtime.StringToken")
                rendered = f"Runtime.StringToken.writeToken ({offset}) ({text}) ({selector} self)"
            else:
                rendered, _ = expression(line, value, "self")
            state_imports.add("state")
            qualified_imports.add("Gv")
            field_value = "updated"
            if index is not None:
                position, _ = expression(line, index.strip(), "self")
                qualified_imports.add("Runtime.List")
                if (
                    object_name == "proc_allocator" and field == "table"
                    and fields[field].kind == SpecType("[]", SpecType("Maybe", SpecType("Proc")))
                ):
                    return load_template("proc-slot-assignment", fragment=True).substitute(
                        index=position, expression=rendered,
                    )
                field_value = f"Runtime.List.replaceAt ({position}) updated ({selector} self)"
            if stored:
                qualified_imports.add("Runtime.List")
                owner, table = stored
                return load_template("stored-assignment", fragment=True).substitute(
                    owner=f"Gv.{owner}", table=f"Gv.{owner}_{table}",
                    field=selector, field_value=field_value, expression=rendered,
                )
            return load_template("proc-assignment" if active_proc else "assignment", fragment=True).substitute(
                object_field=object_field,
                field=selector,
                field_value=field_value,
                expression=rendered,
            )

        lock_action = SYNC_CALL.fullmatch(line.text)
        if lock_action and lock_action[1] == "LockState" and object_name == "spinlock":
            method, parameters = lock_action.groups()[1:]
            args = call_arguments(source, line.number, parameters)
            if method not in LOCK_ACTIONS or len(args) != 1:
                raise ValueError(f"{source}:{line.number}: invalid LockState operation")
            ref, _ = expression(line, args[0], self_at("gv"))
            qualified_imports.add("Runtime.SyncPrimitives")
            return f"Runtime.SyncPrimitives.{LOCK_ACTIONS[method]} ({ref})"

        lock_call = LOCK_CALL.fullmatch(line.text)
        if lock_call:
            lock, method, parameters = lock_call.groups()
            args = call_arguments(source, line.number, parameters)
            if len(args) != 1:
                raise ValueError(f"{source}:{line.number}: {lock}.{method} expects one lock target")
            ref = args[0]
            if lock == "SpinLock":
                model = object_spec("spinlock")
                if model is None:
                    raise ValueError(f"{source}:{line.number}: SpinLock needs a direct import of spinlock.spec")
                module = module_name(model.source)
                qualified_imports.add(module)
                operation_name = "release_self" if ref == "self" and not stored and method == "release" else method
                invocation = f"{module}.spinlock_{operation_name}"
            else:
                qualified_imports.add("Runtime.SyncPrimitives")
                invocation = f"Runtime.SyncPrimitives.sleepLock{method.capitalize()}"
            if ref == "self":
                if stored:
                    return f"{invocation} {instance_target}"
                if dynamic:
                    state_imports.add("gets")
                    qualified_imports.add("Gv")
                    return f"gets (Gv.flowTarget . Gv.activeFlow) >>= {invocation}"
                return f"{invocation} {haskell_string(object_name)}"

            alias = int_reference_alias(binding_type(ref), aliases)
            if alias is None:
                raise ValueError(f"{source}:{line.number}: {lock}.{method} needs a reference with a named Int type")
            receiver = referenced_instance(alias, objects)
            namespace = receiver.source.stem if receiver else "proc" if alias == "ProcRef" else alias
            rendered, reads_state = expression(line, ref, self_at("gv"))
            qualified_imports.add("Gv")
            invocation += " " + instance_target_expression(namespace, f"({rendered})")
            if reads_state:
                state_imports.add("get")
                return rf"get >>= \gv -> {invocation}"
            return invocation

        sync_call = SYNC_CALL.fullmatch(line.text)
        decode_action = sync_call is not None and sync_call[2] == "decode"
        if sync_call and not decode_action:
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

        call = action_call(line.text, bindings)
        if call:
            target, receiver, method, parameters = call
            target_spec = object_spec(target)
            if target_spec is None:
                raise ValueError(
                    f"{source}:{line.number}: object {target} needs a direct import"
                )
            if receiver is not None:
                receivers = stored_receivers(target_spec, objects)
                if not receivers:
                    raise ValueError(f"{source}:{line.number}: {target} has no stored instance type")
                if len(receivers) > 1:
                    raise ValueError(f"{source}:{line.number}: {target}[...] has multiple stored instance types")
                target_spec = receivers[0]
            target = target_spec.source.stem
            if target_spec.stored_in:
                if receiver is None and target != object_name:
                    owner, _ = target_spec.stored_in
                    raise ValueError(f"{source}:{line.number}: use {owner}[index].{method}(...) to call {target}")
            elif target_spec.instance != "singleton" and not (target == object_name and active_proc):
                raise ValueError(f"{source}:{line.number}: {target} has no singleton instance")
            target_module = module_name(target_spec.source)
            qualified_imports.add(target_module)
            args = call_arguments(source, line.number, parameters)
            method_signature = target_spec.operations.get(method)
            if method_signature is None or len(args) != len(method_signature.arguments):
                raise ValueError(f"{source}:{line.number}: {target}.{method} does not match the call")
            rendered_args = [expression(line, arg, self_at("gv")) for arg in args]
            if target_spec.stored_in:
                index = ("receiverIndex", False) if receiver is None else expression(line, receiver, self_at("gv"))
                rendered_args.insert(0, index)
            module_prefix = "" if target == object_name else f"{target_module}."
            function = f"{module_prefix}{target}_{method}"
            parameters = [f"({arg})" for arg, _ in rendered_args]
            hooked = (branch_index, line.number) in hooked_calls
            if hooked:
                parameters.insert(0, f"(OperationHooks.scopeActionHook actionHook ({branch_index}, {line.number}))")
                if method_signature.has_nexthop:
                    function += "'step"
                    index = f" {parameters[1]}" if target_spec.stored_in else ""
                    parameters.insert(1, f"({module_prefix}followHops{index} id)")
                else:
                    function += "'actions"
            invocation = " ".join([function, *parameters])
            if hooked and method_signature.has_nexthop:
                invocation = f"OperationHooks.finishCall =<< {invocation}"
            if any(reads_state for _, reads_state in rendered_args):
                state_imports.add("get")
                return rf"get >>= \gv -> {invocation}"
            return invocation

        value, reads_state = expression(line, line.text, self_at("gv"))
        if reads_state:
            state_imports.add("gets")
            if decode_action or CURRENT_ACCESS.fullmatch(line.text):
                return rf"gets (\gv -> {value}) >>= (pure $!)"
            return rf"gets $ \gv -> {value}"
        if decode_action:
            return f"pure $! {value}"
        return "pure ()" if value == "()" else f"pure ({value})"

    branches = []
    dispatch = []
    first = operation.branches[0]
    direct = (
        len(operation.branches) == 1
        and not first.requires
        and (operation.query or not first.ensures)
    )
    has_nexthop = operation.has_nexthop
    step_name = f"{name}'step"
    has_boundaries = has_action_boundaries(operation) or bool(hooked_calls)
    action_hook = "actionHook" if has_boundaries else "_actionHook"
    reads_before = False
    fallback_guard = "otherwise"
    query_name = f"{name}'snapshot"
    query_code = ""
    query_body = ""
    for index, branch in enumerate(operation.branches):
        bindings = arguments.copy()
        binding_types = operation.arguments.copy()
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
            requirements, _, reads = conditions(branch.requires, "before")
            requires = conjunction(requirements)
            if operation.query:
                guard = f"({requires})"
            else:
                guard = f"requires{index}"
                requires_definition = f"requires{index} = {requires}\n        "
        reads_before |= reads
        action = f"action{index}" + "".join(
            f" {bindings[name]}" for name in bindings if name not in arguments
        )

        if not branch.actions and (operation.query or operation.result.name != "()"):
            raise ValueError(f"{source}: {label} branch {index} needs an action")
        if operation.query:
            line = branch.actions[0]
            if len(branch.actions) != 1 or ACTION_BINDING.fullmatch(line.text):
                raise ValueError(f"{source}:{line.number}: a query branch needs one value expression")
            value, _ = contract_expression(line, line.text, "before")
            if branch.ensures:
                checks, declarations, _ = conditions(branch.ensures, "before")
                value = with_ensures(checks, index, value)
                for declaration in reversed(declarations):
                    value = f"({declaration} in {value})"
            if direct:
                query_body = indent(value, "    ")
            else:
                dispatch.append(load_template("dispatch", fragment=True).substitute(
                    guard=guard, action=value
                ))
            continue
        action_lines = [expand_reference_call(line, spec, operation, aliases, objects) for line in branch.actions]
        actions = []
        boundaries = action_boundaries(branch.actions)
        for line in action_lines[:-1]:
            if line.number in boundaries:
                actions.append(f"{action_hook} {haskell_string(label)} [] ({index}, {boundaries[line.number]})")
            local = ACTION_BINDING.fullmatch(line.text)
            if local:
                value = render_action(Line(line.number, line.indent, local[2]), index)
                actions.append(f"{bind(line, local[1], binding_type(local[2]))} <- {value}")
            else:
                actions.append(f"_ <- {render_action(line, index)}")
        last = action_lines[-1] if action_lines else Line(0, 8, "()")
        if ACTION_BINDING.fullmatch(last.text):
            raise ValueError(f"{source}:{last.number}: return a value after the local binding")
        if last.number in boundaries:
            actions.append(f"{action_hook} {haskell_string(label)} [] ({index}, {boundaries[last.number]})")
        last_action = render_action(last, index)
        branch_result = "result"
        hop_snapshot = False
        if has_nexthop:
            hop = call_resume = "Nothing"
            if branch.nexthop is not None:
                target = branch.nexthop
                args = []
                for arg in target.arguments:
                    code, reads = contract_expression(Line(target.number, 4, arg), arg, "after")
                    args.append(f"({code})")
                    hop_snapshot |= reads
                arguments_code = "".join(" " + arg for arg in args)
                step = f"hopTo_{target.method} hops{arguments_code}"
                if target.breaks:
                    step = f"OperationHooks.FlowBreak ({step})"
                    receiver = " receiverIndex" if stored else " receiver" if dynamic and not active_proc else ""
                    call = f"{object_name}_{target.method}{receiver}{arguments_code}"
                    target_result = spec.operations[target.method].result
                    if resolve_alias(target_result) != resolve_alias(operation.result):
                        call = f"result <$ {call}"
                    call_resume = f"Just ({call})"
                hop = f"Just ({step})"
            branch_result = f"(OperationHooks.OperationResult result ({hop}) ({call_resume}))"
        ensures_definition = ""
        if branch.ensures:
            checks, declarations, reads_after = conditions(branch.ensures, "after")
            actions.append(f"result <- {last_action}")
            check = f"ensures{index}" + "".join(
                f" {bindings[name]}" for name in bindings if name not in arguments
            )
            if reads_after or hop_snapshot:
                state_imports.add("get")
                actions.append("after <- get")
            if reads_after:
                check += " after"
            actions.extend(declarations)
            ensures_definition = f"{check} = {with_ensures(checks, index, '()')}\n        "
            actions.append(
                load_template("ensures", fragment=True).substitute(
                    check=check, result=branch_result
                )
            )
        elif has_nexthop:
            actions.append(f"result <- {last_action}")
            if hop_snapshot:
                state_imports.add("get")
                actions.append("after <- get")
            actions.append(f"pure {branch_result}")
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
    if operation.query:
        qualified_imports.add("Gv")
        state_imports.add("get")
        if not direct:
            query_body = load_template("query-dispatch", fragment=True).substitute(
                dispatch="\n".join(dispatch),
                fallback_guard=fallback_guard,
                label=label,
            )
        query_code = "\n\n" + load_template("query", fragment=True).substitute(
            name=query_name,
            signature=" -> ".join([
                *(kind.render(type_reference) for kind in operation.arguments.values()),
                "RuntimeState",
                operation.result.render(type_reference),
            ]),
            binding=" ".join([query_name, *arguments.values(), "before"]),
            body=query_body,
        )
        invocation = " ".join([query_name, *arguments.values(), "before"])
        body = f"    before <- get\n    pure $! {invocation}"
    elif not direct:
        body = load_template("branch-selection", fragment=True).substitute(
            initial_state="    before <- get\n" if reads_before else "",
            branches="\n\n        ".join(branches),
            dispatch="\n".join(dispatch),
            fallback_guard=fallback_guard,
            label=label,
        )

    argument_types = [kind.render(type_reference) for kind in operation.arguments.values()]
    binding_args = list(arguments.values())
    if stored:
        argument_types.insert(0, "Int")
        binding_args.insert(0, "receiverIndex")
        state_imports.add("gets")
        body = "    _ <- gets (receiverAt receiverIndex) >>= (pure $!)\n" + body
    elif dynamic and not active_proc:
        argument_types.insert(0, own_module)
        binding_args.insert(0, "receiver")
    result_type = operation.result.render(type_reference)
    public_signature = " -> ".join([*argument_types, f"Derivation {result_type}"])
    binding_args = "".join(f" {arg}" for arg in binding_args)
    exports = f"{name}, {query_name}" if operation.query else name
    wrapper = ""
    signature = public_signature
    implementation = name
    prefix = ""
    if has_nexthop:
        implementation = step_name
        prefix = f" {action_hook} hops"
        signature = " -> ".join([
            "OperationHooks.ActionHook", "HopHandlers", *argument_types,
            f"Derivation (OperationHooks.OperationResult {result_type})",
        ])
        receiver = " receiverIndex" if stored else " receiver" if dynamic and not active_proc else ""
        invocation = f"OperationHooks.finishCall =<< {implementation} OperationHooks.noActionHook (followHops{receiver} id){binding_args}"
    elif has_boundaries:
        implementation = f"{name}'actions"
        prefix = f" {action_hook}"
        signature = "OperationHooks.ActionHook -> " + public_signature
        invocation = f"{implementation} OperationHooks.noActionHook{binding_args}"
    if prefix:
        exports = f"{name}, {implementation}"
        qualified_imports.add("OperationHooks")
        wrapper = load_template("flow-operation", fragment=True).substitute(
            name=name, signature=public_signature, args=binding_args, invocation=invocation
        ) + "\n\n"
    guard_list = f"[{', '.join(guards)}]"
    if dynamic and not stored:
        parameter = "target" if guards else "_"
        guard_list = rf"(\{parameter} -> {guard_list})"
    return (
        exports,
        not direct,
        wrapper + load_template("operation", fragment=True).substitute(
            name=implementation,
            signature=signature,
            binding=implementation + prefix + binding_args,
            object_argument=instance_target if stored else haskell_string(object_name),
            operation_name=operation.name,
            hook="withFlowOperation" if dynamic and not stored else "withOperation",
            visibility=f"Runtime.Contention.{VISIBILITIES[visibility]}",
            guards=guard_list,
            protected_by=", ".join(
                haskell_string(line.text) for line in operation.protected_by
            ),
            body=body,
        ) + query_code,
    )


def render_hop_handlers(spec, qualified_imports, type_names):
    targets = dict.fromkeys(
        branch.nexthop.method
        for operation in spec.operations.values()
        for branch in operation.branches
        if branch.nexthop
    )
    if not targets:
        return ""
    qualified_imports.update(("Gv", "OperationHooks"))
    own_name = spec.source.stem
    fields = []
    defaults = []
    receiver = " receiverIndex" if spec.stored_in else " receiver" if spec.instance == "dynamic" and own_name != "proc" else ""
    receiver_type = "Int -> " if spec.stored_in else f"{module_name(spec.source)} -> " if receiver else ""
    for name in targets:
        operation = spec.operations[name]
        args = [f"arg{index}" for index in range(len(operation.arguments))]
        def resolve(type_name):
            return f"Gv.{type_name}" if type_name in type_names else type_name

        types = [kind.render(resolve) for kind in operation.arguments.values()]
        fields.append(f"hopTo_{name} :: " + " -> ".join([*types, "OperationHooks.FlowStep"]))
        binding = f"{own_name}_{name}"
        hook = "actionHook" if has_action_boundaries(operation) else "_actionHook"
        receiver_args = [receiver.strip()] if receiver else []
        if operation.has_nexthop:
            invocation = "snd . OperationHooks.flowResult <$> " + " ".join([binding + "'step", hook, "hops", *receiver_args, *args])
        elif has_action_boundaries(operation):
            invocation = "Nothing <$ " + " ".join([binding + "'actions", hook, *receiver_args, *args])
        else:
            invocation = "Nothing <$ " + " ".join([binding, *receiver_args, *args])
        callback = ("\\" + " ".join(args) + " -> ") if args else ""
        label = haskell_string(f"{own_name}.{name}")
        defaults.append(f"hopTo_{name} = {callback}OperationHooks.FlowStep {label} (\\{hook} -> {invocation})")
    return load_template("hop-handlers", fragment=True).substitute(
        fields="\n    , ".join(fields), defaults="\n        , ".join(defaults),
        receiver=receiver, receiver_type=receiver_type,
    )


def translate(spec, objects=None, hooked_calls=None):
    if objects is None:
        objects = {**load_objects(spec.imports), spec.source.stem: spec}
    module = module_name(spec.source)
    type_exports = ", ".join([f"{module}(..)", *spec.aliases])
    if spec.instance == "dynamic" and not spec.operations:
        return load_template("type-only").substitute(
            source=spec.source.name, module=module, type_exports=type_exports
        )
    state_imports = set()
    qualified_imports = set()
    current_fields = current_schema(objects)
    hooked_calls = hooked_calls or {}
    rendered = [
        render_operation(
            spec, operation, state_imports, qualified_imports, objects, current_fields,
            hooked_calls.get((spec.source.stem, operation.name), ()),
        )
        for operation in spec.operations.values()
    ]
    scope = visible_specs(spec, objects)
    type_names = TOKEN_TYPES | {
        name for item in scope
        for name in [module_name(item.source), *item.aliases, *item.enums, *item.structs]
    }
    hops = render_hop_handlers(spec, qualified_imports, type_names)
    exports = [name for name, _, _ in rendered]
    code = [snippet for _, _, snippet in rendered]
    if spec.stored_in:
        owner, field = spec.stored_in
        qualified_imports.add("Gv")
        code.insert(0, load_template("stored-instance", fragment=True).substitute(
            type=module, owner=f"Gv.{owner}", table=f"Gv.{owner}_{field}", name=haskell_string(spec.source.stem),
        ))
    if hops:
        exports.extend(("HopHandlers(..)", "followHops"))
        code.append(hops)
    pragmas = []
    if any(guarded for _, guarded, _ in rendered):
        pragmas.append("MultiWayIf")
    operator_import = "Runtime.IntToken" in qualified_imports
    if operator_import:
        pragmas.append("ExtendedDefaultRules")
    return load_template("object").substitute(
        pragma=f"{{-# LANGUAGE {', '.join(pragmas)} #-}}\n\n" if pragmas else "",
        defaults="default (Integer, Double)\n\n" if operator_import else "",
        source=spec.source.name,
        module=module,
        type_exports=type_exports,
        exports=", ".join(exports),
        operation_hook="withFlowOperation" if spec.instance == "dynamic" and not spec.stored_in else "withOperation",
        state_imports=f"import Control.Monad.State.Strict ({', '.join(sorted(state_imports))})\n" if state_imports else "",
        runtime_state="RuntimeState, " if any(operation.query for operation in spec.operations.values())
        or spec.stored_in else "",
        qualified_imports="".join(
            f"\nimport qualified {name}"
            for name in sorted(qualified_imports - {module})
        ),
        operations="\n\n".join(code),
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
    globals_fields = []
    initial_objects = []
    next_token_id = 1
    cv_initializers = []
    current_initializers = []
    current_fields = current_schema(specs)
    cv_imports = set()
    runtime_types = TOKEN_TYPES | {"Gv", "ContentionVector", "FlowId", "FlowLocal", "Current", "RuntimeState"}
    type_owners = dict.fromkeys(runtime_types, source)
    constructors = set(runtime_types) | {"EntryFlow", "ObjectFlow", "InstanceFlow"}
    for spec in specs.values():
        module = module_name(spec.source)
        for name in [module, *spec.enums, *spec.aliases, *spec.structs]:
            if name in type_owners:
                raise ValueError(f"{spec.source}: duplicate generated type {name} from {type_owners[name]}")
            type_owners[name] = spec.source
        constructors.update([module, *spec.structs])
    for spec in specs.values():
        for name, members in spec.enums.items():
            variants = [name + variant for variant in members]
            for variant in variants:
                if variant in constructors:
                    raise ValueError(f"{spec.source}: duplicate generated constructor {variant}")
                constructors.add(variant)
            objects.append(load_template("enum", fragment=True).substitute(
                name=name,
                variants=" | ".join(variants),
                decode_cases="\n".join(
                    f"    {code} -> {name}{variant}" for variant, code in members.items()
                ),
            ))
    for name, spec in specs.items():
        module = module_name(spec.source)
        flow_name = haskell_string(name)
        pattern = (f"InstanceFlow {flow_name} _" if spec.instance == "dynamic"
                   else f"ObjectFlow {flow_name}")
        if spec.initial_cv is not None:
            levels, protections = spec.initial_cv
            cv_imports.add("initialCV")
            if "Global" in protections or "self" in protections:
                cv_imports.add("Protection(..)")
            receiver = f"flow@({pattern})" if "self" in protections else f"({pattern})"
            stack_items = {"Global": "Just Global", "self": "Just (Target (flowTarget flow))", "Nothing": "Nothing"}
            counts = ", ".join(map(str, levels))
            stacks = ", ".join(stack_items[protection] for protection in protections)
            cv_initializers.append(f"initialFlowCV {receiver} = initialCV ({counts}) ({stacks})\n")
        scope = visible_specs(spec, specs)
        enums = visible_enums(scope)
        visible_sources = {item.source for item in scope}
        fields = []
        defaults = []

        def resolve(type_name):
            target = type_owners.get(type_name)
            if target is not None and target != source and target not in visible_sources:
                raise ValueError(
                    f"{spec.source}: type {type_name} needs a direct import"
                )
            return type_name

        if spec.initial_current:
            values = []
            for field_name, field in spec.initial_current.items():
                field.kind.render(resolve)
                value = current_initializer(field, scope, enums)
                values.append(f"current_{field_name} = Just ({value})")
            current_initializers.append(f"initialCurrent ({pattern}) = emptyCurrent {{{', '.join(values)}}}\n")

        for alias, kind in spec.aliases.items():
            objects.append(load_template("type-alias", fragment=True).substitute(
                name=alias, target=kind.render(resolve)
            ))
        for struct, members in spec.structs.items():
            prefix = struct_prefix(struct)
            objects.append(record(struct, [
                (f"{prefix}_{field}", member.kind.render(resolve))
                for field, member in members.items()
            ], "Eq, Show"))
            if members and all(member.default is not None for member in members.values()):
                struct_defaults = ", ".join(
                    f"{prefix}_{field} = " + constant_expression(
                        spec.source, member.number, member.default, enums
                    ) for field, member in members.items()
                )
                objects.append(load_template("default-record", fragment=True).substitute(
                    name=struct, initializer=f"{struct} {{{struct_defaults}}}"
                ))
        for field_name, field in spec.fields.items():
            selector = f"{name}_{field_name}"
            fields.append((selector, field.kind.render(resolve)))
            if field.default is None:
                if spec.instance == "dynamic":
                    continue
                raise ValueError(
                    f"{field.source}:{field.number}: missing default for {field_name}"
                )
            if TOKEN_CONSTRUCTOR.fullmatch(field.default):
                if spec.instance != "singleton" or field.kind != SpecType("StringToken"):
                    raise ValueError(f"{field.source}:{field.number}: StringToken() needs a singleton StringToken prop")
                value = f"Runtime.StringToken.inputToken {next_token_id}"
                next_token_id += 1
            else:
                value = constant_expression(field.source, field.number, field.default, enums)
            defaults.append(f"{selector} = {value}")
        objects.append(record(module, fields, "Eq, Show"))
        initializer = module + (" {" + ", ".join(defaults) + "}" if defaults else "")
        if spec.instance == "dynamic":
            if fields and len(defaults) == len(fields):
                objects.append(load_template("default-record", fragment=True).substitute(
                    name=module, initializer=initializer
                ))
            continue
        globals_fields.append((name, module))
        initial_objects.append((name, initializer))
    has_proc_state = {"proc", "proc_allocator"} <= specs.keys()

    def initialize(name, assignments):
        if not assignments:
            return name
        fields = "\n    , ".join(f"{key} = {value}" for key, value in assignments)
        return f"{name}\n    {{ {fields}\n    }}"

    return load_template("gv").substitute(
        sources=", ".join(
            relpath(spec.source, source.parent) for spec in specs.values()
        ),
        objects="\n\n".join(objects),
        cv_imports="".join(f", {item}" for item in sorted(cv_imports)),
        cv_initializers="".join(cv_initializers),
        current_initializers="".join(current_initializers),
        current_record=record("Current", [
            (f"current_{name}", f"Maybe ({field.kind.render(str)})") for name, field in current_fields.items()
        ], "Show"),
        empty_current=initialize("Current", [(f"current_{name}", "Nothing") for name in current_fields]),
        global_record=record("Gv", globals_fields, "Show"),
        initial_objects=initialize("Gv", initial_objects),
        next_token_id=next_token_id,
        proc_import="import Runtime.List (replaceAt)\n" if has_proc_state else "",
        proc_state="\n" + load_template("proc-state").template if has_proc_state else "",
    )
