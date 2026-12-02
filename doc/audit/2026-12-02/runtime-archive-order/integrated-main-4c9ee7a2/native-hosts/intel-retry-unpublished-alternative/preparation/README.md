# Prepared bounded Intel macOS retry

The first exact-source Intel run reached its configured 30-minute job limit. This candidate changes only the isolated branch's ccpp.yml: a 60-minute job bound and retained command diagnostics. All original Mac actions and all 17 make-block commands remain in order; the original command bytes are unchanged. The compiler checkout stays at 4c9ee7a2.

The original block runs under bash -e -x. Its stdout/stderr passes through tee; immediate PIPESTATUS capture propagates the command failure, or a tee failure when the commands succeeded. Two always steps compress and upload the actual command script, a bounded log and explicit byte-range metadata. Logs above 16 MiB retain the first 1 MiB and last 15 MiB; omitted bytes and hashes are explicit.

comparison.json records the reconstructed Git tree, exact blob, preserved settings and syntax checks. Peer execution controls are separate. No workflow was published or triggered by this preparation; no compiler or regression execution is claimed.
