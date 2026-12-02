#!/usr/bin/env python3
import ast, difflib, hashlib, json, subprocess, textwrap
from pathlib import Path
import yaml

REPO=Path("/workspace/scratch/ea3c7b80cb78/ack")
OUT=Path("/workspace/scratch/ea3c7b80cb78/macos-intel-retry-preparation")
HEAD="6df1088d7a900462bd31a48e5c67f5a37b7d962b"
OLD_TREE="afaec9933a4232f516fcd7e1b1d600913d4cf152"
PATH=".github/workflows/ccpp.yml"
SOURCE="4c9ee7a2d19df66f12568a034bdc3f3c14e91806"
def require(ok,msg):
    if not ok: raise ValueError(msg)
def git(*args): return subprocess.check_output(["git",*args],cwd=REPO)
def digest(b): return hashlib.sha256(b).hexdigest()
old_bytes=git("show",HEAD+":"+PATH)
old=old_bytes.decode()
old_doc=yaml.load(old,Loader=yaml.BaseLoader)
job=old_doc["jobs"]["build-macos"]
make=next(s for s in job["steps"] if s.get("name")=="make")
commands=make["run"]
require(len(commands.splitlines())==17,"original command count")
prefix=r"""ack_log_dir="$RUNNER_TEMP/ack-intel-make"
mkdir -p "$ack_log_dir"
cat > "$ack_log_dir/commands.sh" <<'ACK_INTEL_ORIGINAL_COMMANDS'
"""
suffix=r"""ACK_INTEL_ORIGINAL_COMMANDS
set +e
bash -e -x "$ack_log_dir/commands.sh" 2>&1 | tee "$ack_log_dir/commands.log"
ack_capture_status=("@@{PIPESTATUS[@]}")
set -e
if [ "@@{ack_capture_status[0]}" -ne 0 ]; then
  exit "@@{ack_capture_status[0]}"
fi
exit "@@{ack_capture_status[1]}"
""".replace("@@","$")
wrapper=prefix+commands+suffix
collector=r"""import gzip, hashlib, json, os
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
"""
collector_shell="python3 - <<'ACK_INTEL_DIAGNOSTICS_PY'\n"+collector+"ACK_INTEL_DIAGNOSTICS_PY\n"
def indent(s): return "".join("        "+line+"\n" for line in s.splitlines())
make_start=old.index("    - name: make\n")
make_end=old.index("    - name: Preserve optimizer binary-output regression\n",make_start)
old_section=old[make_start:make_end]
require(textwrap.dedent(old_section.split("      run: |\n",1)[1])==commands,"raw original make body")
addition="""    - name: Compress bounded Intel make diagnostics
      if: always()
      run: |
"""+indent(collector_shell)+"""    - name: Preserve Intel make diagnostics
      if: always()
      uses: actions/upload-artifact@cf430e030ddbb5b0abf93d22962f4752f3646cd9 # v7.0.2
      with:
        name: ack-intel-make-diagnostics-@@{{ github.sha }}
        path: |
          @@{{ runner.temp }}/ack-intel-make/commands.sh
          @@{{ runner.temp }}/ack-intel-make/commands.log.gz
          @@{{ runner.temp }}/ack-intel-make/metadata.json
        if-no-files-found: error
        retention-days: 7
"""
addition=addition.replace("@@","$")
new=old[:make_start]+"    - name: make\n      run: |\n"+indent(wrapper)+addition+old[make_end:]
require(new.count("    timeout-minutes: 30\n")==1,"timeout replacement count")
new=new.replace("    timeout-minutes: 30\n","    timeout-minutes: 60\n",1)
new_doc=yaml.load(new,Loader=yaml.BaseLoader)
new_job=new_doc["jobs"]["build-macos"]
require({k:v for k,v in old_doc.items() if k!="jobs"}=={k:v for k,v in new_doc.items() if k!="jobs"},"top-level workflow changed")
require({k:v for k,v in job.items() if k not in ("steps","timeout-minutes")}=={k:v for k,v in new_job.items() if k not in ("steps","timeout-minutes")},"non-timeout job setting changed")
added={"Compress bounded Intel make diagnostics","Preserve Intel make diagnostics"}
kept=[s for s in new_job["steps"] if s.get("name") not in added]
require(len(kept)==len(job["steps"])==10,"original step count")
for before,after in zip(job["steps"],kept):
    if before.get("name")=="make":
        require({k:v for k,v in before.items() if k!="run"}=={k:v for k,v in after.items() if k!="run"},"make settings changed")
        recovered=after["run"].split("<<'ACK_INTEL_ORIGINAL_COMMANDS'\n",1)[1].split("ACK_INTEL_ORIGINAL_COMMANDS\n",1)[0]
        require(recovered==commands,"original commands changed")
    else: require(before==after,"original step changed: "+str(before.get("name",before.get("uses"))))
require(len(new_job["steps"])==12 and new_job["timeout-minutes"]=="60","new step/timeout shape")
OUT.mkdir(parents=True,exist_ok=True)
candidate=OUT/"tree"/PATH
candidate.parent.mkdir(parents=True,exist_ok=True)
candidate.write_bytes(new.encode())
(OUT/"make-wrapper.sh").write_text(wrapper)
(OUT/"original-make.sh").write_text(commands)
(OUT/"collector.py").write_text(collector)
(OUT/"collector-shell.sh").write_text(collector_shell)
(OUT/"changes.patch").write_text("".join(difflib.unified_diff(old.splitlines(True),new.splitlines(True),fromfile="a/"+PATH,tofile="b/"+PATH)))
ast.parse(collector)
for filename in ("make-wrapper.sh","collector-shell.sh"):
    subprocess.run(["bash","-n",str(OUT/filename)],check=True)
records={}
for row in git("ls-tree","-r","-z",HEAD).split(b"\0"):
    if not row: continue
    meta,name=row.split(b"\t",1)
    mode,kind,sha=meta.decode().split()
    records[name.decode()]=(mode,kind,sha)
def tree_hash(rows):
    root={}
    for name,(mode,kind,sha) in rows.items():
        node=root
        parts=name.split("/")
        for part in parts[:-1]: node=node.setdefault(part,{})
        node[parts[-1]]=(mode,sha)
    def rec(node):
        entries=[]
        for name,val in node.items():
            isdir=isinstance(val,dict)
            mode,sha=("40000",rec(val)) if isdir else val
            entries.append(((name+("/" if isdir else "")).encode(),mode.encode()+b" "+name.encode()+b"\0"+bytes.fromhex(sha)))
        payload=b"".join(data for _,data in sorted(entries))
        return hashlib.sha1(b"tree "+str(len(payload)).encode()+b"\0"+payload).hexdigest()
    return rec(root)
require(tree_hash(records)==OLD_TREE,"base tree reconstruction")
new_bytes=new.encode()
blob=hashlib.sha1(b"blob "+str(len(new_bytes)).encode()+b"\0"+new_bytes).hexdigest()
new_records=dict(records);new_records[PATH]=("100644","blob",blob)
report={
 "schemaVersion":1,"status":"prepared","baseCommit":HEAD,"baseTree":OLD_TREE,
 "expectedTree":tree_hash(new_records),"changedPaths":[PATH],"candidateBlob":blob,
 "candidateSha256":digest(new_bytes),"candidateBytes":len(new_bytes),
 "compiledSource":SOURCE,"compiledSourceTree":"e27db8a8af3c55047fb039f924e5cc19737e8903",
 "sourceGuardUnchanged":True,"runnerUnchanged":"macos-15-intel","triggersPermissionsConcurrencyUnchanged":True,
 "otherWorkflowBlobsUnchanged":{p:v[2] for p,v in records.items() if p.startswith(".github/workflows/") and p!=PATH},
 "jobTimeoutMinutes":{"before":30,"after":60},
 "authoredSteps":{"before":10,"after":12,"originalMacSteps":8,"allPriorStepsPreservedInOrder":True},
 "originalCommandCount":len(commands.splitlines()),"originalCommandSha256":digest(commands.encode()),
 "commandBlockPreservedVerbatim":True,"failureHandling":"Original block executes under bash -e -x; immediate PIPESTATUS capture propagates child failure first, otherwise tee failure",
 "diagnosticRetention":{"maximumUncompressedBytes":16*1024*1024,"largeLogPrefixBytes":1024*1024,"largeLogTailBytes":15*1024*1024,"explicitRangesAndOmittedBytes":True,"retentionDays":7},
 "syntaxChecks":{"yamlParsed":True,"wrapperBashN":True,"collectorShellBashN":True,"collectorPythonAst":True},
 "scope":"Prepared isolated retry only. This does not run the compiler or establish host qualification. Root must review, publish with the old branch head as a guard, and audit the actual terminal run and artifacts."
}
(OUT/"comparison.json").write_text(json.dumps(report,indent=2)+"\n")
(OUT/"README.md").write_text("# Prepared bounded Intel macOS retry\n\nThe first exact-source Intel run reached its configured 30-minute job limit. This candidate changes only the isolated branch's ccpp.yml: a 60-minute job bound and retained command diagnostics. All original Mac actions and all 17 make-block commands remain in order; the original command bytes are unchanged. The compiler checkout stays at 4c9ee7a2.\n\nThe original block runs under bash -e -x. Its stdout/stderr passes through tee; immediate PIPESTATUS capture propagates the command failure, or a tee failure when the commands succeeded. Two always steps compress and upload the actual command script, a bounded log and explicit byte-range metadata. Logs above 16 MiB retain the first 1 MiB and last 15 MiB; omitted bytes and hashes are explicit.\n\ncomparison.json records the reconstructed Git tree, exact blob, preserved settings and syntax checks. Peer execution controls are separate. No workflow was published or triggered by this preparation; no compiler or regression execution is claimed.\n")
print(json.dumps({k:report[k] for k in ("expectedTree","candidateBlob","candidateBytes","originalCommandSha256","authoredSteps","syntaxChecks")},indent=2))

