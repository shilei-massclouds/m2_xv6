import ../../flows/ap.spec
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
        proc_allocator.get_state(0) == FlowState.Running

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
        created == FlowState.Creating
        queued == FlowState.Runnable
        next == allocated
        picked == FlowState.Runnable
        run_q.queue == []
        bp.curr_proc == allocated
        proc_allocator.get_state(0) == FlowState.Running

rejects_second_put() -> ():
    requires:
    actions:
        proc_allocator.alloc()
        run_q.put(0)
        run_q.put(0)
    ensures:

ap_scheduled_init() -> ():
    visibility: CPUSCOPE_CV
    requires:
    actions:
        ()
    ensures:
        ap.inited == True
        ap.state == FlowState.Switched
        init_proc.ref == Just(0)
        ap.curr_proc == init_proc.ref
        bp.curr_proc == Nothing
        run_q.queue == []
        proc_allocator.get_state(0) == FlowState.Running

ap_rechecks_start() -> ():
    requires:
    actions:
        ap.poll_start()
        self.ap_is_waiting()
        bp.start()
        ap.poll_start()
    ensures:
        ap.state == FlowState.Running
        ap.inited == False

ap_is_waiting() -> ():
    requires:
        ap.state == FlowState.BusyCheck
    actions:
        ()
    ensures:
