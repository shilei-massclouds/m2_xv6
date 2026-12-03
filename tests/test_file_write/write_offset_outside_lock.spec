import ../../fs/file.spec
import ../../fs/file_table.spec
import ../../fs/inode_table.spec
import ../../sync/spinlock.spec

visibility: TASKPRIVATE_CV

props:

write(ref: FileRef, text: StringToken) -> ():
    requires:
        match(file_table.table[ref], Just(file))
        # Snapshot the offset before acquiring the inode lock.
        let offset = file.offset
        let inode_ref = file.inode_ref
    actions:
        self.write_at(ref, inode_ref, offset, text)
    ensures:

write_at(ref: FileRef, inode_ref: InodeRef, offset: IntToken, text: StringToken) -> ():
    requires:
    actions:
        SpinLock.acquire(inode_ref)
        inode_table[inode_ref].write(offset, text)
        # File.seek checks for protection of the FileRef target.
        SpinLock.acquire(ref)
        file_table[ref].seek(offset + text.len)
        SpinLock.release(ref)
        SpinLock.release(inode_ref)
        ()
    ensures:
