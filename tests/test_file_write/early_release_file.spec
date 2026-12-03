import ../../fs/inode_table.spec
import ../../sync/spinlock.spec
import early_release_verify.spec

instance: dynamic
stored_in: early_release_verify.files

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
        SpinLock.release(self.inode_ref)
        self.offset = offset + text.len
        ()
    ensures:
