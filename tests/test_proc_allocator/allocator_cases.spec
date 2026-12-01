import ../../kernel/init_proc.spec
import ../../kernel/proc_allocator.spec
import ../../flows/proc.spec

props:

reuse() -> ():
    requires:
        length(proc_allocator.table) == 64
    actions:
        let first = proc_allocator.alloc()
        let second = proc_allocator.alloc()
        let created = proc_allocator.get(0)
        let neighbor = proc_allocator.get(1)
        proc_allocator.set_state(0, FlowState.Creating, FlowState.Runnable)
        let previous = proc_allocator.get(0)
        proc_allocator.free(0)
        let empty = proc_allocator.get(0)
        let reused = proc_allocator.alloc()
        let reallocated = proc_allocator.get(0)
        let same_neighbor = proc_allocator.get(1)
        ()
    ensures:
        first == Just(0)
        second == Just(1)
        empty == Nothing
        reused == first
        created == Just(Proc())
        previous == Just(Proc(0, FlowState.Runnable, Privilege.Kernel, Privilege.Kernel))
        reallocated == created
        neighbor == Just(Proc())
        same_neighbor == neighbor
        length(proc_allocator.table) == 64

full() -> ():
    requires:
    actions:
        self.fill(64)
        let extra = proc_allocator.alloc()
        ()
    ensures:
        extra == Nothing
        elemIndex(Nothing, proc_allocator.table) == Nothing
        length(proc_allocator.table) == 64

fill(remaining: Int) -> ():
    requires:
        remaining > 0
    actions:
        proc_allocator.alloc()
        self.fill(remaining - 1)
    ensures:

    requires:
        remaining == 0
    actions:
        ()
    ensures:

out_of_bounds() -> ():
    requires:
    actions:
        proc_allocator.get(64)
        ()
    ensures:

free_empty() -> ():
    requires:
    actions:
        proc_allocator.free(0)
    ensures:

init_empty() -> ():
    requires:
    actions:
        init_proc.init_once(0)
    ensures:

free_init() -> ():
    requires:
    actions:
        proc_allocator.alloc()
        init_proc.init_once(0)
        proc_allocator.free(0)
    ensures:

init_twice() -> ():
    requires:
    actions:
        proc_allocator.alloc()
        init_proc.init_once(0)
        init_proc.init_once(0)
    ensures:
