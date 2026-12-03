import ../../../fs/file_table.spec
import verify.spec

initial_current:

props:

run(ref: FileRef) -> ():
    requires:
        let msg = verify.msg1
    actions:
        file_table[ref].write(msg)
    ensures:
