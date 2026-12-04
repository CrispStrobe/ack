# CI policy: critical by default, everything else on demand

All CrispStrobe repositories share one GitHub Actions runner pool, so a pull
request runs only what must hold before merge:

- **Every push and PR:** `C/C++ CI` → `build-linux` (build and tests).

Qualification runs on demand on a pull request, and always on `main`:

| Label | Workflow |
| --- | --- |
| `ci:full` | everything below, plus macOS/Windows builds and the 32-/64-bit host matrix in `Full EM exact64 values` for matching paths |
| `ci:compiler` | macOS/Windows compiler builds (`C/C++ CI`) |
| `ci:cuf64` | `cuf64 runtime` |
| `ci:wasm` | `Wasm hosted compiler` |
| `ci:brickwright` | `Brickwright DOS and CP/M compile matrix` |

Adding a label runs that workflow for the current head and for later pushes,
without restarting the others. `workflow_dispatch` runs any of them on any
branch.

**Batch merges to main.** Every push to `main` runs all workflows, and each
workflow keeps only the newest pending `main` run. Merge related PRs together
through one integration PR per area instead of one by one.

**Fold PRs.** Before opening a PR, check for an open PR in the same area and
push onto it. When folding, merge `main` into the integration branch, resolve
once, close the folded PRs with a comment naming the integration PR, and
cancel their queued runs.

**Push in batches.** Commit locally while iterating and push when the change
is ready for evidence; every push still costs runner time, even when a later
push cancels it.
