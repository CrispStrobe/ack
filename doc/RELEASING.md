# Compiler packages and releases

The fork builds downloadable compiler packages separately from publishing a
versioned GitHub release. Ordinary pushes never create, move or force-push tags.
The inherited rolling `dev` release workflow has been retired.

## Build artifacts

| Trigger | Outputs | Qualification |
| --- | --- | --- |
| Ordinary push, or pull request from an external fork | Linux compiler archive, source manifest and checksums from C/C++ CI | Native build and its built-in tests, optimizer description tests |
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

After downloading all three files for one host into the same directory:

```sh
sha256sum --check ack-*.sha256
tar -xzf ack-*-linux-x86_64.tar.gz
export ACKDIR="$PWD/ack"
"$ACKDIR/bin/ack" -mlinux386 -ansi -o hello hello.c
```

On Windows, verify the installer hash with `Get-FileHash -Algorithm SHA256` before
running it. Keep the manifest alongside the installer.

Archives normalize timestamps and ownership, so packaging an unchanged staged
tree is repeatable. This is **not yet a claim of reproducible compiler builds**:
host toolchains, dependencies, generated paths and the target libraries must be
controlled and compared before making that claim. Checksums establish byte
identity; they are not an independent signature or proof of language conformance.

## Qualification boundaries

The Linux release job runs the native build tests, optimizer description checks,
bounded i386/m68k conversion, `printf`, and integer-library programs at two
optimization settings, four-platform integer-header compilation, native
sanitizer checks, C frontend and BASIC execution regressions, receipt-integrity tests, and the
eight original DOS/CP/M smoke compilations against the packaged staging tree.
The separate DOS/CP/M workflow also rebuilds the established consumer pin and
compiles the broader BASIC fixture suite with source-bound receipts.

DOS/CP/M compilation does not execute those programs. Historical guest receipts
remain tied to their recorded compiler and emulator revisions. A release note
must distinguish source acceptance, linking, fixture execution and broader
conformance. Browser-hosted compilers, WebAssembly output and new MCU ports are
planned separately and are not properties of these native host packages.
