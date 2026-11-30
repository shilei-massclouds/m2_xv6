# Todo: maybe we need to define Slot and self.table is [Slot],
# because spinlock should be on Slot and not on ProcAllocator itself.
# And also, ProcAllocator should have a marker of READ-ONLY.

import ../flows/proc.spec
import init_proc.spec

types:
    type ProcRef = Int

guards:
    GuardSpinLock(self)

props:
    # NPROC slots. Replacing a slot preserves the length and all other indices.
    table: [Maybe<Proc>] = replicate 64 Nothing

alloc() -> Maybe<ProcRef>:
    requires:
        let maybe_index = elemIndex(Nothing, self.table)
        match(maybe_index, Just(ref))
    actions:
        let new_proc = Proc()
        self.table[ref] = Just(new_proc)
        Just(ref)
    ensures:
        self.table[ref] == Just(new_proc)

    requires:
    actions:
        Nothing
    ensures:

free(ref: ProcRef) -> ():
    requires:
        ref >= 0
        ref < length(self.table)
        self.table[ref] /= Nothing
        init_proc.ref /= Just(ref)
    actions:
        self.table[ref] = Nothing
        ()
    ensures:
        self.table[ref] == Nothing

query get(ref: ProcRef) -> Maybe<Proc>:
    requires:
        ref >= 0
        ref < length(self.table)
    actions:
        self.table[ref]
    ensures:

query get_state(ref: ProcRef) -> FlowState:
    requires:
        match(self.get(ref), Just(proc))
    actions:
        proc.state
    ensures:

set_state(ref: ProcRef, old: FlowState, next: FlowState) -> ():
    requires:
        match(self.get(ref), Just(proc))
        proc.state == old
        (old == FlowState.Creating && next == FlowState.Runnable) || (old == FlowState.Runnable && next == FlowState.Running)
    actions:
        self.table[ref] = Just(Proc(proc.pid, next, proc.priv, proc.prev_priv))
        ()
    ensures:
        self.get_state(ref) == next
