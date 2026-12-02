python3 - <<'ACK_INTEL_DIAGNOSTICS_PY'
import gzip, hashlib, json, os
from pathlib import Path
root=Path(os.environ["RUNNER_TEMP"])/"ack-intel-make"
log=root/"commands.log"
script=root/"commands.sh"
if not log.is_file() or not script.is_file():
    raise SystemExit("Intel make diagnostic inputs are missing")
limit=16*1024*1024
prefix_bytes=1024*1024
tail_bytes=limit-prefix_bytes
size=log.stat().st_size
hasher=hashlib.sha256()
with log.open("rb") as handle:
    for block in iter(lambda: handle.read(1024*1024),b""):
        hasher.update(block)
with log.open("rb") as handle:
    if size <= limit:
        retained=handle.read()
        ranges=[{"offset":0,"bytes":size}]
    else:
        first=handle.read(prefix_bytes)
        handle.seek(size-tail_bytes)
        last=handle.read(tail_bytes)
        retained=first+last
        ranges=[{"offset":0,"bytes":len(first)},
                {"offset":size-len(last),"bytes":len(last)}]
compressed=gzip.compress(retained,mtime=0)
(root/"commands.log.gz").write_bytes(compressed)
metadata={
    "schema_version":1,
    "scope":"Command trace and stdout/stderr retained from the actual make step; this file alone is not qualification",
    "workflow_head":os.environ["GITHUB_SHA"],
    "run_id":os.environ["GITHUB_RUN_ID"],
    "run_attempt":os.environ["GITHUB_RUN_ATTEMPT"],
    "job":os.environ["GITHUB_JOB"],
    "expected_compiled_source":"4c9ee7a2d19df66f12568a034bdc3f3c14e91806",
    "command_script_sha256":hashlib.sha256(script.read_bytes()).hexdigest(),
    "raw_log_bytes":size,
    "raw_log_sha256":hasher.hexdigest(),
    "retained_log_bytes":len(retained),
    "retained_log_sha256":hashlib.sha256(retained).hexdigest(),
    "retained_ranges":ranges,
    "omitted_bytes":size-len(retained),
    "truncated":size>limit,
    "maximum_retained_bytes":limit,
    "compressed_bytes":len(compressed),
    "compressed_sha256":hashlib.sha256(compressed).hexdigest(),
    "truncation_note":"When truncated, decompressed bytes concatenate the declared prefix and tail ranges; omitted middle bytes are not retained",
}
(root/"metadata.json").write_text(json.dumps(metadata,indent=2)+"\n")
print(json.dumps({k:metadata[k] for k in ("raw_log_bytes","retained_log_bytes","omitted_bytes","truncated","compressed_bytes")}))
ACK_INTEL_DIAGNOSTICS_PY
