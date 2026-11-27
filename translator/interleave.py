"""Find insertion points between operations of two first-order plans."""

from dataclasses import dataclass
from itertools import permutations

from .entry import EntryCall, EntryProgram


@dataclass(frozen=True)
class Insertion:
    base: EntryProgram
    race: EntryProgram
    segment: int
    fork: EntryCall
    after: str
    visit: int
    alternate_fork: EntryCall | None = None


def successors(label, objects):
    owner, method = label.rsplit(".", 1)
    spec = objects["proc" if owner.endswith(".curr_proc") else owner]
    return tuple(dict.fromkeys(
        f"{owner}.{branch.nexthop.method}"
        for branch in spec.operations[method].branches if branch.nexthop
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


def insertion_points(program, segment_index, fork, objects):
    # Counts are relative to the fork and include distinct visits on bounded loops.
    # Walk only explicit flow edges. Actions inside a method run to completion.
    def next_steps(index, label):
        segment = program.segments[index]
        if segment.boundary and label == segment.boundary.label:
            return [(index + 1, program.segments[index + 1].call.label)]
        return [(index, target) for target in successors(label, objects)]

    pending = [(segment_index, fork, {})]
    visited = set()
    yielded = set()
    while pending:
        index, label, visits = pending.pop()
        state = (index, label, frozenset(visits.items()))
        if state in visited:
            continue
        visited.add(state)
        after = operation_label(label)
        visit = visits.get(after, 0) + 1
        if visit > program.recursion_limit:
            continue
        following = next_steps(index, label)
        if not following:
            continue
        point = (label, visit)
        if point not in yielded:
            yielded.add(point)
            yield label, visit
        new_visits = {**visits, after: visit}
        pending.extend((i, name, new_visits) for i, name in reversed(following))


def flow_identity(segment, inherited):
    if segment.select_proc:
        return "proc", segment.call.current_proc_cpu
    if segment.call.flow_name:
        return "object", segment.call.flow_name
    return inherited


def interleaved_programs(programs, objects):
    candidates = [(name, plan) for name, plan in programs.items() if plan.derivation_order == 2]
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
            for after, visit in insertion_points(base, index, fork.label, objects):
                name = f"{base_name}__race_{race_name}__after_{after.replace('.', '_')}"
                if visit > 1:
                    name += f"_{visit}"
                if name in programs or name in interleaved:
                    name += f"__from_{fork.label.replace('.', '_')}"
                candidate = name
                suffix = 2
                while candidate in programs or candidate in interleaved:
                    candidate = f"{name}_{suffix}"
                    suffix += 1
                interleaved[candidate] = Insertion(base, race, index, fork, after, visit, alternate)
    return interleaved
