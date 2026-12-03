"""Find insertion points between operations of two first-order plans."""

from dataclasses import dataclass
from hashlib import sha256
from itertools import combinations_with_replacement, permutations

from .entry import EntryCall, EntryProgram
from .haskell import action_boundaries, nested_action_paths


@dataclass(frozen=True)
class Insertion:
    base: EntryProgram
    race: EntryProgram
    segment: int
    fork: EntryCall
    after: str
    visit: int
    alternate_fork: EntryCall | None = None
    before_action: tuple[int, int] | None = None


@dataclass(frozen=True)
class DelayedRace:
    insertion: Insertion
    prefix_length: int
    final_stage: str
    points: tuple[tuple[str, int] | None, ...]


ActionPoint = tuple[str, tuple[tuple[tuple[str, str], tuple[int, int]], ...], tuple[int, int]]


@dataclass(frozen=True)
class JoinedInsertion:
    base: EntryProgram
    segment: int
    start: ActionPoint
    delays: tuple[tuple[ActionPoint, ActionPoint | None], ...] = ()


def action_point_name(point):
    if point is None:
        return "at_end"
    operation, path, (branch, action) = point
    sites = "".join(f"__call_{b}_{line}" for _, (b, line) in path)
    return f"{operation.replace('.', '_')}{sites}__branch_{branch}__before_action_{action}"


def joined_schedules(base_paths, race_paths, max_delays):
    tails = {
        count: dict.fromkeys(path[-count:] for path in race_paths if len(path) >= count)
        for count in range(1, max_delays + 1)
    }
    for path in base_paths:
        for index, start in enumerate(path):
            yield start, ()
            for count, race_tails in tails.items():
                for tail in race_tails:
                    for points in combinations_with_replacement((*path[index + 1:], None), count):
                        yield start, tuple(zip(tail, points))


def joined_insertions(programs, used_names, objects):
    orders = {}
    hooked_calls = {}
    paths = {}

    def action_paths(label):
        if label not in paths:
            paths[label] = tuple(dict.fromkeys(nested_action_paths(*label.split("."), objects)))
        return paths[label]

    for name, program in programs.items():
        if program.derivation_order < 2:
            continue
        # Each permutation covers one direction of a splice between adjacent workers.
        for index in program.joined_workers[:-1]:
            base = program.segments[index].call.label
            race = program.segments[index + 1].call.label
            base_paths = action_paths(base)
            race_paths = action_paths(race) if program.derivation_order > 2 else ()
            max_delays = min(program.derivation_order - 2, max(map(len, race_paths), default=0))
            for start, delays in dict.fromkeys(joined_schedules(base_paths, race_paths, max_delays)):
                points = action_point_name(start)
                if delays:
                    cuts = "__".join(action_point_name(cut) for cut, _ in delays)
                    slots = "__".join(action_point_name(point) for _, point in delays)
                    points += f"__delay_{cuts}__to_{slots}"
                stem = f"{name}__race_{race.replace('.', '_')}__in_{points}"
                if len(stem) > 200:
                    stem = f"{stem[:180]}__{sha256(stem.encode()).hexdigest()[:16]}"
                candidate = stem
                number = 2
                while candidate in used_names:
                    candidate = f"{stem}_{number}"
                    number += 1
                used_names.add(candidate)
                orders.setdefault(len(delays) + 2, {})[candidate] = JoinedInsertion(program, index, start, delays)
                for point in (start, *(point for pair in delays for point in pair if point is not None)):
                    for caller, site in point[1]:
                        hooked_calls.setdefault(caller, set()).add(site)
    return orders, hooked_calls


def branches(label, objects):
    owner, method = label.rsplit(".", 1)
    spec = objects["proc" if owner.endswith(".curr_proc") else owner]
    return spec.operations[method].branches


def successors(label, objects):
    owner = label.rsplit(".", 1)[0]
    return tuple(dict.fromkeys(
        f"{owner}.{branch.nexthop.method}"
        for branch in branches(label, objects) if branch.nexthop
    ))


def reaches(start, end, objects, avoiding=None):
    pending = [start]
    seen = set()
    while pending:
        label = pending.pop()
        if label == avoiding:
            continue
        if label == end:
            return True
        if label not in seen:
            seen.add(label)
            pending.extend(successors(label, objects))
    return False


def operation_label(label):
    owner, method = label.rsplit(".", 1)
    return f"proc.{method}" if owner.endswith(".curr_proc") else label


def next_stages(program, index, label, objects):
    segment = program.segments[index]
    if segment.boundary and label == segment.boundary.label:
        child = program.segments[index + 1]
        return [(index + 1, child.call.label)], child.select_proc
    return (
        [(index, target) for target in successors(label, objects)],
        any(branch.nexthop is None for branch in branches(label, objects)),
    )


def walk_stages(program, starts, objects, visits=None, *, track_path=False):
    # Counts are relative to the fork and include distinct visits on bounded loops.
    # Follow explicit flow edges. Each visit represents one method invocation.
    pending = [(index, label, visits or {}, ()) for index, label in reversed(starts)]
    visited = set()
    while pending:
        index, label, visits, path = pending.pop()
        state = (index, label, frozenset(visits.items()), path)
        if state in visited:
            continue
        visited.add(state)
        after = operation_label(label)
        visit = visits.get(after, 0) + 1
        if visit > program.recursion_limit:
            continue
        following, can_finish = next_stages(program, index, label, objects)
        updated = {**visits, after: visit}
        yield label, updated, following, can_finish, path
        if track_path:
            path += ((label, visit),)
        pending.extend((i, name, updated, path) for i, name in reversed(following))


