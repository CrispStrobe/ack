# Replaying the package-comparison controls

`replay-controls.py` preserves the procedure already used for the three saved
reports. It requires the separately audited original `7dffb798` package and an
ACK checkout containing `compare-packages.py` and `verify_artifact.py`.

```sh
python3 -B replay-controls.py \
  --repo /path/to/ack \
  --package /path/to/audited-original-package \
  --output /path/to/new-control-reports
```

The first control compares the original package with itself and must pass.
This verifies the comparator; it does **not** establish independent-build
repeatability.

The second control supplies the later `4824d11e` expected revision for the
original package and must reject its source identity.

The third control copies the package to a temporary directory, swaps the
first two complete members of `/ack/share/ack/linux386/libsys.a` (including
their original headers and padding), and updates both the decoded-payload
hash and the containing filesystem asset's manifest hash. The altered package
is internally consistent, but its complete archive bytes differ. Comparison
must reject that difference. No archive normalization is performed.

The temporary altered package is removed after the report is written. Its
temporary path remains in the report as a record of the control input.
The procedure does not build or execute a compiler. No additional replay was
performed when these instructions were saved.
