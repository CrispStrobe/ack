# W64 reconciliation with SC01 and current main

This checkpoint records source composition, not fresh execution qualification.
It preserves the original arithmetic audit and all its retained failures.

## Source identity

Published candidate `a8e103441c707be89c304fbdf936ddb209c142e0` has Git tree
`ce4efc81afd9649b3239dcb3f6f85f074d0fb44e`. Its parents are original W64
head `33fe687592ae73fd49b5d6880a4d001629654900` and pending SC01 dependency
`88234b3245355ddece977cda4cb10a8d9ef58cdc`. The latter preserves merged main
`fcb1bb595a5f8d8a50963127993ff999cd42dead`, including EM22, instruction
budgeting, i51 work, assembler-reference checks and the desktop roadmap.

[source-composition.json](source-composition.json) independently verifies all
16 W64 implementation/test/workflow deltas. Fifteen resulting blobs equal
original W64 exactly; `ccpp.yml` adds the original four W64 lines while
preserving all new checks. The other 45 dependency implementation paths and
all 26 original W64 audit files retain their Git identities. The two conflicts
were documentation conflicts. Nine changed Markdown files passed checks for
305 local targets and 37 fragments; whitespace checks passed. All four PLAN
and eighteen shared-roadmap W64 checkboxes remain unchanged and open.

The actual PR merge checkout
`6f155abf4fc4708f4d09c2331b51120bd5524730` has exactly the same Git tree as
the push candidate. PR receipts must nevertheless retain that distinct commit
identity. No package-byte equivalence between independently built packages is
inferred from source-tree equality.

## Fresh qualification gates

| Source / event | Run | Required scope |
| --- | --- | --- |
| `a8e10344`, push | [Linux](https://github.com/CrispStrobe/ack/actions/runs/47146523562) | Native compiler and shared frontend/i51 compatibility |
| `a8e10344`, push | [Numerical](https://github.com/CrispStrobe/ack/actions/runs/47146523550) | 84 wide-value execution cells and 147 constant checks per Linux target |
| `a8e10344`, push | [Consumers](https://github.com/CrispStrobe/ack/actions/runs/47146523555) | Both existing consumer jobs |
| `a8e10344`, push | [Wasm](https://github.com/CrispStrobe/ack/actions/runs/47146523441) | Fresh package, declared-layout checks and existing browser/runtime suite |
| Actual PR merge checkout | [Native hosts](https://github.com/CrispStrobe/ack/actions/runs/47146539283) | Native macOS/Windows builds, frontend diagnostics and Windows process controls |

These gates are running at this checkpoint; both exact-source consumer jobs
have passed. The previous macOS attempt was cancelled before execution. The
new attempt has reached its compiler build, but that is not yet a host pass.
No W64 integration or compatibility-branch promotion is recorded here.

The native 84-cell matrix does not establish Wasm execution of every new wide
fixture. Full-interpreter integer64 operations, the complete W64 matrix,
wider addresses, native64 backends and consumer adoption remain separate work.
