# Compiler packages and releases

The fork builds downloadable compiler packages separately from publishing a
versioned GitHub release. Ordinary pushes never create, move or force-push tags.
The inherited rolling `dev` release workflow has been retired.
Source pushes still produce compiler check artifacts. The full target
matrix and the source-addressed Wasm package are opt-in qualification
workflows and release dependencies.

## Build artifacts

| Trigger | Outputs | Qualification |
| --- | --- | --- |
| Ordinary push, or pull request from an external fork | Linux compiler archive, source manifest and checksums from C/C++ CI | Native build, optimizer tests, decimal oracles in actual 32-bit and 64-bit Linux binaries, host failure checks, extracted-package qualification |
| Pull request labelled `ci:compiler` or `ci:full` | macOS SDK for the runner architecture, relocation report and Windows installer | Opt-in checks. Same-repository branches also get Linux push CI. |
| Manual C/C++ CI dispatch | Linux, macOS and Windows artifacts | Tests the current checkout without publishing a release |
| Manual compiler-packages dispatch with `tag` empty or a push to `ci/release-rehearsal-*` | Full rehearsal including both macOS architectures, Wasm and the target matrix | No release is published |
| Manual compiler-packages dispatch with an existing release tag | Selected host or Wasm assets built from that tag | Replaces matching assets and updates `SHA256SUMS` on the existing release |
| Push of a new version tag | Versioned GitHub release after the required jobs succeed, and the macOS packages later | Rebuilds the tagged source, which must already be reachable from `main` |

A release does not wait for a Mac runner. The `upload` job adds the macOS
packages to the release when they are ready. If they fail, start the workflow
again with the tag.

**The message of the tagged commit must not contain `[skip ci]`.** GitHub then
starts no workflow for the tag. A pull request that was merged with such a
message has a parent with the same files: tag the head of the pull request.

The rehearsal branch prefix opts into the full build on **every push**.
Prefer a manual dispatch for a one-off check on `main`. Both routes stage the
same files as a version tag and leave the release unchanged. The reusable
Wasm job checks the exact commit selected by the caller. Only a standalone
Wasm tag has the form `brickwright-wasm-<full commit>`.

