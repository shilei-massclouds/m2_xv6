import ../../flows/bp.spec
import ../../flows/proc.spec
import ../../kernel/init_proc.spec
import ../../kernel/proc_allocator.spec
import ../../kernel/run_q.spec

props:

empty_queue() -> ():
    requires:
    actions:
        let next = run_q.pick()
        bp.switch_to(next)
    ensures:
        next == Nothing
        run_q.queue == []
        bp.state == FlowState.WFI
        bp.curr_proc == Nothing

after_boot() -> ():
    requires:
    actions:
        bp.start()
        bp.sched_loop()
    ensures:
        bp.state == FlowState.Switched
        init_proc.ref == Just(0)
        bp.curr_proc == init_proc.ref
        run_q.queue == []
        proc_allocator.get_state(0) == Just(FlowState.Running)

created_to_running() -> ():
    requires:
    actions:
        let allocated = proc_allocator.alloc()
        let created = proc_allocator.get_state(0)
        run_q.put(0)
        let queued = proc_allocator.get_state(0)
        let next = run_q.pick()
        let picked = proc_allocator.get_state(0)
        bp.switch_to(next)
    ensures:
        allocated == Just(0)
        created == Just(FlowState.Creating)
        queued == Just(FlowState.Runnable)
        next == allocated
        picked == Just(FlowState.Runnable)
        run_q.queue == []
        bp.curr_proc == allocated
        proc_allocator.get_state(0) == Just(FlowState.Running)

rejects_second_put() -> ():
    requires:
    actions:
        proc_allocator.alloc()
        run_q.put(0)
        run_q.put(0)
    ensures:
