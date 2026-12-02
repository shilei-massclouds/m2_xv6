import ../../../fs/file_table.spec
import ../../../fs/inode_table.spec

initial_current:

props:
    shared_file: Maybe<FileRef> = Nothing

start() -> ():
    requires:
    actions:
        let inode = inode_table.create()
        let ref = file_table.alloc(inode)
        self.shared_file = Just(ref)
        ()
    ensures:

check() -> ():
    requires:
    actions:
        ()
    ensures:
        # TODO: Check the shared file after both writes.
