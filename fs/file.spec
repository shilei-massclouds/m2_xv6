
import inode_table.spec

types:
    type FileRef = Int

    struct FileEntry:
        inode: InodeRef
        offset: Int

guards:
    GuardSpinLock(self)

props:
    table: [Maybe<FileEntry>] = replicate 100 Nothing

alloc(inode: InodeRef) -> FileRef:
    requires:
        match(elemIndex(Nothing, self.table), Just(ref))
    actions:
        self.table[ref] = Just(FileEntry(inode, 0))
        ref
    ensures:
        self.table[ref] == Just(FileEntry(inode, 0))

write() -> ():
    requires:
    actions:
        # TODO: Define the write arguments and update the file state.
        ()
    ensures:
