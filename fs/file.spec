
types:
    # Todo: define Inode type

alloc() -> File:
    requires:
    actions:
        let inode = Inode()
        inode
    ensures

