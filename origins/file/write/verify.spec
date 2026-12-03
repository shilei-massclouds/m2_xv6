import ../../../fs/file.spec
import ../../../fs/file_table.spec
import ../../../fs/inode_table.spec

initial_current:

props:
    shared_file: Maybe<FileRef> = Nothing
    msg1: StringToken = emptyToken
    msg2: StringToken = emptyToken

start() -> FileRef:
    requires:
    actions:
        let inode = inode_table.create()
        let ref = file_table.alloc(inode)
        self.shared_file = Just(ref)
        let msg1 = StringToken()
        let msg2 = StringToken()
        self.msg1 = msg1
        self.msg2 = msg2
        ref
    ensures:
        self.msg1 /= self.msg2

check() -> ():
    requires:
        match(self.shared_file, Just(ref))
        match(inode_table.default_inode, Just(inode))
        let msg1 = self.msg1
        let msg2 = self.msg2
    actions:
        let content = file_table[ref].read()
        ()
    ensures:
        file_table.table[ref] == Just(File(inode, addLength(msg1.len, msg2.len)))
        content == concatTokens([msg1, msg2]) || content == concatTokens([msg2, msg1])
