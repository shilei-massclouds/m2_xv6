import verify.spec
import worker1.spec
import worker2.spec

file_write:
    entry: verify.start()
    flows:
        worker1.run: verify.start
        worker2.run: verify.start
        verify.check: worker1.run, worker2.run
