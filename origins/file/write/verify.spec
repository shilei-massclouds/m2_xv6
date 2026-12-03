import ../../../fs/file.spec
import ../../../fs/file_table.spec
import ../../../fs/inode_table.spec

initial_current:

props:
    shared_file_ref: FileRef = ref
    msg1: StringToken = StringToken()
    msg2: StringToken = StringToken()

start() -> FileRef:
    requires:
    actions:
        let inode = inode_table.create()
        let ref = file_table.alloc(inode)
        ref
    ensures:
        self.msg1 /= self.msg2

check() -> ():
    requires:
    actions:
        let length = self.msg1.len() + self.msg2.len()
        let content = file_table[ref].read(length)
        ()
    ensures:
        length == content.len()
        content == (self.msg1 ++ self.msg2) || (self.msg2 ++ self.msg1)
