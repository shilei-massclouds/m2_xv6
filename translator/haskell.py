"""Render Haskell expressions, objects, and global state using templates."""

import re
from functools import cache
from os.path import relpath
from pathlib import Path
from string import Template
from textwrap import indent

from .spec import (
    BINDING_KEYWORDS,
    IDENTIFIER,
    OBJECT_CALL,
    VALUE_NAMES,
    VISIBILITIES,
    Line,
    call_arguments,
    expression_tokens,
    load_objects,
    module_name,
    parse_spec,
    visible_enums,
    visible_specs,
)

ASSIGNMENT = re.compile(rf"self\.({IDENTIFIER})\s*=(?!=)\s*(.+)")
BINDING = rf"({IDENTIFIER})\s*=(?!=)\s*(.+)"
LOCAL_BINDING = re.compile(rf"let\s+{BINDING}")
ACTION_BINDING = re.compile(rf"(?:let\s+)?{BINDING}")
MATCH_CONDITION = re.compile(r"match\s*\((.+),\s*(.+)\)")
CONS_PATTERN = re.compile(rf"\(\s*({IDENTIFIER})\s*:\s*({IDENTIFIER})\s*\)")
JUST_PATTERN = re.compile(rf"Just\s*\(\s*({IDENTIFIER})\s*\)")
SYNC_CALL = re.compile(rf"([A-Z][A-Za-z0-9_]*)\.({IDENTIFIER})\((.*)\)")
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
