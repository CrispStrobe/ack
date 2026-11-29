# Compiler packages and releases

The fork builds downloadable compiler packages separately from publishing a
versioned GitHub release. Ordinary pushes never create, move or force-push tags.
The inherited rolling `dev` release workflow has been retired.

## Build artifacts

| Trigger | Outputs | Qualification |
| --- | --- | --- |
| Ordinary push, or pull request from an external fork | Linux compiler archive, source manifest and checksums from C/C++ CI | Native build, optimizer tests, decimal oracles in actual 32-bit and 64-bit Linux binaries, host failure checks, extracted-package qualification |
| Push to `main` or the compatibility branch `default` | Windows installer, source manifest and checksums | Windows build; target execution is a separate result |
| Pull request labelled `ci:compiler` or `ci:full` | macOS build and Windows installer artifacts | Opt-in host build checks; Linux push CI still runs for same-repository PRs |
| Manual C/C++ CI dispatch | All three host builds; Linux and Windows artifacts | No release is published |
| Manual compiler-packages dispatch | Linux and Windows packages, with the release qualification commands | No release is published, even when dispatched on a tag |
| Push of a new version tag | Linux and Windows packages, then a GitHub release after both jobs succeed | The exact tagged source is rebuilt and tested; the commit must already be reachable from `main` |

Workflow artifacts are temporary downloads subject to GitHub retention. Source
commits remain in Git. Versioned releases are the intended durable distribution
channel once a version has been selected and qualified.

The Windows build currently omits CP/M, as documented in `build.py`. Building a
host package does not qualify every installed language/platform combination.

## Selecting a release

1. Integrate the candidate on `main`, review `PLAN.md` and the audit findings, and
   require the Linux build, C runtime/frontend tests and DOS/CP/M compile matrix
   to pass for that exact commit. Review outstanding host and guest limitations.
2. Run the manual compiler-packages workflow as a rehearsal. Verify that the
   archives are useful from a clean installation directory and that their
   manifests identify the intended commit. Preserve any failures.
3. Select an unused version, for example `v0.1.0` or `v0.1.0-rc.1`. Create and push
   that tag at the reviewed commit. Tag creation is a deliberate maintainer
   action; none of the workflows invents a version or updates a tag.
4. The tag workflow checks its syntax and ancestry on `main`, rebuilds Linux and
   Windows, runs the Linux qualification commands, verifies the package checksums
   and source identities, and publishes the assets. A prerelease suffix marks the
   GitHub release as a prerelease.
5. Inspect the published assets and record the exact source, package and guest
   qualification links in the release notes. Never replace an existing release
   asset to repair a compiler defect; publish a new version.

The workflow deliberately grants `contents: write` only to the final publish job.
Build and test jobs use read access. It does not change repository protection
rules; maintainers should protect version tags against deletion and retargeting.
Existing release assets are not overwritten on a rerun.

## Contents and verification

`scripts/package-release.py` writes a compiler archive or installer plus a JSON
manifest and a `.sha256` file. The manifest records the full Git commit, Git tree,
source commit time, host label, version, artifact size and artifact SHA-256. It
refuses tracked modifications and unknown untracked source files. The Linux tar archive preserves executable
modes and embeds `ack/SOURCE.json`; the external manifest also hashes the archive.
The Linux archive also includes the upstream `Copyright` and a `SOURCE.txt`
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

On Windows, verify the installer hash with `Get-FileHash -Algorithm SHA256` before
running it. Keep the manifest alongside the installer.

Use installation paths without spaces, as required by the historical Windows
installer. `ACKDIR` names the installation root, including `bin`, `lib`, and
`share`. `TMPDIR` names an existing writable host directory; it does not change
target program behavior. See [temporary-file requirements](HOST-TEMPFILES.md)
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

## Extracted Linux package gate

After packaging a committed checkout, run:

```sh
python3 scripts/check-relocated-package.py --staging .obj/staging \
    --manifest .obj/release/ack-REVISION-linux-x86_64.manifest.json
```

Replace `REVISION` with the full package commit ID, or the selected version tag
when packaging with `--version`. This gate requires Python 3.12 or a Python
version with tar extraction filters, plus `qemu-i386` and `qemu-m68k`.

The checker verifies archive identity, extracts outside the source checkout,
copies the four language smoke sources, sets `ACKDIR` and a private `TMPDIR`,
and temporarily hides the original staging directory. At default optimization
and `-O6` it links 32 programs: C, Pascal, Modula-2, and BASIC on linux386,
linux68k, msdos86, and cpm. The 16 Linux programs must execute with exact expected
output; DOS/CP/M results remain link checks. Compiler and emulator processes are
bounded, including the compiler's descendant process group.

Before a successful receipt is written, the checker revalidates source identity,
package bytes, fixtures, runner executables, the extracted compiler installation,
and produced binaries. It restores the original staging directory on ordinary
failure or termination and records restoration explicitly. A forced host kill
can still interrupt cleanup. Failure logs and the extracted workspace are kept;
successful diagnostics and the machine-readable receipt are under
`.obj/package-check/` and are uploaded by CI.

This gate qualifies the named Linux-host route. It does not install the Windows
installer, qualify macOS relocation, or establish bit-for-bit reproducible
compiler builds. Those remain B3 follow-ups even when host build jobs pass.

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
conformance. Browser-hosted compilers, WebAssembly output and new MCU ports are
planned separately and are not properties of these native host packages.
