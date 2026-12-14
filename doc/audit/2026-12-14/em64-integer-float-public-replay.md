# Verifying the original CIF/CUF Wasm evidence

Use Python 3.11 or newer from an ACK checkout containing both [PR #365](https://github.com/CrispStrobe/ack/pull/365) Git objects.
The reviewed head is `43dbe8b8d5b81f66382e52811fa1d7e5b69a3aab`.
The synthetic checkout is `f1a7d07435c1abfa18c730cc4af2aa39047f47c4`.
Both have tree `8234011b8c78cc3270e6def467912de85f922091`. The verifier reconstructs the inventory from Git and checks the checkout parent.

Use a separate working directory for each run. Save the original GitHub Actions artifact
`ack-wasm-targets-f1a7d07435c1abfa18c730cc4af2aa39047f47c4` as `public.zip`. Keep the ZIP private because it contains interpreter dumps. Save the following object as `metadata.json` in the same directory.

| Key | Value from the same PR workflow run |
| --- | --- |
| `runId` | Integer ID of the Wasm hosted compiler run |
| `job` | The complete `multi-language-cpm` object from `jobs[]`, including `id`, `name`, `run_id`, `conclusion` and `steps` |
| `artifact` | The complete matching item from `artifacts[]`, including `id`, `name`, `digest`, `size_in_bytes` and `workflow_run` |

The job and artifact lists come from `GET /repos/CrispStrobe/ack/actions/runs/{run_id}/jobs` and `GET /repos/CrispStrobe/ack/actions/runs/{run_id}/artifacts`.
The PR started [run 49177363062](https://github.com/CrispStrobe/ack/actions/runs/49177363062) and [run 49177363483](https://github.com/CrispStrobe/ack/actions/runs/49177363483).
Use the job and artifact from the same run even when both builds have the same artifact name.

From the repository root, set `work` to that directory and run

```sh
audit=doc/audit/2026-12-14
python3 -B "$audit/verify-em64-integer-float-public.py" "$work" \
  --native-receipt "$audit/em64-integer-float-native.json"
```

The optional `--native-receipt` compares both native profiles' common hashes with the public job. The verifier imports the adjacent native verifier for the exact rational oracle, source inventory and file checks. It reuses the previous day's CIU verifier to check every returned core against its input image and expected ignore mask. It also checks the original ZIP digest and size, both distributed package names, package contents, the 13 exact64 step results, the harness inputs and every per-engine observation. The wider job conclusion is recorded separately.

A passing audit writes `em64-integer-float-public.json` and `em64-integer-float-public-ledger.json.gz` under `$work`. The ledger preserves file hashes, runtime contracts, numeric result checks and digests of per-engine outputs. It omits core bodies, raw message bytes and download links. Revalidation of those bodies requires the original ZIP. The verifier reads the ZIP directly and leaves it in place.
