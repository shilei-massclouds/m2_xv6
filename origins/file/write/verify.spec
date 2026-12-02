import ../../../fs/file.spec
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
        match(inode_table.default_inode, Just(inode))
    actions:
        let content = file_table[ref].read()
        ()
    ensures:
        content == "hellohello"
        file_table.table[ref] == Just(File(inode, 10))
