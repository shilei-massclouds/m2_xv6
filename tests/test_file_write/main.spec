import ../../origins/file/write/verify.spec
import ../../origins/file/write/worker1.spec
import ../../origins/file/write/worker2.spec
import offset_worker1.spec
import offset_worker2.spec

file_write:
    entry: verify.start()
    derivation_order: 2
    flows:
        worker1.run: verify.start
        worker2.run: verify.start
        verify.check: worker1.run, worker2.run
    expect_result: Ok

file_write_offset_outside_lock:
    entry: verify.start()
    derivation_order: 2
    flows:
        offset_worker1.run: verify.start
        offset_worker2.run: verify.start
        verify.check: offset_worker1.run, offset_worker2.run
    expect_result: Ok || Err("condition: writtenOffset == expectedLen")
