# Specification format

## Entry specification (`main.spec`)

```text
import bp.spec
import ap.spec

main:
    entry: bp.start()
    flows:
        ap.start_wait: bp.start
```

`make` builds executables under `build/bin/`. Each executable starts with a fresh
`Gv` and fresh flow state. An entry without an `initial_cv` uses `zeroCV`.
A top-level `entry:` uses
`hello` as the block name. The older `contention_vector: zeroCV` line can be omitted.

`make run` uses the root `main.spec`. Use `make run ORIGIN=origins/file/write`
to run `origins/file/write/main.spec` with build output under `build/origins/file/write/`.

`entry:` starts the execution path. A `nexthop` follows a method on the same
object. Each row `A: B` in the optional `flows:` section specifies a cross-object
dependency. Refer to methods of directly imported objects. The program for
that dependency follows the current flow to `B`, completes `B`, then passes its
return value to the single parameter of `A`. A `()` result can also continue
to a zero-argument method. The root takes the arguments from `entry:`.
Use `A: B || C` to generate a path from each predecessor. Both predecessor
results must match `A`'s signature. Rows can refer to parents declared later.

Use `A: B && C` to run `A` after both `B` and `C` have completed. Use one kind
of connector per dependency row. An entry can declare one such join for
single-operation flows that start at the same fork.
Each worker receives the same fork result and returns `()`. A fork that returns
`()` can also feed a zero-argument worker. The join takes no arguments. Each
executable runs the fork once, shares `Gv` across the workers, and runs the join
once after the workers finish. First order runs each worker to completion in
each possible worker order. Use `derivation_order: 2` to also insert one full
worker at an action boundary inside another worker, including inside an ordinary
operation called by that worker. Higher orders can split the inserted worker
at its own action boundaries and resume it later.

Use `cpu.curr_proc.start: cpu.sched_loop` to hand off to the process selected
by a CPU. After the scheduler exits, `Nothing` ends the path. `Just(ref)`
looks up the selected process through `proc_allocator.get` in the scheduler
flow, then activates the process flow and calls `start`. An empty slot or a
failed `start` precondition is an error. A subsequent `cpu.curr_proc` step on
that path uses the same selected process. When BP and AP both lead to a shared
step, each path continues through its own `curr_proc`.

An optional `recursion_limit:` after `entry:` sets how many times each
`object.method` can run as a flow step, including its first execution. It takes a
positive integer and defaults to `1`. Each executable starts its own counts and
reports an error before entering a step that would exceed the limit.

Each executable passes the same `Gv` through its calls. The example builds
`main_bp_sched_loop` for BP's local continuation and `main_ap_sched_loop` for
the dependency that enters AP after `bp.start`. A block with only `entry:` uses
the block name for its executable. If a generated name is already in use, a
numeric suffix such as `_2` is appended.

An entry block can end with `expect_result: Ok` or
`expect_result: Err("message fragment")`. Join alternatives with `||`, as in
`expect_result: Ok || Err("no matching requires")`. `Ok` expects normal completion.
`Err` matches a nonempty fragment of a CV violation report or a Haskell `error`
message. Use `\n` to match across report lines.

Each executable generated from the block checks the alternatives in declaration
order, at every derivation order. The first match exits with status 0. A
mismatch prints the expected and actual results to standard error and exits
with status 1. Omitting `expect_result` accepts normal completion.

After running the programs, `make run` and `make test` print a `Summary` for each
entry block. Counts show how many programs matched each alternative, including
zero. A skipped candidate is counted as `Skipped`.

## Second-order derivation

Entry source files are written to `build/main/entries1/`. An entry block can
add `derivation_order: 2` after `entry:` and any `recursion_limit:` to also
generate interleaved programs in `build/main/entries2/`. `make run` runs the
first-order programs followed by the second-order programs.

Each second-order program pairs two paths from the same entry block. It runs
the common prefix once, then inserts the race chain's suffix at a boundary in
the base chain. Each pair is tried in both directions. A method boundary follows
the completed operation, including its `ensures` and `exit`, and precedes the
next `nexthop` or `flows` operation. The reverse pairing already covers the
execution order that would result from inserting at the final method boundary.

After the fork, second order also inserts the entire race suffix between
adjacent action lines in a base-chain method. To count these boundaries, omit
one-sided synchronization calls such as `RemoteCpus.enable()`. They still run
in source order. For `read`, `RemoteCpus.enable()`, `write`, the boundary is
immediately before `write`, after the CV update. The first and last action
groups execute with the method's entry and exit code, respectively. For tree
paths, an ordinary call in `actions` runs as part of its enclosing line. For
joined workers, the planner follows ordinary calls into the callee's action
boundaries up to the first repeated operation on a call path.