For a standalone Brickwright Wasm prerelease, dispatch the
[package workflow](../.github/workflows/brickwright-wasm-release.yml)
on `main` with `qualification_revision` empty. Supplying the commit
instead builds an artifact for review and skips publication. The
[archive check](../tests/wasm/brickwright-package.mjs) rejects test-only
runtime overrides. It compiles Eater C and Pascal at both optimization
levels, checks the ROMs against the same build's native SDK and runs
each through a cold boot and reset with Py65 1.2.0. The job also runs the
bundled Pascal replay helper for EM22 and EM44 in Node, Chromium and
native `em_int`. The checksummed `pascal-replay-browser.json` records
stepping, parameter reads, cancellation and restart. Before changing
the consumer pin, verify the release checksums and build receipt and
[compare the browser output](../plat/eater65c02/tests/README.md#test-a-code-package-in-chromium).

For an already published standalone EM runner pair, dispatch the
[release check](../.github/workflows/standalone-runner-check.yml) with the
full source revision and the `SHA256SUMS` digest from the build receipt.
One Linux job downloads the released archives, checks their identity and
runs the paired profile and fixed-clock probes in native Node and Chromium.
The job uploads the three JSON results as `standalone-runner-release-check`.

To qualify just the Win32 target runtime, dispatch the
[Win32 runtime check](../.github/workflows/win32-runtime-check.yml).
One Windows job installs a checksummed compiler SDK, recompiles four
target runtime objects and runs the PE32 fixtures with native Windows
execution. Its artifact contains the fixture log and clock and
file-removal image checksums.

The opt-in macOS job runs the [same archive and relocation checks](../scripts/qualify-macos-package.sh)
as the release builds. Download `ack-macos-<sha>` and
`ack-package-check-macos-<sha>` together. Check the host in the manifest
before using the archive. Run the [release workflow](../.github/workflows/release.yml)
on a branch with an empty tag to test both Intel and Apple Silicon.

The macOS build jobs install their dependencies through
[`setup-macos-build.sh`](../scripts/setup-macos-build.sh). Intel runners use
the Homebrew core snapshot selected by GitHub's runner-image build, with
API installation and automatic updates disabled. Setup fetches that exact
revision if the published image has removed the checkout. This keeps compatible
Intel bottles available instead of fetching newer formulae that require
source builds. The helper checks the snapshot revision before installation;
an unexpected image fails with a diagnostic so its dependencies can be
reviewed. Apple Silicon keeps Homebrew's formula API. The package lists and
the existing dynamic libconfig dependency are unchanged.

For a rehearsal, download `ack-staged-<sha>`, extract it and run
`sha256sum --strict --check SHA256SUMS` in its `files/` directory.
The inventory covers the packages, manifests, checksum sidecars and
`target-matrix.txt` from the full Linux job. It also covers
`RELEASE-NOTES.md`, rendered from the draft matching `ACK_VERSION`
in `util/ack/version.h`. Relative document links point to that build's
exact source revision. The draft stays unchanged in the repository.
A Mac job of the target
matrix workflow has a smaller matrix under the same filename. The native Windows checks
run separately and must also pass. See `missing.md` next to `files/`
for optional assets absent from this build.

The stage job uses `--release-notes` for both rehearsals and tag builds.
The publish job rechecks the notes against `SHA256SUMS` and uses the same
file as the release body, including the missing optional assets. It
does not append automatically generated notes. Backfills keep the
existing notes and their checksum unchanged.

Only a version tag push publishes the assembled files. A later upload
requires the existing release's checksum inventory. If the download
fails or contains malformed or duplicate entries, staging stops before
upload. The updated inventory retains entries for untouched files.

Workflow artifacts are temporary downloads subject to GitHub retention. Source
commits remain in Git. Versioned releases are the intended durable distribution
channel once a version has been selected and qualified.

Ordinary push CI currently runs the Linux job; macOS and Windows jobs require
the opt-in pull-request labels or manual dispatch in
[the native CI workflow](../.github/workflows/ccpp.yml). The Windows build
omits CP/M and the POSIX-dependent full EM interpreter/Algol bootstrap routes,
as documented in [build.py](../build.py). Building a host package does not
qualify every installed language/platform combination or execute an installer.

## Desktop delivery checkpoint

Observed for the documentation intake on **3 December 2026, 13:35 CET**,
based on main `a6f6d90ae9cdfe495a9ea0954c16dcc2b5c7ffc2`. This is a
source-bound inventory; later publication must check fresh source and assets.

| Product/evidence | Available artifact or run | What remains unqualified |
| --- | --- | --- |
| Linux x86_64 compiler on current main | [C/C++ run 47097696636](https://github.com/CrispStrobe/ack/actions/runs/47097696636) passed the Linux build and extracted-package gate; [compiler artifact 15714734096](https://github.com/CrispStrobe/ack/actions/runs/47097696636/artifacts/15714734096) is a CI download. | A durable native SDK/standalone full-runner release and all six desktop cells do not follow from this Linux archive. |
| Windows x64 compiler candidate | [Run 47083266619](https://github.com/CrispStrobe/ack/actions/runs/47083266619) contains a successful Windows build and [installer artifact 15711296274](https://github.com/CrispStrobe/ack/actions/runs/47083266619/artifacts/15711296274), recorded for merge checkout `2a5f85f098a11ecf58b6dc60974c54d637fb63b1` associated with open #134. | The aggregate run failed/cancelled through its macOS leg before runner assignment. The Windows artifact is candidate build evidence, not current-main installation, native full-interpreter execution or a versioned release. |
| Intel macOS host | [Prior successful Intel run 46987421479](https://github.com/CrispStrobe/ack/actions/runs/46987421479), retained in [the delivery record](WASM-DELIVERY-2026-12-02.md), qualifies its own source/build scope. | Current-source SDK relocation, signed publication and native Apple Silicon qualification need independent evidence. |
| Published Wasm compiler/full EM44 runner | [Release `brickwright-wasm-4dd50ab9…`](https://github.com/CrispStrobe/ack/releases/tag/brickwright-wasm-4dd50ab9ad4d7674fbc9211ce984bfaf31220c38), published 3 December 2026, contains the ZIP, manifest, build receipt and checksums; [publication run 47097110228](https://github.com/CrispStrobe/ack/actions/runs/47097110228) retains its own workflow scope. | This release precedes #135's automated publication-stage external-EM check. Its release note records additional Node EM qualification; a new release must run the current gate on its own bytes. It is not a native desktop SDK or evidence for every browser consumer. |

The [release inventory](https://github.com/CrispStrobe/ack/releases) at this
checkpoint contains source-addressed Wasm prereleases, not a durable versioned
native SDK/runner family. Prior `4c9ee7a2` Wasm receipts stay historical; newer
packages do not inherit their qualification. Temporary artifacts may expire,
so preserve source/asset/runner hashes and raw results in the qualification
record before relying on them for a release.

The later source reconciliation at `bb0d1663` includes native/Wasm EM22,
native pc86, instruction budgeting and i51 updates. The inventory above
retains its 13:35 CET source and publication identities; this reconciliation
does not re-audit later release assets or transfer those results to newer code.

## Planned desktop release qualification

This is the delivery work for SC04/SC05/SC07/SC08 and EM01/EM05 in the
[canonical milestone](SHARED-TOOLCHAIN-ROADMAP.md#integrated-em44-and-desktop-delivery).
It does not change current workflow behavior or claim packages exist. ACK
release maintainers own compiler SDK/full runner assets; Cowgol/CrispBASIC
maintainers own their consumer SDK/application bundles and pinned adoption.
Each product may first release a smaller, accurately labelled passing subset.

| Host cell | Required native build/run and package evidence |
| --- | --- |
| Linux x86_64 | Reuse current compiler relocation checks, add the separately packaged full runner and consumer application, declare minimum host ABI/library closure, and execute after extraction on a clean supported host. |
| Linux AArch64 | Actual AArch64 compiler and full-runner builds, named application execution, dependency/relocation tests and architecture-specific assets; cross-building or emulation alone has its own narrower label. |
| macOS x86_64 | Current-source Intel SDK/runner/application execution, minimum OS/runtime contract, relocation and signed/notarized package verification. |
| macOS ARM64 | Prioritize native Apple Silicon portability, compile/run and fresh extracted-package gates, then signed/notarized assets. Any universal archive must verify both architecture slices separately. |
| Windows x64 | Port full-interpreter host services, build the SDK/runner, actually install/launch/uninstall on clean Windows, exercise process cancellation and temporary-file behavior, and verify signed final assets. |
| Windows ARM64 | Separate native ARM64 port/build, ABI/dependency closure, installation/launch and signed artifacts; x64 emulation does not qualify the native ARM64 cell. |

- [ ] **Compiler SDK:** include the driver, every declared stage, matching
  startup/headers/libraries, the external-EM wrapper/fixtures where supported,
  notices and a machine-readable compatibility manifest. From an extracted
  installation, compile/link language smoke tests and external EM, then run
  every advertised runner/profile fixture. List unsupported targets rather
  than installing misleading descriptors or assuming all hosts have POSIX.
- [ ] **Full runner:** publish an independently usable native `em_int` runner
  and matching Wasm runner assets from one versioned semantic core. Record
  accepted image/model/runtime/API versions, limits and host service adapters.
  Run an existing ACK-language application and each initial external consumer,
  including console, arguments/files, nonzero status, traps, capacity, timeout,
  cancellation and restart. Preserve legacy EM22/24/44 support where advertised;
  the public external/Wasm contract now accepts EM22/EM44; EM24 public
  ingress retains its separate qualification gate.
- [ ] **Applications:** package at least one named Cowgol 8/16/32-bit and one
  compact checked32 CrispBASIC application with the precise EM image/runtime
  dependency or selected native executable. Reproduce the build from the
  consumer and supplier pins, compare independent expected output/status and
  launch from a clean installation. Application Wasm, a Wasm-hosted compiler
  and an EM image running through Wasm have separate product labels.
- [ ] **Relocation and dependency closure:** hide the original staging/source
  tree; extract/install in another root and test writable private temporary
  directories, spaces/non-ASCII paths, read-only installation, missing libraries,
  wrong architecture, offline launch and cleanup. Unsupported path cases must
  fail clearly until repaired; the present Windows no-spaces restriction is
  not silently declared solved. Inventory host dynamic libraries, bootstrap
  tools, runtime providers and all shipped assets separately.
- [ ] **Production dependencies:** qualify MIT/BSD/Apache normal production
  components and scope replacements for nonmatching defaults with semantic,
  output and package tests. GNU/copyleft build or SDK/reference paths remain
  explicit optional alternatives after replacement; the present GNU-dependent
  build is not already compliant. Preserve notices and reference provenance.
- [ ] **Publication:** use immutable version/source tags and complete artifact
  manifests. Stage and verify all assets before publication; on failed build,
  interrupted upload, missing asset or hash mismatch, retain the previous valid
  release and diagnostic evidence. CI retention links are not the durable API.
  Supplier and consumer releases bind one another by exact source and hashes.
- [ ] **Signing and verification:** implement documented release signatures/
  attestations and verify a deliberately modified asset fails. For macOS,
  qualify Developer ID signing/notarization and verification on clean supported
  Intel/Apple Silicon machines, including any required stapled ticket. For
  Windows, qualify Authenticode verification and actual signed installation/
  launch on each supported architecture. For Linux, publish verified signed
  manifest/checksums and record the clean-host dependency/minimum-ABI check.
  Availability of keys or successful unsigned CI is not evidence this is done.
- [ ] **Reproducibility:** retain two independent source-bound rebuilds for
  each claimed reproducible route, including tool/provider content and ordered
  archives. Compare unsigned payloads and explain signature/notarization time
  metadata separately; hash the final signed distributable as actually shipped.
  SDK, runner and application receipts each retain their own pass/fail scope.

**Done when:** a user can fetch a durable named SDK/runner/application,
verify it and run its documented example after installation on each advertised
host with no hidden build-tree dependency. Negative controls detect substituted
providers/assets, missing services, stale source maps, invalid images, resource
limits and wrong output. Native64 emitted Linux/macOS/Windows executables remain
separate EM06/W64-3 ABI deliverables; a portable EM runner can ship before them.

The [W5–W9 desktop-native gates](WIDE-MODEL-TASKS.md#native64-desktop-implementation-slices-open-unless-cited-as-qualified)
explicitly separate hosted compiler SDK, full EM runner, ACK-generated console
program, graphical application and signed distribution. A platform-tools-
linked Mach-O64 or PE32+ console can be an accurately labeled first result;
it does not establish an owned object writer, SDL/foreign-library integration
or notarized/Authenticode packaging. Qualify Intel and Apple Silicon
separately. An unassigned/cancelled runner is missing evidence, not a PASS,
and does not block unrelated implementation on an available host.

## Selecting a release

The historical source `a10a60854d286d69be0cd4cef9a474de8de422db` completed
its [rehearsal audit](audit/2026-12-13/release-rehearsal-a10a6085-complete.json),
including all required and optional packages. It predates signed remainder
#352 and the ELF32 and AVR converter corrections #353 and #355. Preserve
its fixed branch and receipts. The corrected `0.1.0-rc.1` candidate is
`31da8062daf7d07aa9103a64e17cd454a1e29b34`, tree
`a3f08e80ffbb4338e3264e9857b6d23274a2ac5b`, on fixed branch
`ci/release-rehearsal-rc1-31da8062`. It includes those changes and updated
release notes. Its [full push CI](https://github.com/CrispStrobe/ack/actions/runs/49128190319)
passed all 124 steps; its [package rehearsal](https://github.com/CrispStrobe/ack/actions/runs/49128376124)
and [complete downloaded audit](audit/2026-12-13/release-rehearsal-31da8062-complete.json)
passed. All 19 staged payloads, four native packages, both Wasm archives,
three target receipts and 48 original relocated executions are verified.
The [integration record](audit/2026-12-13/release-candidate-31da8062.json)
confirms the exact merge tree and candidate ancestry on `main`.
The [historical checkpoint and follow-up](audit/2026-12-13/release-publication-a10a6085.md)
records the exact original provenance. The
[corrected publication handoff](audit/2026-12-13/release-publication-31da8062.md)
records the completed rehearsal, replay instructions and remaining tag-creation
capability blocker. Maintainer authorization is already present. No version
tag or corrected SDK release has been published; the tag workflow's rebuilt
downloads will need independent verification.

1. Integrate the candidate on `main`, review `PLAN.md` and the audit findings, and
   require the Linux build, C runtime/frontend tests and DOS/CP/M compile matrix
   to pass for that exact commit. Review outstanding host and guest limitations.
2. Run the compiler-packages workflow at the selected revision, using a fixed
   `ci/release-rehearsal-*` branch or an explicitly selected manual-dispatch ref
   with `tag` empty. Verify that the archives are useful from a clean installation
   directory and that their manifests identify the intended commit. Preserve any
   failures and keep the selected branch fixed while auditing its packages.
3. Select an unused version, for example `v0.1.0` or `v0.1.0-rc.1`. Set
   `ACK_VERSION` in `util/ack/version.h` to it (without the `v`) and add its
   entry to `CHANGELOG.md` on `main`; the tag workflow refuses a tag that does
   not match `ack --version`. Create and push that tag at the reviewed commit. Tag creation is a deliberate maintainer
   action; none of the workflows invents a version or updates a tag.
4. The tag workflow checks the version and ancestry on `main`. Publication
   requires source validation, Linux and Windows packages and the required
   target checks. Both macOS packages, macOS targets and Wasm are optional.
   The release body lists missing assets. A prerelease suffix marks the
   GitHub release as a prerelease.
5. Check the published assets and record source, package and target results.
   To add missing assets, dispatch from `main` with the existing release tag
   and only the missing platforms. The upload uses `--clobber` for selected
   names and updates the combined `SHA256SUMS`. Publish a new version for
   compiler changes.

The publish and backfill jobs can write release assets. The Wasm workflow
also needs write permission at the caller for its separate publication path.
The package build and verification steps use read access.

## Contents and verification

`scripts/package-release.py` writes a compiler archive or installer plus a JSON
manifest and a `.sha256` file. The manifest records the full Git commit, Git tree,
source commit time, host label, version, artifact size and artifact SHA-256. It
refuses tracked modifications and unknown untracked source files. Linux and macOS archives preserve executable
modes and embed `ack/SOURCE.json`. The external manifest hashes the archive.
Each archive includes the upstream `Copyright` and a `SOURCE.txt`
pointer to the exact revision under `share/doc/ack`. Existing generated notice
paths are replaced during packaging so the archive has one authoritative copy.
The packaging command rechecks clean source identity before writing its manifest.

After downloading all three files for one host into the same directory:

```sh
sha256sum --check ack-*.sha256
tar -xzf ack-*-linux-x86_64.tar.gz
export ACKDIR="$PWD/ack"
mkdir -p "$PWD/ack-tmp"
export TMPDIR="$PWD/ack-tmp"
"$ACKDIR/bin/ack" -mlinux386 -ansi -o hello hello.c
```

For each native package, the offline verifier checks the three downloaded
files against an explicitly selected source revision and host. Obtain the
expected full Git commit from the trusted release record, and use the actual
manifest filename (the version can be a tag or a commit).

```sh
python3 scripts/verify-native-package.py --manifest ack-VERSION-linux-x86_64.manifest.json \
    --revision FULL_GIT_COMMIT --host linux-x86_64
```

Use the manifest and host label for your package. Both macOS archives
use the same verification procedure as Linux. You can verify a downloaded
archive on another operating system before copying it to the target host.

| Package | Host label | Payload |
| --- | --- | --- |
| Linux x86-64 | `linux-x86_64` | `.tar.gz` |
| Intel macOS | `darwin-x86_64` | `.tar.gz` |
| Apple Silicon macOS | `darwin-arm64` | `.tar.gz` |
| Windows x64 | `windows-x86_64` | `-setup.exe` |

The checker verifies the two-entry checksum inventory, filename, size,
digest, Git revision and host. For tar archives it also reads the embedded
`ack/SOURCE.json` without extracting the archive. A missing, duplicate or
inconsistent source record fails the check. Keep the manifest and checksums
alongside the package. The checks establish byte identity. Signature
verification and execution on the intended host require separate evidence.

Synthetic positive and negative controls run without building the compiler:
`python3 -B scripts/test-verify-native-package.py`. Native CI additionally
checks its actual Linux archive and Windows installer when those jobs run.
The extracted-package execution gate below remains independent.

Use installation paths without spaces, as required by the historical Windows
installer. `ACKDIR` names the installation root, including `bin`, `lib`, and
`share`. On Windows, use forward slashes in `ACKDIR` with v0.1.0-rc.2, for
example `C:/ack`. `TMPDIR` names an existing writable host directory and
affects host temporary files. See [temporary-file requirements](HOST-TEMPFILES.md)
for environment precedence and diagnostics. Linux packages still require their
host runtime dependencies (including the system C runtime and libconfig); they
are not statically self-contained bundles.

ACK retains an ordinary object file in its working directory before linking.
Use a dedicated working directory when compiling examples if the source checkout
must remain clean. Qualification helpers keep these objects in their own output
directories; the runtime and packaging guards reject unexpected checkout files.

Archives normalize timestamps and ownership, so packaging an unchanged staged
tree is repeatable. This is **not yet a claim of reproducible compiler builds**:
host toolchains, dependencies, generated paths and the target libraries must be
controlled and compared before making that claim. Checksums establish byte
identity; they are not an independent signature or proof of language conformance.

## Linux runtime requirements

The Linux release builder and the full C/C++ SDK builder both use
`ubuntu-24.04`. Their packaging command passes `--linux-release-baseline`,
which rejects actual ELF requirements above `GLIBC_2.34` or a libconfig
SONAME other than `libconfig.so.9`. This preserves the requirements measured
in the qualified Linux SDKs; it does not promise that every system with
those libraries can run every compiler target. Custom packages can omit
the policy flag and retain their actual requirements in the manifest.

The integrated rehearsal at `3371f474` used `ubuntu-latest` for its release
builder. Although its workflow and checksums passed, that Linux SDK needs
`libconfig.so.11` and its full EM runners need `GLIBC_2.42`. Its notes still
named `libconfig.so.9`. That rehearsal cannot qualify the 0.1 release
baseline; repeat it with the corrected builder before tagging.

After verifying and extracting a trusted Linux x86-64 SDK, run
`"$ACKDIR/bin/ack-check-runtime"` with Python 3 on the path. It asks the
system dynamic loader to resolve the shared libraries of each packaged
host program. It also checks for missing tools and lost execute permissions.
Each tool's bytes must match its recorded SHA-256, including static tools
that have no shared libraries to resolve.
The command uses its own installation directory and works from any directory.
It does not compile a program or run a target executable.

For example, in the [Linux SDK from 4d88aa4a](https://github.com/CrispStrobe/ack/actions/runs/49007209394/artifacts/16632842122),
all 104 ELF tools used `libc.so.6`. Ten EGO helpers also used
`libconfig.so.9`. With that library missing, the driver printed its
version and a C program ran at `-O1`, but compilation failed at `-O2` and
`-O6`. Installing the matching runtime fixes those optimizer stages. Check
the exact library name for the SDK you downloaded.

New Linux archives record `linuxRuntime` in the manifest and in
`ack/SOURCE.json`. It lists the native ELF tools and their SHA-256 digests
under `bin` and `lib/ack`,
the dynamic loader, direct dependencies grouped by library, static tools
and the highest required numeric glibc symbol version. Guest programs in
`share/ack/examples` are excluded. The symbol version is a lower bound
for those binaries. It does not establish compatibility with every Linux
distribution or account for libraries loaded later by an application.

Packaging and relocation use GNU `readelf` from binutils. The relocation
test rebuilds the inventory from the extracted files, compares both
manifests and runs the installed checker with staging hidden. See
`linux-runtime.json` in the qualification diagnostics. The separate
offline identity verifier still accepts older SDKs and runs no package code.

## Extracted Linux and macOS packages

After packaging a committed checkout, run the checker on the corresponding host.

```sh
python3 scripts/check-relocated-package.py --staging .obj/staging \
    --manifest .obj/release/ack-REVISION-linux-x86_64.manifest.json
```

Replace `REVISION` with the full package commit ID, or the selected version tag
when packaging with `--version`. For macOS use the corresponding host label
in the manifest filename. The checker requires Python with tar extraction
filters. Linux also needs `qemu-i386` and `qemu-m68k`. macOS uses `lipo`
from the developer tools and the interpreter inside the archive.

The checker matches the host OS and architecture to the manifest, verifies
the archive, extracts it outside the checkout and hides the original staging
directory. With `ACKDIR` pointing at the extracted installation and a private
`TMPDIR`, it runs `bin/ack --version` and compares stdout with
[`ACK_VERSION`](../util/ack/version.h). A release tag must also match that
version. A snapshot's filename can contain its commit ID instead. On macOS,
`lipo -verify_arch` checks that the driver contains the requested architecture.

The checker compiles C, Pascal, Modula-2 and BASIC at the default optimization
level and at `-O6`. Executions must return zero and print `ACK smoke ok` with a
trailing newline and empty stderr.

| Host | Links | Output-checked executions |
| --- | ---: | --- |
| Linux x86-64 | 32 | 16 under QEMU on linux386 and linux68k. DOS and CP/M are link checks only. |
| Each macOS architecture | 16 | 16 with the packaged EM22 and EM44 interpreter |

Before a successful receipt is written, the checker revalidates source identity,
package bytes, fixtures, runner executables, the extracted compiler installation,
and produced binaries. It restores the original staging directory on ordinary
failure or termination and records restoration explicitly. A forced host kill
can still interrupt cleanup. Failure logs and the extracted workspace are kept;
successful diagnostics and the machine-readable receipt are under
`.obj/package-check/` and are uploaded by CI.

The receipt records the driver's SHA-256 digest, version and host. On macOS
the release workflow uploads the diagnostics per architecture, separately
from the distributable assets. A skipped or failed macOS job leaves that
architecture unqualified. Windows installation and reproducible compiler
builds require separate checks.

## Qualification boundaries

The Linux release job runs the native build tests, optimizer description checks,
bounded i386/m68k conversion, `printf`, and integer-library programs at two
optimization settings, four-platform integer-header compilation, native
sanitizer checks, exact decimal oracles and shared EM allocation-failure controls,
err/warn output/status checks, host
temporary-file failure controls, C/Pascal/BASIC frontend regressions, receipt-integrity tests, and the
eight original DOS/CP/M smoke compilations against the packaged staging tree.
The separate DOS/CP/M workflow also rebuilds the established consumer pin and
compiles the broader BASIC fixture suite with source-bound receipts.
The Linux package must also pass the extracted-package gate above.

DOS/CP/M compilation does not execute those programs. Historical guest receipts
remain tied to their recorded compiler and emulator revisions. A release note
must distinguish source acceptance, linking, fixture execution and broader
conformance. The separately published browser-hosted compiler/full EM44
runner is not a property of these native host packages. Direct WebAssembly
application output, new MCU targets and modern native64 OS/ABI ports retain
their own planned implementation and execution gates.
