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
        let offset = self.offset
    actions:
        SpinLock.acquire(self.inode_ref)
        self.inode_ref->write(offset, text)
        SpinLock.release(self.inode_ref)
        self.offset = offset + text.len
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