The generated program name identifies the base chain, the race chain, and
the boundary. For an action boundary it also identifies the branch and the
next action's position after filtering. A program prints `[ SKIP ]` if its
actual path cannot reach the selected boundary.

At the fork, each chain captures the argument to its next operation from the
common prefix. At the insertion point, the race chain consumes its own captured
argument and updates the shared `Gv`. The base chain then resumes with its
original argument and active flow identity. A suspended method also keeps its
local bindings, entry snapshots, and active guards. Each flow uses its own CV
and `current` fields, and both chains enforce CV checks. The block's `expect_result` determines
whether a reported violation is an accepted result.

## Third- and higher-order derivation

Set `derivation_order: 5` to generate up through fifth order. The option accepts
a positive integer and defaults to `1`. Sources for order `N` appear in
`build/main/entriesN/`. `make run` executes the programs in ascending order.

For each second-order insertion, order `N` delays the last `N - 2` race stages.
At least one race stage must stay at the original insertion point. The delayed
stages can run at any later base boundary, including after normal base
completion. They keep their original order and can share a boundary. For
example, if the race starts with `A B C D`, fourth order can leave `A B` at
the original boundary and put `C` and `D` at different boundaries or run them
together at a single later boundary. Each placement produces a separate
program. Its name includes `__delay_` and uses `__at_end` for a placement
after normal base completion.

Both chains resume with their own arguments, active flow identity, and
recursion counts. Every stage reads the latest shared `Gv` and enforces CV
checks. The planner uses the declared stage graph to enumerate candidate
paths. A program reports `[ SKIP ]` if its branch choices miss a planned
boundary or if the delayed stage has a successor at runtime.

For joined workers, the planner uses action boundaries for both the initial
insertion and the delayed stages. It splits the last `N - 2` stages of the
inserted worker at its own action boundaries and places them at later action
boundaries of the base worker or after the base worker completes. The join runs
after all workers have finished. A program reports `[ SKIP ]` when a worker
misses a planned boundary or synchronization prevents the planned resumption.

## Object specification

```text
import %PATH/OBJECT.spec

types:
    enum FlowState = Running | WFI | Switched
    type ProcRef = Int

visibility: CPUSCOPE_CV

guards:
    GuardSmpAtomic(self)

props:
    %FIELD: %TYPE = %VALUE

%OP(%ARG: %TYPE, ...) -> %TYPE:
    visibility: FULLSCOPE_CV
    guards:
        GuardSpinLock(self)
    requires:
        %BOOL-CONDITION
    actions:
        %ACTION
    ensures:
        %BOOL-CONDITION
```

## Declarations and imports

Lines whose first non-whitespace character is `#` are comments.
Use four spaces per indentation level. A specification has zero or more
fields and one or more operations.
Each operation takes zero or more typed arguments and has one return type.
Use a Haskell type name, `()`, a list `[T]`, or an optional value `Maybe<T>`
for each declared type. The optional `types` section before `props` declares
enumerations, aliases, and value records. Refer to enum values as `FlowState.Running`, and use
a direct import to refer to a type declared in another specification. The file stem
`proc` gives the object name `proc` and the record type `Proc`. A stem with
underscores such as `run_q` gives the record type `RunQ`.
Each singleton field needs an initializer for entry generation. For example,
`name: String = "initial"` and `value: Int = 0` initialize a string and an integer.
`msg: StringToken = StringToken()` allocates a symbolic input token at entry.

Every enum provides `Type.decode(value)` in operation expressions. It takes an
`Int` and returns a member of that enum. An unmapped code aborts the derivation
with an error that includes the enum name and the invalid number. For
`enum FlowState = Running | Switched`, the codes follow declaration order
starting at `0`. To match external numbers, give each member a distinct code,
as in `enum SyscallNr = SYS_OPEN = 15 | SYS_CLOSE = 21`.
`SyscallNr.decode(15) == SyscallNr.SYS_OPEN` compares enum members.
`SyscallNr.SYS_OPEN.code` returns the member's integer code for comparisons
with raw numbers.

Declare a value record with `struct` under `types` and indent its fields:

```text
types:
    struct Frame:
        a0: Int = 0
        a7: Int = 0
```

`Frame()` uses the field defaults. `Frame(3, 7)` supplies values in declaration
order, and `tf.a0` reads a field. These records are passed as values. In operation
expressions, record constructors can omit trailing fields that have defaults.

