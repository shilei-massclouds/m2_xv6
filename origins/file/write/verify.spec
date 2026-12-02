import ../../../fs/file_table.spec
import ../../../fs/inode_table.spec

initial_current:

props:
    shared_file: Maybe<FileRef> = Nothing

start() -> FileRef:
    requires:
    actions:
        let inode = inode_table.create()
        let ref = file_table.alloc(inode)
        self.shared_file = Just(ref)
        ref
    ensures:

check() -> ():
    requires:
        match(self.shared_file, Just(ref))
    actions:
        let content = file_table[ref].read()
        ()
    ensures:
        content == "hellohello"
