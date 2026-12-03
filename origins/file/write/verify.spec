import ../../../fs/file.spec
import ../../../fs/file_table.spec
import ../../../fs/inode_table.spec

initial_current:

props:
    shared_file_ref: Maybe<FileRef> = Nothing
    msg1: StringToken = StringToken()
    msg2: StringToken = StringToken()

start() -> FileRef:
    requires:
    actions:
        let inode = inode_table.create()
        let ref = file_table.alloc(inode)
        self.shared_file_ref = Just(ref)
        ref
    ensures:
        self.msg1 /= self.msg2

check() -> ():
    requires:
        match(self.shared_file_ref, Just(ref))
        match(file_table.table[ref], Just(file))
        let writtenOffset = file.offset
        let msg1 = self.msg1
        let msg2 = self.msg2
    actions:
        let expectedLen = addLength(msg1.len, msg2.len)
        file_table[ref].seek(TokenLength.Zero)
        let content = file_table[ref].read(expectedLen)
        let eof = file_table[ref].read(msg1.len)
        ()
    ensures:
        writtenOffset == expectedLen
        content.len == expectedLen
        content == concatTokens([msg1, msg2]) || content == concatTokens([msg2, msg1])
        eof == emptyToken