For any `struct` value, `tf.update(a0=3, a7=tf.a0)` returns a copy with the
named fields replaced. The other fields and `tf` keep their original values.
Supply at least one field, and name each declared field at most once.

Place `instance: dynamic` after imports to declare a record type. For example,
`Proc(pid, FlowState.Creating)` supplies values in field declaration order.
When every field has a default, `Proc()` builds a record from those defaults.
The `curr_proc` handoff calls a method on the selected `Proc`. Its methods read
the active slot through `self` and write field assignments back to that slot. The default
`instance: singleton` creates a field in `Gv` and supports operations on that
instance.

Use `stored_in: file_table.table` on a dynamic `File` to store its instances in
a singleton's `[Maybe<File>]` field. Import `file_table.spec` to call an instance
method such as `file_table[ref].write()`. The index selects the allocated slot,
and `self` reads and updates that instance. Indexed calls require the table
object to store a single dynamic type. An empty or out-of-bounds slot aborts
derivation. The operation uses the caller's flow state and CV.

When the table's specification declares `type FileRef = Int`, `FileRef`
identifies a stored `File`. In `actions`, `ref->write(text)` on a `FileRef`
parameter is shorthand for `file_table[ref].write(text)`. The same syntax
works on typed `self` fields, as in `self.inode_ref->read(offset, count)`.
Import the table as for an indexed call.

Put imports before the rest of a specification. Resolve relative paths from
the importing file. A cross-object call needs the target in the object's imports.
The file stem supplies the object name, so `import data/obj0.spec` makes `obj0`
available. `main.spec` must directly import the object named in `entry`.
Arguments to the entry are constant expressions. Its result is discarded.

An abstract specification declares `instance: abstract` and supplies shared
fields and methods. Put `extends path/to/parent.spec` after the imports in a
singleton specification to inherit them. The translator combines the parent's
fields, methods, and imports with the child's before checking `nexthop` and
generating Haskell. The child can omit `props:` when it adds no fields. Each
concrete child gets its own fields and methods in the generated code, with
`self` referring to that child. Declare object-level settings such as
`initial_cv`, `visibility`, and `guards` on the concrete child. The translator
accepts one abstract parent per child and rejects duplicate field or method
names.

## Operation branches

Repeat the `requires`, `actions`, and `ensures` group for each branch, in priority order.
Each condition section is a conjunction. An empty section is true.
The first matching `requires` selects its branch. `ensures` checks the final state.
An unmatched operation or a failed `ensures` raises an error.

After a branch's `ensures` block, optionally add `nexthop: self.method(args)` at
the same indentation as `ensures:`. `nexthop: method(args)` is equivalent.
The arguments can refer to local values in the selected branch. The target is
a method on the same object. When a flow reaches the method, it follows the selected branch's
`nexthop` after `ensures` succeeds and `exit` finishes. A branch without a
`nexthop` ends the flow at that method. A cross-object dependency can continue
from that method when the generated program names it as the boundary. Calls in
`actions` execute one method and receive its declared result.

`breakhop: method(args)` declares a next hop and gives the derivation scheduler
one opportunity to advance another flow after the branch completes. The
scheduler resumes the saved next hop with its original arguments. A nested call
preserves its caller's local bindings and snapshots across the switch. A target
with the same result type supplies the value to the caller when it returns.
A call keeps its original result when the target has a different result type.
The derivation reports an error if it exceeds 1024 `breakhop` events.

Use `match(value, pattern)` in `requires` for `[]`, `(x:xs)`, `Nothing`, or
`Just(x)`. Evaluate requirements in source order against the entry snapshot.
Variables bound by a pattern are available in later requirements, actions,
and postconditions of that branch.

An `actions` section has one or more lines. Each line is a field assignment,
an object operation call, a sync primitive call, a local binding, or a value expression. Lines
run in order and each passes its updated state to the next. The last line supplies
the operation's result. Earlier results are discarded. The `ensures` checks run
after the last action, using the final state.

An assignment `self.FIELD = EXPRESSION` yields the new field value. A call
`OBJECT.OP(ARGUMENT, ...)` yields the callee's result, for example `obj0.op0(0)`.
A slot assignment `self.FIELD[index] = EXPRESSION` yields the updated element
and replaces just that element in the list.
A value expression yields its value. Use `()` for a unit result.
Use `Nothing` and `Just(value)` for optional values. A local binding such as
`let next = run_q.pick()` saves the result for later actions and postconditions in
the same branch. Place a result-producing action after the local binding. Use
`self.operation(...)` to call another method of the current object.

Expressions can use `self.FIELD`, the operation's arguments, literals, and the
functions `show`, `length`, and `last`. Use `last` with a nonempty list. Use
`replicate 64 Nothing` to initialize 64 empty slots. `elemIndex(value, xs)`
returns the first matching zero-based index as `Maybe<Int>`. Read a slot as
`self.FIELD[index]` and check the index bounds before reading or replacing it.
`replace_at(index, value, xs)` returns the list with that slot replaced.
A local binding can read a field of a dynamic record as `proc.state` when
that field identifies one visible dynamic type.
The supported operators are `+`, `-`, `*`, `/`, `++`, `==`, `/=`, `<`, `<=`, `>`,
`>=`, `&&`, and `||`. Operation expressions also accept `&` for bitwise AND,
as in `(omode & OpenFlag.O_CREATE.code) /= 0`. Use parentheses for grouping.

`StringToken` is an ordered list of fragments `(input ID, start in input, length)`.
`StringToken()` in singleton `props` allocates a token in the initial state.
In `actions`, `let msg = StringToken()` allocates a fresh token each time it runs.
Each input has its own identity and independent positive length symbol. Use
`emptyToken` for empty content and `IntToken.Zero` for a zero offset or count.
`msg.len` yields an `IntToken`, which represents a nonnegative symbolic integer.
`a + b` adds two `IntToken` values. `a <= b` succeeds if the model can establish
that `a` is at most `b` for all input lengths. Both comparisons may return `False`
when neither ordering can be proved.

`a ++ b` joins two `StringToken` values in order and also supports ordinary
list concatenation. `concatTokens([a, b])` joins a list of tokens.
`content.read(offset, count)`
returns up to `count` starting at `offset`. In `actions`, `self.content.write(offset, input)`
updates the `StringToken` field in one step. It replaces the range starting at
`offset`, extending content as needed. For writes, callers check that the offset
is within the content or at its end. Slicing retains the original IDs and adjusts
the fragment starts and lengths symbolically. Equality compares the resulting
fragment lists.

`File.seek(offset)` sets the absolute offset. `File.read(count)` reads from that
offset and advances it by the length actually read. At or past the end it returns
`emptyToken`. `Inode.read(offset, count)` reads at an explicit offset.

`requires` and `ensures` can read `OBJECT.FIELD` from a directly imported
object. All conditions in a phase read the same `Gv` snapshot. `requires`
reads it after guard acquisition and before the actions. `ensures` reads it
after the actions and before guard release.

Declare a read-only operation with `query`, as in `query get(ref: ProcRef) -> Maybe<Proc>:`.
Each query branch has one value expression in `actions:`. A call in a contract,
such as `proc_allocator.get(ref) /= Nothing`, evaluates the query on that
contract's snapshot without entering a separate operation. The query checks
its own requirements against the same snapshot. A standalone call or local
binding in `actions:` uses the normal operation entry and exit hooks.

Use `let name = EXPRESSION` in either condition section to name a value from
that section's snapshot. The name is visible from its declaration through the
end of the branch. Only Boolean conditions participate in the conjunction.
Each branch has its own scope. Defining a name twice in the same branch,
including an operation argument or a pattern variable, is a translation error.

In `requires` and `ensures`, a separate condition line can compare the four
contention counts against a tuple of integer literals, as in
`CV == (0, 0, 0, 0)`.

## Global and flow-local state

Each singleton object reachable from `main.spec` through imports contributes one
direct field to `Gv`, the global state. For example, `bp.spec` and `obj0.spec` contribute
`bp` and `obj0`, respectively. `initialGv` uses the imported objects' field defaults.
The caller and callee use the same `Gv`. `self` refers to the current object in
each operation.

Declare `initial_cv` before `props` to give a flow its initial CV.

```text
initial_cv:
    (0, 0, 0, 0)
    (Global, Global, self, self)
```

The first row gives the counts in `localIrq`, `localTasks`, `remoteIrq`,
`remoteTasks` order. The second row gives one initial protection for each domain.
Use `Global` for global protection, `self` for protection of the current
instance, and `Nothing` for an empty stack.

Declare private state for a flow with `initial_current` before `props`.

```text
initial_current:
    tf: TrapFrame = TrapFrame()
```

An entry or flow dependency targeting an object with `initial_cv` or
`initial_current` activates that flow. First activation loads its initial CV
and private values. Later activations resume both. Ordinary calls and `nexthop`
use the active flow. Interleaved flows with different `FlowId`s each keep their
private state and share the same `Gv`. Each Proc instance has its own flow state,
which is discarded when its slot is freed.

Use `current.tf` to read the value and `current.tf.a0` to read a member. An
assignment such as `current.tf = current.tf.update(a0=3)` writes the new value
to the active flow and yields that value. In `requires` and `ensures`, these
reads use the snapshots before and after the actions, respectively. A local
binding such as `let tf = current.tf` follows the usual snapshot rules.

Omit `initial_current` for an empty set of private fields. A read or write of
a field that the active flow lacks aborts derivation and reports the source
location, field, and flow. A field name must be declared somewhere in the
project and have the same type in all its declarations.

The process allocator owns a 64-slot `[Maybe<Proc>]`. `ProcRef` is the slot
index used by the run queue, `bp.curr_proc`, and `init_proc.ref`. Boot registers
the first allocation as `init_proc` and puts it on the run queue. The allocator
keeps that slot occupied. Callers must remove all queue and CPU references
before freeing any other slot. An index may be reused by a later allocation.

The default CV starts as `(0,0,0,0)` in local IRQ, local tasks, remote IRQ, and remote
tasks order. Each component starts with one global protection, which covers
every object in that domain. A target protection covers the named object.
Actions may call `LocalIrq.enable()`, `LocalIrq.disable()`, `Preemption.enable()`,
`Preemption.disable()`, `LocalMultiTasks.enable()`, and `RemoteCpus.enable()`. Each
`enable` increments its affected components and removes their top global
protections if present. It is an error to enable a component whose top entry
is a target protection. Each `disable` decrements its component and adds a
global protection. These calls yield `()`.

An optional `guards` section before `props` applies to every operation on the
object. On entry, each operation acquires the object guards in declaration
order, then any guards declared by that operation in declaration order.

`GuardSpinLock(self)` adds global protection to the two local components and
protection for `self` to the two remote components. It restores the local
protections and pops the remote protections on exit.
`GuardSmpAtomic(self)` decrements all four components and pushes target
protection for `self` onto all four stacks. Its release pops those entries and
increments the four components.

Use `SpinLock.acquire(ref)` and `SpinLock.release(ref)` for an explicit spin
lock, or `SleepLock.acquire(ref)` and `SleepLock.release(ref)` for an explicit
sleep lock. A reference has a named `Int` type such as `InodeRef`. For a stored
object, the lock and the method entrance use the same target, such as `inode[0]`
for an `InodeRef` with index zero. `self` identifies the current object.
Import `sync/spinlock.spec` from any spec that uses `SpinLock`. An explicit spin
lock adjusts the CV as `GuardSpinLock` does and retains its owning flow across
method returns. When another flow holds the lock, the model uses `breakhop` to
retry the acquisition after giving the scheduler a chance to advance the owner.
Acquiring a lock already owned by the current flow or releasing another flow's
lock aborts derivation. `SpinLock.release(self)` also supports the preloaded
remote protection used on process entry.

`SleepLock.acquire(ref)` decrements `localTasks` and `remoteTasks` in the active
flow's CV and pushes protection for `ref` onto both stacks. `SleepLock.release(ref)`
requires that protection at the top of both stacks, pops it, and increments both
components. A mismatch aborts derivation.

Declare an optional `visibility` before `props` to set the default for every
operation on an object. An operation can override it before its first `requires`.
When neither declares a visibility, the operation uses `FULLSCOPE_CV`.
`FULLSCOPE_CV` is `(1, 1, 1, 1)`, `CPUSCOPE_CV` is `(1, 1, 0, 0)`, and
`TASKPRIVATE_CV` is `(0, 0, 0, 0)`, in the same order as `Gv.cv`.
`TASKPRIVATE_CV` excludes all four domains from the method's contention check.
Each callee uses its own resolved visibility.

After acquiring guards, `enter` takes the componentwise minimum of the current
`Gv.cv` and the visibility vector. Each resulting count must be at most zero.
A component marked `1` must also have a global protection or a target protection
for the operation's object or one of its `protected_by` targets anywhere in its
stack. The visibility check leaves `Gv.cv` available to contracts and callees
with its original counts and protections. A failed check reports the violated
domains, the environment, visibility, and effective vectors, and the stacks for
the violated domains.

A successful check prints `OBJECT.OP entering ..` followed by the same three
vector rows, then proceeds to `requires`. After the `actions` and `ensures`
succeed, the operation releases the guards in reverse order and prints
`OBJECT.OP exited!`.

## Tests

Run `make test` to build and run the targets declared in each
`tests/*/main.spec`. Each test suite keeps its generated sources, compiler
outputs, and executables in its own directory under `build/tests/`. A
translation or compilation failure, or a nonzero exit from a test program,
fails the test run. `make clean` removes the test outputs.
