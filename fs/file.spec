import ../sync/spinlock.spec
import inode_table.spec
import file_table.spec

instance: dynamic
stored_in: file_table.table

props:
    inode_ref: InodeRef
    offset: IntToken = IntToken.Zero

write(text: StringToken) -> ():
    visibility: TASKPRIVATE_CV
    requires:
    actions:
        SpinLock.acquire(self.inode_ref)
        let offset = self.offset
        self.inode_ref->write(offset, text)
        self.offset = offset + text.len
        SpinLock.release(self.inode_ref)
        ()
    ensures:

seek(offset: IntToken) -> ():
    requires:
    actions:
        self.offset = offset
        ()
    ensures:

read(count: IntToken) -> StringToken:
    requires:
        let offset = self.offset
    actions:
        let content = self.inode_ref->read(offset, count)
        self.offset = offset + content.len
        content
    ensures:
