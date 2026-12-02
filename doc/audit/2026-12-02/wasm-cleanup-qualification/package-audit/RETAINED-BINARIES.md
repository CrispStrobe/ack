# Durable executable evidence for ACK source 8ae423cd

This supplements the completed package audit without changing its original
report or source identities. Both compact archives together retain the actual
program binaries, native fixture inputs, interpreter logs and qualification
receipts needed to repeat the recorded executable byte comparisons after the
original GitHub Actions artifact expires.

| Archive | Bytes | Contents |
| --- | ---: | --- |
| `retained-binaries.tar.xz` | 2,421,024 | All 4,840 audited artifact/log references at 4,824 distinct paths, plus 2,063 native fixture inputs |
| `raw-receipts.tar.xz` | 1,157,384 | 190 raw reports, fixture-input descriptions, manifests, build receipts and interpreter logs |

The binary archive contains 6,887 ordinary files plus `inventory.json`, with
127,487,139 bytes of file content before compression. Every original archive
path is preserved. Equal-content members are adjacent for effective compression;
no hardlinks, symlinks, omitted binaries or reconstructed executable bytes are
used. Each archive embeds its complete source-bound size/SHA-256 inventory.
All saved members have been read back and checked.

## Repeat the byte comparisons without Actions or a Git checkout

Place both archives beside `replay-retained-binaries.py`, then run:

```sh
python3 -B replay-retained-binaries.py --output retained-byte-replay.json
```

The replay first enforces the two exact compressed-archive hashes, then checks
every saved member against its inventory. It repeats 2,396 matrix hosted/native
comparisons, 74 public-compiler comparisons and 189 editor-download/native
comparisons, for 2,659 direct byte comparisons. It also checks the retained
native fixture input bytes against the original qualification records. The
completed local replay is saved in `retained-byte-replay.json`.

The detailed source fixture membership, independently stated expected output
literals, independently recomputed 9,132-entry Git source inventory and Occam
runtime-row checks remain in `audit.py` and `report.json`. The compact replay
does not relabel retained observations as a new compiler or target execution.

## Recreate the binary archive from the original artifact

```sh
python3 -B preserve-retained-binaries.py \
  --artifact /path/to/ack-wasm-8ae423cd.zip \
  --evidence-dir /path/to/package-audit \
  --output /path/to/output
```

This requires the existing passed audit and its two compressed artifact
inventories. It checks every input reference, preserves all native fixture
inputs, writes the archive, and reads every saved member back before reporting
success. The complete external `retained-binaries-inventory.json` duplicates
the inventory inside the archive and need not be separately stored.

## Hashes and boundary

- Binary archive SHA-256:
  `c0871b478730cf5596550723ba288b916c46a45c8fab2ca38a3fd2e826a2858d`.
- Raw-receipt archive SHA-256:
  `ec252df82d6374e55e2828c20c1ea7d1c648fae954b2a8df9d98a94733237093`.
- Source revision:
  `8ae423cd8371c491ec2c30a438981b75627638c7`.

These archives do not include the full Wasm compiler distribution or absent
native compiler executables. Repeating the complete distribution/file/payload
audit still requires that separately identified package. These durable archives
cover all program binaries and logs listed in the completed audit inventories;
the 184 unexecuted full-matrix cells per host remain explicitly unexecuted.
