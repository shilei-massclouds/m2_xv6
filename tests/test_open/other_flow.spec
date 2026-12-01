import ../../fs/inode_table.spec

initial_current:

props:

release_inode(inode: InodeRef) -> ():
    requires:
    actions:
        SleepLock.release(inode)
    ensures:

acquire_and_release_inode(inode: InodeRef) -> ():
    requires:
        CV == (0, 0, 0, 0)
    actions:
        SleepLock.acquire(inode)
        self.check_held()
        SleepLock.release(inode)
    ensures:
        CV == (0, 0, 0, 0)

check_held() -> ():
    requires:
        CV == (0, -1, 0, -1)
    actions:
        ()
    ensures:
