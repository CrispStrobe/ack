"""Project declared default C layouts from ACK's existing driver descriptors.

This is a bounded metadata adapter, not another compiler driver.  The native
driver remains responsible for flags, stage selection and linking.  Recognize
only the maintained default C argument template and its current size syntax;
fail when either changes instead of guessing at a new ABI.

Sizes describe storage declarations.  They do not establish arithmetic,
floating format, calling convention, runtime support or execution evidence.
``longLong: None`` means the default driver does not explicitly select a
long-long layout; it does not describe the frontend's complete type support.
"""

import hashlib
from pathlib import Path
import re


def maintained_platforms(root, catalog):
    """Require one Wasm capability or an explicit native-only reason per platform."""
    targets = catalog["targets"]
    native_only = catalog.get("nativeOnlyTargets", {})
    if not isinstance(native_only, dict) or any(
        not isinstance(reason, str) or not reason.strip() for reason in native_only.values()
    ):
        raise ValueError("native-only platforms require a reason")
    overlap = set(targets) & set(native_only)
    if overlap:
        raise ValueError("Wasm and native-only declarations overlap: " + repr(sorted(overlap)))
    maintained = {p.parent.name for p in (root / "plat").glob("*/build.py")}
    missing = (set(targets) | set(native_only)) ^ maintained
    if missing:
        raise ValueError("Wasm catalog must account for every maintained platform: " + repr(sorted(missing)))
    return maintained


ARCHITECTURES = frozenset((
    "em22", "em24", "em44", "i386", "i51", "i80", "i86", "m68020",
    "m68k2", "m68k4", "mips", "mos6500", "pdp", "powerpc", "vc4", "z80",
))
TYPE_BYTES = {
    "pointer": (2, 4), "short": (2,), "int": (2, 4), "long": (4,), "longLong": (8,),
    "float": (4,), "double": (4, 8), "longDouble": (4, 8),
}
TYPE_VARIABLES = {
    "pointer": ("p", "pa"), "short": ("s", "sa"), "int": ("w", "wa"), "long": ("l", "la"),
    "float": ("f", "fa"), "double": ("d", "da"),
    "longDouble": ("x", "xa"),
}
FRONTEND_ARGS = (
    "-Vw{w}.{wa}i{w}.{wa}p{p}.{pa}f{f}.{fa}s{s}.{sa}l{l}.{la}"
    "d{d}.{da}x{x}.{xa} {CC_ALIGN?} {CEM_PLAT_F?} {CEM_F?} {LFLAG?} < >"
)
FRONTEND_MAPFLAGS = (
    "mapflag -M* CEM_F={CEM_F?} -M*",
    "mapflag -L CEM_F={CEM_F?} -L",
    "mapflag -A CEM_F={CEM_F?} -A",
    "mapflag -NL LFLAG=",
    "mapflag -KR CEM_F={CEM_F?} -R",
    "mapflag -w CEM_F={CEM_F?} -w",
    "mapflag -wa CEM_F={CEM_F?} -a",
    "mapflag -wo CEM_F={CEM_F?} -o",
    "mapflag -ws CEM_F={CEM_F?} -s",
    "mapflag -g* CEM_F={CEM_F?} -g",
    "mapflag -p CEM_F={CEM_F?} -p",
    "mapflag -V* CEM_F={CEM_F?} -V*",
)


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def _target(target):
    _require(isinstance(target, str)
             and re.fullmatch(r"[a-z][a-z0-9]{0,63}", target),
             "invalid data-model target")


def _keys(value, expected, label):
    _require(isinstance(value, dict) and set(value) == set(expected),
             "invalid " + label + " fields")


def _layout(value, allowed, label):
    _keys(value, ("bytes", "alignmentBytes"), label)
    size, alignment = value["bytes"], value["alignmentBytes"]
    _require(type(size) is int and size in allowed,
             "unsupported " + label + " byte width")
    _require(type(alignment) is int and alignment in (1, 2, 4, 8)
             and alignment <= size and size % alignment == 0,
             "invalid " + label + " alignment")


def validate_data_model(model, target):
    """Validate the versioned declaration, without claiming source verification."""
    _target(target)
    _keys(model, ("schemaVersion", "profile", "architecture", "em", "c",
                  "descriptor", "frontend"), "data model")
    _require(type(model["schemaVersion"]) is int and model["schemaVersion"] == 1,
             "unsupported data-model schema")
    _require(model["profile"] == "ack-" + target + "-default",
             "data-model profile does not match target")
    _require(isinstance(model["architecture"], str)
             and model["architecture"] in ARCHITECTURES,
             "unsupported data-model architecture")
    _keys(model["em"], ("wordBytes", "pointerBytes"), "EM model")
    word, pointer = model["em"]["wordBytes"], model["em"]["pointerBytes"]
    _require(type(word) is int and type(pointer) is int
             and word in (2, 4) and pointer in (2, 4) and pointer >= word,
             "unsupported EM word/pointer model")
    if model["architecture"] in ("em22", "em24", "em44"):
        _require((word, pointer) == tuple(map(int, model["architecture"][2:])),
                 "EM architecture disagrees with word/pointer model")
    _keys(model["c"], TYPE_BYTES, "C layout")
    for name, allowed in TYPE_BYTES.items():
        layout = model["c"][name]
        if name == "longLong" and layout is None:
            continue
        _layout(layout, allowed, "C " + name)
    _require(model["c"]["int"]["bytes"] == word,
             "default C int must match the EM word")
    _require(model["c"]["pointer"]["bytes"] == pointer,
             "default C pointer must match the EM pointer")
    _require(model["c"]["longDouble"]["bytes"] >= model["c"]["double"]["bytes"],
             "long double cannot be narrower than double")
    for name, path in (("descriptor", "plat/" + target + "/descr"),
                       ("frontend", "lib/descr/fe")):
        reference = model[name]
        _keys(reference, ("path", "sha256"), name + " reference")
        _require(reference["path"] == path
                 and isinstance(reference["sha256"], str)
                 and re.fullmatch(r"[0-9a-f]{64}", reference["sha256"]),
                 "invalid " + name + " source reference")


def _lines(text):
    # ACK uses whole-line comments and backslash-continued logical lines in
    # the inspected declarations. Do not invent inline-comment semantics.
    uncommented = "\n".join(line for line in text.splitlines()
                            if not line.lstrip().startswith("#"))
    return [line.strip() for line in
            re.sub(r"\\\n[ \t]*", " ", uncommented).splitlines() if line.strip()]


def _variables(lines):
    variables = {}
    for line in lines:
        if not re.match(r"var(?:\s|$)", line):
            continue
        # doassign() also accepts whitespace before '='. Do not ignore a
        # second definition merely because it uses that legal spelling.
        match = re.fullmatch(r"var\s+([A-Za-z_][A-Za-z0-9_]*)\s*=(.*)", line)
        _require(match is not None, "unsupported descriptor variable assignment")
        variables.setdefault(match[1], []).append(match[2])
    return variables


def _value(variables, name, optional=False):
    values = variables.get(name, [])
    if not values and optional:
        return ""
    _require(len(values) == 1, "missing or duplicate descriptor variable " + name)
    return values[0]


def _numeric(variables, name, trail=()):
    _require(name not in trail, "cyclic descriptor variable " + name)
    value = _value(variables, name)
    reference = re.fullmatch(r"\{([A-Za-z_][A-Za-z0-9_]*)\}", value)
    if reference:
        return _numeric(variables, reference[1], trail + (name,))
    _require(re.fullmatch(r"[1-9][0-9]*", value) is not None,
             "unsupported numeric descriptor value for " + name)
    return int(value)


def _sensitive_variables(variables):
    names = {"w", "wa", "p", "pa", "q", "qa", "ARCH", "PLATFORM",
             "CC_ALIGN", "CEM_F", "LFLAG"}
    names.update(key for pair in TYPE_VARIABLES.values() for key in pair)
    pending = list(names)
    while pending:
        for value in variables.get(pending.pop(), []):
            for name in re.findall(r"\{([A-Za-z_][A-Za-z0-9_]*)\??\}", value):
                if name not in names:
                    names.add(name)
                    pending.append(name)
    return names


def _reject_layout_mapflags(lines, sensitive):
    for line in lines:
        if not re.match(r"mapflag(?:\s|$)", line):
            continue
        parts = line.split(None, 2)
        # A match without an assignment only consumes a flag in the driver.
        if len(parts) == 2:
            continue
        assignment = (re.fullmatch(r"([A-Za-z_][A-Za-z0-9_]*)\s*=(.*)", parts[2])
                      if len(parts) == 3 else None)
        _require(assignment is not None, "unsupported descriptor mapflag assignment")
        _require(assignment[1] not in sensitive,
                 "unreviewed mapflag changes data-model variable " + assignment[1])


