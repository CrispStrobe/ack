# Occam retained-evidence qualification

Fresh tests at clean harness `9e5757b102d50f51486dd029d709ad6ee41717ec` use the unchanged, independently downloaded and hash-verified native compiler package from `8ae423cd`. Each of EM22, EM24 and EM44 passes 44 observations (42 compiler calls, 30 target executions), standalone byte replay and 13 deliberate corruption-control groups. Source inventory hashes were compared with pinned Git blobs; compiler stage hashes match the verified extracted package.

Each model archive retains the full output directory, including input source snapshots, executable bytes, actual diagnostics and the two exact four-byte file outputs. The original EM22 baseline receipt and preceding command-binding false-acceptance log preserve the pre-repair boundary. The original baseline lacks the new retained-evidence format; the partial verifier accepted contradictory same-name process paths, which the final controls reject.

To replay, extract a model archive into a scratch directory, then run `python3 scripts/occam_runtime_evidence.py --output /path/to/em22 --source-root /path/to/checkout` and `python3 tests/occam/retained-evidence.py --output /path/to/em22` from a checkout at the qualified harness revision. Substitute each model explicitly. Original recorded process locations need not exist. Replays inspect retained bytes and are not new compiler/target executions.

Hosted CI, native Linux target execution, JavaScript host receipts and physical hardware remain outside this local result. Terminal and descriptor observations retain their boolean limitations. Evidence branches are archival and are not integration candidates.
