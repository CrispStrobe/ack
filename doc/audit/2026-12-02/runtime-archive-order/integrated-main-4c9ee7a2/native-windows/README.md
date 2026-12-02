# Windows package audit: 4c9ee7a2

**Passed.** Exact source: `4c9ee7a2d19df66f12568a034bdc3f3c14e91806`, tree
`e27db8a8af3c55047fb039f924e5cc19737e8903`.
The ordinary [package run 46960853665](https://github.com/CrispStrobe/ack/actions/runs/46960853665)
and Windows job `143750491472` completed successfully. The downloaded artifact,
manifest and installer pass the independent byte/source audit; this does not
replace the separate C/C++ native-host qualification.

| Item | Verified identity |
| --- | --- |
| Workflow artifact | `15653806380`; 3,648,626 bytes; SHA-256 `005d5118d816bc0e8f6ca518e151ce05ea093786947ff502ae3ae0303badd23e` |
| Installer | 3,718,625 bytes; SHA-256 `6d7789874ddc7e4198b4037a6276de5880e8f1058d850a96ec10bc6d883be00a` |
| Wrapper | Exactly three entries, unique names, all CRCs and both checksum entries verified |
| Manifest | Exact revision, Git tree, source URL, version, commit time and Windows x86-64 host verified |
| PE machine | `0x8664`, matching the declared x86-64 host |

The [audit](windows-package-audit.json), [manifest](windows-manifest.json),
[checksums](windows-checksums.sha256), [artifact metadata](windows-artifact-metadata.json),
and raw [run](workflow-run.json)/[job](workflow-jobs.json) responses are retained.
The separate [provenance check](job-provenance.json) verifies run/head/job/step
and artifact bindings. The [source-validation job log excerpt](source-job-checkout.json)
independently identifies current main. The large Windows build-job log could
not be downloaded (`Transport closed`); its checkout-log inspection is not
claimed. The build's manifest revision/tree/time corroborate the independently
selected workflow source.

The prepared [verifier](verify-windows-package.py) has now been replayed against
the completed candidate artifact `15639434860`, whose
[fresh API metadata](candidate-artifact.json) binds it to run `46936223826`,
head `4824d11e`, and checkout `af50756e`. The
[controls](verifier-controls.json) retain the successful exact-source byte audit
and rejection of those same bytes when labeled as current main. These are
checker replays, not new Windows builds or installer executions.

To reproduce the completed audit with its downloaded artifact and retained
metadata:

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