def insertion_points(program, segment_index, fork, objects):
    yielded = set()
    for label, visits, following, _, _ in walk_stages(program, [(segment_index, fork)], objects):
        visit = visits[operation_label(label)]
        boundaries = [None] if following else []
        if label != fork or visit != 1:
            boundaries.extend(
                (branch, action)
                for branch, definition in enumerate(branches(label, objects))
                for action in action_boundaries(definition.actions).values()
            )
        for boundary in boundaries:
            point = (label, visit, boundary)
            if point not in yielded:
                yielded.add(point)
                yield point


def flow_identity(segment, inherited):
    if segment.select_proc:
        return "proc", segment.call.current_proc_cpu
    if segment.call.flow_name:
        return "object", segment.call.flow_name
    return inherited


def interleaved_programs(programs, objects):
    candidates = [
        (name, plan) for name, plan in programs.items()
        if plan.derivation_order >= 2 and not plan.joined_workers
    ]
    interleaved = {}
    for (base_name, base), (race_name, race) in permutations(candidates, 2):
        if base.target != race.target:
            continue
        for index, (left, right) in enumerate(zip(base.segments, race.segments)):
            if left != right:
                break
        else:
            continue
        if left.call != right.call:
            continue

        origin = ("entry", base.target)
        for segment in base.segments[:index + 1]:
            origin = flow_identity(segment, origin)

        boundaries = {call.label: call for call in (left.boundary, right.boundary) if call}
        for fork in boundaries.values():
            other = next((call for label, call in boundaries.items() if label != fork.label), None)
            # At least one successor leaves through a flows edge. The other
            # either uses its own flows edge or follows the operation's nexthop.
            if other and not reaches(fork.label, other.label, objects):
                continue
            if len(boundaries) == 1 and not successors(fork.label, objects):
                if left.boundary != right.boundary:
                    continue
            if not reaches(left.call.label, fork.label, objects, avoiding=other.label if other else None):
                continue
            alternate = other if other and reaches(left.call.label, other.label, objects, avoiding=fork.label) else None
            identities = [
                flow_identity(plan.segments[index + 1], origin) if segment.boundary == fork else origin
                for plan, segment in ((base, left), (race, right))
            ]
            if identities[0] == identities[1]:
                continue
            for method, visit, before_action in insertion_points(base, index, fork.label, objects):
                if before_action:
                    branch, action = before_action
                    point = f"in_{method.replace('.', '_')}__branch_{branch}__before_action_{action}"
                    if visit > 1:
                        point += f"__visit_{visit}"
                else:
                    point = point_name((method, visit))
                name = f"{base_name}__race_{race_name}__{point}"
                if name in programs or name in interleaved:
                    name += f"__from_{fork.label.replace('.', '_')}"
                candidate = name
                suffix = 2
                while candidate in programs or candidate in interleaved:
                    candidate = f"{name}_{suffix}"
                    suffix += 1
                interleaved[candidate] = Insertion(base, race, index, fork, method, visit, alternate, before_action)
    return interleaved


def later_schedules(insertion, objects, delay_counts):
    start = [(insertion.segment, insertion.fork.label)]
    origin_label = operation_label(insertion.after)
    schedules = {count: {} for count in delay_counts}
    for label, origin, following, _, _ in walk_stages(insertion.base, start, objects):
        if label != insertion.after or origin[origin_label] != insertion.visit:
            continue
        for reached, visits, next_steps, can_finish, path in walk_stages(
            insertion.base, following, objects, origin, track_path=True,
        ):
            earlier = tuple((name, visit - origin.get(operation_label(name), 0)) for name, visit in path)
            last_points = []
            if next_steps:
                runtime_label = operation_label(reached)
                last_points.append((reached, visits[runtime_label] - origin.get(runtime_label, 0)))
            if can_finish:
                last_points.append(None)
            for point in last_points:
                # Fix the final slot. Earlier stages may also use that slot.
                for count, placements in schedules.items():
                    for prefix in combinations_with_replacement((*earlier, point), count - 1):
                        placements[(*prefix, point)] = None
    return schedules


def point_name(point):
    if point is None:
        return "at_end"
    label, visit = point
    name = f"after_{label.replace('.', '_')}"
    return f"{name}_{visit}" if visit > 1 else name


def higher_order_programs(programs, interleaved, objects):
    orders = {}
    used_names = set(programs) | set(interleaved)
    for name, insertion in interleaved.items():
        if insertion.before_action is not None:
            continue
        max_delays = insertion.base.derivation_order - 2
        if max_delays < 1:
            continue
        starts, _ = next_stages(insertion.race, insertion.segment, insertion.fork.label, objects)
        tails = dict.fromkeys(
            (sum(visits.values()), operation_label(label))
            for label, visits, _, can_finish, _ in walk_stages(insertion.race, starts, objects)
            if can_finish and sum(visits.values()) > 1
        )
        if not tails:
            continue
        max_delays = min(max_delays, max(length - 1 for length, _ in tails))
        schedules = later_schedules(insertion, objects, range(1, max_delays + 1))
        for length, stage in tails:
            for count in range(1, min(max_delays, length - 1) + 1):
                for points in schedules[count]:
                    suffix = "__".join(map(point_name, points))
                    stem = f"{name}__delay_{stage.replace('.', '_')}_{length}__{suffix}"
                    if len(stem) > 200:
                        stem = f"{stem[:180]}__{sha256(stem.encode()).hexdigest()[:16]}"
                    candidate = stem
                    number = 2
                    while candidate in used_names:
                        candidate = f"{stem}_{number}"
                        number += 1
                    used_names.add(candidate)
                    orders.setdefault(count + 2, {})[candidate] = DelayedRace(
                        insertion, length - count, stage, points,
                    )
    return orders