def _frontend_contract(text, sensitive):
    lines = _lines(text)
    variables = _variables(lines)
    _require(_value(variables, "LFLAG") == "-L",
             "review the default C frontend flags")
    # All layout variables must still come from the selected platform. An
    # inherited frontend default or new override needs an explicit adapter.
    _require(not (set(variables) & (sensitive - {"LFLAG"})),
             "unexpected frontend data-model defaults")
    starts = [index for index, line in enumerate(lines) if line == "name cem"]
    _require(len(starts) == 1, "expected one default C frontend stage")
    start = starts[0] + 1
    try:
        end = lines.index("end", start)
    except ValueError:
        raise ValueError("unterminated default C frontend stage") from None
    stage = lines[start:end]
    args = [" ".join(line[5:].split()) for line in stage if line.startswith("args ")]
    _require(args == [FRONTEND_ARGS], "unsupported default C frontend layout template")
    maps = tuple(" ".join(line.split()) for line in stage
                 if re.match(r"mapflag(?:\s|$)", line))
    _require(maps == FRONTEND_MAPFLAGS,
             "unsupported default C frontend mapflag contract")
    # A preceding cpp or any other stage can assign the same global variables.
    # Checking only the C stage would miss an -O0/-O1-triggered layout override.
    _reject_layout_mapflags(lines[:start] + lines[end:], sensitive)
    for prefix, expected in (("from ", "from .c"), ("to ", "to .k"),
                              ("program ", "program {EM}/lib/ack/em_cemcom.ansi")):
        _require([line for line in stage if line.startswith(prefix)] == [expected],
                 "unsupported default C frontend selection")


def _long_long(variables):
    value = _value(variables, "CC_ALIGN", optional=True)
    # Only ordinary numeric substitutions are used in maintained CC_ALIGN.
    # Refuse conditional forms, expressions or unresolved placeholders.
    value = re.sub(r"\{([A-Za-z_][A-Za-z0-9_]*)\}",
                   lambda match: str(_numeric(variables, match[1])), value)
    selected = None
    seen = set()
    for flag in value.split():
        _require(flag.startswith("-V") and len(flag) > 2,
                 "unsupported C layout flag")
        tail = flag[2:]
        while tail:
            match = re.match(r"(?:r|q[1-9][0-9]*\.[1-9][0-9]*|m56|c[01]|n[012])", tail)
            _require(match is not None, "unsupported C layout alteration")
            token = match[0]
            _require(token[0] not in seen, "duplicate C layout alteration")
            seen.add(token[0])
            if token[0] == "q":
                size, alignment = map(int, token[1:].split("."))
                selected = {"bytes": size, "alignmentBytes": alignment}
            tail = tail[len(token):]
    return selected


def descriptor_data_model(root, target):
    """Return source-bound declarations for the unchanged default C options.

    Caller-supplied ``-V`` options and other nondefault driver flags are outside
    this profile.  The complete compiler/package identity belongs in the
    surrounding manifest; these two hashes bind the metadata's driver inputs.
    """
    _target(target)
    root = Path(root)
    descriptor_path = "plat/" + target + "/descr"
    frontend_path = "lib/descr/fe"
    descriptor = (root / descriptor_path).read_bytes()
    frontend = (root / frontend_path).read_bytes()
    lines = _lines(descriptor.decode("utf-8"))
    variables = _variables(lines)
    sensitive = _sensitive_variables(variables)
    _frontend_contract(frontend.decode("utf-8"), sensitive)
    _reject_layout_mapflags(lines, sensitive)
    _require(not any(re.fullmatch(r"name\s+cem", line) for line in lines),
             "platform overrides the C frontend stage")
    _require(_value(variables, "PLATFORM") == target,
             "descriptor PLATFORM does not match target")
    _require(not _value(variables, "CEM_F", optional=True)
             and not _value(variables, "LFLAG", optional=True),
             "unsupported platform C frontend flags")
    word, pointer = _numeric(variables, "w"), _numeric(variables, "p")
    layouts = {name: {"bytes": _numeric(variables, size),
                      "alignmentBytes": _numeric(variables, alignment)}
               for name, (size, alignment) in TYPE_VARIABLES.items()}
    layouts["longLong"] = _long_long(variables)
    model = {
        "schemaVersion": 1,
        "profile": "ack-" + target + "-default",
        "architecture": _value(variables, "ARCH"),
        "em": {"wordBytes": word, "pointerBytes": pointer},
        "c": layouts,
        "descriptor": {"path": descriptor_path,
                       "sha256": hashlib.sha256(descriptor).hexdigest()},
        "frontend": {"path": frontend_path,
                     "sha256": hashlib.sha256(frontend).hexdigest()},
    }
    validate_data_model(model, target)
    return model


def verify_data_model(root, target, model):
    """Reject structurally valid but stale or substituted source declarations."""
    validate_data_model(model, target)
    _require(model == descriptor_data_model(root, target),
             "data model differs from current descriptor/frontend source")
