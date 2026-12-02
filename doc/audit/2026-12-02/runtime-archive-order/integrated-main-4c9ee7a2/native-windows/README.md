# Windows package audit: current-main artifact pending

Expected current source: `4c9ee7a2d19df66f12568a034bdc3f3c14e91806`, tree
`e27db8a8af3c55047fb039f924e5cc19737e8903`.
The ordinary [package run 46960853665](https://github.com/CrispStrobe/ack/actions/runs/46960853665)
has a pending Windows job `143750491472`; no current-main package-byte pass is
claimed at this checkpoint.

The prepared [verifier](verify-windows-package.py) has now been replayed against
the completed candidate artifact `15639434860`, whose
[fresh API metadata](candidate-artifact.json) binds it to run `46936223826`,
head `4824d11e`, and checkout `af50756e`. The
[controls](verifier-controls.json) retain the successful exact-source byte audit
and rejection of those same bytes when labeled as current main. These are
checker replays, not new Windows builds or installer executions.

When the current package is available, retain its raw artifact/run/job metadata
and use these exact expected identities with the actual metadata file:

```sh
python3 -B verify-windows-package.py \
  --repo /path/to/ack --artifact /path/to/windows-artifact.zip \
  --metadata windows-artifact-metadata.json --output /path/to/main-windows-audit \
  --expected-head 4c9ee7a2d19df66f12568a034bdc3f3c14e91806 \
  --expected-checkout 4c9ee7a2d19df66f12568a034bdc3f3c14e91806 \
  --expected-tree e27db8a8af3c55047fb039f924e5cc19737e8903 \
  --run-id 46960853665 --job-id 143750491472 \
  --artifact-name ack-release-windows-4c9ee7a2d19df66f12568a034bdc3f3c14e91806
```

The audit verifies size/digest, three-file ZIP membership and CRCs, both checksum
entries, manifest identity and commit time, installer size/hash and x86-64 PE
machine. The independently supplied job ID must be verified against successful
job metadata separately. Building and hashing an installer does not establish
installation or installed Windows behavior.
