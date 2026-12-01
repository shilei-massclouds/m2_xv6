import ../../fs/inode_table.spec

initial_current:

props:

release_inode(inode: InodeRef) -> ():
    requires:
    actions:
        SleepLock.release(inode)
    ensures:

acquire_inode(inode: InodeRef) -> ():
    requires:
    actions:
        SleepLock.acquire(inode)
    ensures:
