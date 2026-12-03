# Late i51/linker intake and current combined source

## Source preserved

PR #146 merged at **19:21:39 CET, 3 December 2026** into main
`81627adeed23d4f65bbe4de2fd6b3b76e74d815f`, tree
`a4eeff92ab1a3d05f9165fcd8ef46c8b660f7525`. Its head is
`557e48c6b54aa1a68a11000cbcfa16131c9e31fa`. The final ref guard caught this
after the DOS-aware source was published.

The twelve incoming files have no path conflicts with the reviewed SC01,
W64 or DOS repair. They were carried unchanged into both remote branches:

| Source | Commit | Tree | Parents |
| --- | --- | --- | --- |
| SC01 | `b41bc840e517ec1abeb1805c1c74e44492d357b4` | `2ef7a649f817b55fd67773350e97ce6fc2788961` | `0f35b2f2` + main `81627ade` |
| Combined W64/SC01 | `68ea90ee35ea307e9a7d95fd6a3e03864f769403` | `50332b29b07e97d3fb745a96b21e63cff1894ad8` | documentation `cfd1b0e9` + SC01 `b41bc840` |

Independent review verifies complete tree equality to each previous tree plus
exactly the twelve main entries. All 9,636 other prior SC01 entries and 9,670
other prior W64 entries remain intact. All fourteen SC01 non-Markdown paths
and sixteen W64-specific implementation/test/workflow paths retain their
reviewed bytes. The DOS helper and regression harness retain their qualified
hashes. No adaptation, rollback, forced ref update or additional source change
was introduced by these merges.

## New qualification boundary

#146 changes i51 code generation, startup, setjmp/longjmp, libc selection,
tests and the i51 `-O` overlay-linker path in `util/led/ovl.c`. Although the
paths are disjoint, the rebuilt native/compiler/Wasm payloads change. The
earlier full matrix and native Mac source comparison do not qualify this new
combined source by inheritance.

Predecessor `f6f3baeeab146d0cf7d6587c8a9a92fe667d0944`, tree
`219ec1698288f55493793a9c308686fe47238352`, has successful Linux, Wasm,
numerical and consumer push workflows. Only `doc/I51-PARITY.md` differs to
skip-CI head `557e48c6`. The intake retains workflow/job/step evidence and
artifact metadata for that predecessor; it does not claim a recovered
checkout-log receipt or independently audited #146 artifact. Its results
remain historical, as do the earlier `2bb`, `9a85` and `0f35` observations.

## Current CI and integration status

Normal push CI was requested on exact source `68ea90ee`:

- [Full Wasm, package/layout and target matrix](https://github.com/CrispStrobe/ack/actions/runs/47175844407)
- [Linux compiler](https://github.com/CrispStrobe/ack/actions/runs/47175844406)
- [Numerical/W64](https://github.com/CrispStrobe/ack/actions/runs/47175844409)
- [Both consumer modes](https://github.com/CrispStrobe/ack/actions/runs/47175844509)
- [Native Mac/Windows PR jobs](https://github.com/CrispStrobe/ack/actions/runs/47175863337)
- [PR numerical](https://github.com/CrispStrobe/ack/actions/runs/47175863934)
  and [PR consumers](https://github.com/CrispStrobe/ack/actions/runs/47175863368)

These were pending/queued at request; the duplicate PR Wasm workflow is
policy-skipped. No such state is a pass. Prospective PR merge
`d42044089a6b8bebc420cdc2eb4a7f6fe26cf385` has the same full tree as `68ea90ee`,
but this ref comparison does not establish an executed job checkout.

PR #134 remains open, #136 remains draft, and #127 remains its independently
scoped MINIX68K pilot. There is no #134/#136 integration or new compatibility
`default` alignment. Fetch current main/PR/branch heads before continuing,
verify actual job checkouts and fresh artifacts, and satisfy PLAN's relevant
gates before guarded integration. Do not relabel old reports as current ones.

The earlier [DOS control checkpoint](../dos86-integration/) retains the
reproduced capture failure, repair, 37 unit controls, seven live logical DOS
controls, 134 metadata controls and explicit 23-control package overlay.
The [2bb checkpoint](../pc86-integration/completed-2bb/) preserves the complete
hosted/layout audit, numerical results, Windows pass and zero-step Mac
cancellation. Each retains its exact source, tool, package and scope limits.
