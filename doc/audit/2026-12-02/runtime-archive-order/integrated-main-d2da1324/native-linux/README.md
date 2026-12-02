# Prepared Linux audit; integrated-main qualification pending

Expected main source: `d2da1324bdf929dd35e86f4195ad20beeaf6c145`.
Expected Git tree: `31c00ba989fa2047a400f3ed568d51a9216e86bf`.

At 2026-12-02 18:46:54 UTC, GitHub reported **zero check runs and zero
Actions workflow runs** for this main revision. No main Linux package or
relocation audit has passed, and no main artifact identity is supplied here.

## Prepared verifier and preserved controls

`verify-linux-package.py` accepts an explicit identity JSON containing the
expected source/tree, run/job and both downloaded artifacts' names, IDs,
sizes and SHA-256 digests. These expectations must come from independently
fetched GitHub metadata. It retains the candidate verifier's package,
installation inventory, exact-source and relocation-receipt checks.

The helper was reconstructed after executor loss using the same deterministic
edits applied to the already remote candidate verifier, Git blob
`2cdf06f3e9f57dab6119f1ab47a531d75f3215b4` at documentation commit
`375f8f82a5ece54e9e7c48fc32730ecd3671a326`. The original candidate verifier and
its [completed audit](../../candidate-4824d11e/native-linux/linux-package-audit.json)
remain unchanged.

The **wrong-source rejection completed**: the candidate artifacts were
presented with the integrated-main expected revision. The helper verified
their supplied outer identities and rejected the absence of the
revision-specific main manifest. The retained control JSON and diagnostic
excerpt record that result. The full scratch traceback became inaccessible
when the executor disconnected.

The **positive known-candidate replay was not completed**. Starting that
command failed with `exec-server transport disconnected`; the environment
was then reported unavailable. Its prepared identity input is retained for
later replay. No positive replay result or main qualification is claimed.

## Replay

With both original candidate artifact ZIPs and the required Git commits:

```sh
python3 -B verify-linux-package.py \
  --repo /path/to/ack \
  --artifacts /path/to/downloaded-candidate-artifacts \
  --identity candidate-replay-identity.json \
  --output /path/to/candidate-replay
```

To reproduce the completed negative control, use
`wrong-source-control-identity.json` with the same candidate ZIPs and a
different output directory. Expect a nonzero exit because the archive lacks
the manifest named for `d2da1324`.

For the later main audit, supply a newly recorded identity JSON derived from
its actual workflow/artifact metadata. Never reuse the candidate's IDs or
hashes as main identities.

This helper audits retained CI observations; it performs no fresh compiler
or emulator execution. The relocation artifact does not retain its 32
compiled executables, so their binary hashes cannot be independently
rehashed here.

## Review limits before main qualification

The helper compares bytes with the supplied identity JSON; it does not fetch raw
GitHub API records or independently establish the recorded run/job/artifact ID
relationships. Retain and review those records and successful job outcomes
separately. A byte audit alone does not prove CI success.

The inherited Linux checksum loop does not require exactly the manifest and
tarball checksum entries, and the outer ZIP check does not require exact
three-file membership. Before treating a main replay as a complete checksum-file
and membership audit, add those explicit completeness checks and replay the
known candidate plus the wrong-source control. The supplied outer ZIP SHA-256
and nested tar/manifest checks still bind the bytes, but do not establish
checksum-file completeness. This does not change the completed candidate's
recorded hashes or claim a new main result.
