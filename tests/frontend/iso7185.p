{ ISO 7185 Level 0 & Level 1 conformance regressions for em_pc. }
program iso7185(output);
type
    index2 = 1..2;
    arr2 = array[index2] of integer;
    et = (a, b, c, d, e, f, g, h);
    pset = packed set of et;
    uset = set of et;
    str10 = packed array[1..10] of char;
    packdata = packed record
        v: integer;
        w: boolean
    end;
    recval = record
        a: integer;
        b: char
    end;
    nodeptr = ^node;
    node = packed record
        tag: boolean;
        next: nodeptr
    end;
    packfile = packed record
        fc: file of char;
        fi: file of integer
    end;
var
    a1, b1, c1, d1: arr2;
    ps: pset;
    us: uset;
    pf: packfile;
    pdat: packed file of packdata;
    dv: packdata;
    frec: file of recval;
    rv1, rv2: recval;
    fstr: file of str10;
    head: nodeptr;
    ch: char;
    ok: boolean;

procedure confassign(x, y: array[l1..u1: index2] of integer;
                 var u, v: array[l2..u2: index2] of integer);
begin
    y[u1] := x[l1];
    x := y;
    v[u2] := u[l2];
    u := v
end;

function nextptr(p: nodeptr): nodeptr;
begin
    nextptr := p^.next
end;

begin
    ok := true;

    { 1. Conformant array assignment (ISO 6.6.3.7.1, LEV1F10) }
    a1[1] := 1; a1[2] := 2;
    b1[1] := 3; b1[2] := 4;
    c1[1] := 5; c1[2] := 6;
    d1[1] := 7; d1[2] := 8;
    confassign(a1, b1, c1, d1);
    if (a1[1] <> 1) or (b1[2] <> 4) or (c1[1] <> 7) or (c1[2] <> 5) or (d1[1] <> 7) then
        ok := false;

    { 2. Canonical set constructors with packed & unpacked sets (ISO 6.7.1, CONF065/147) }
    us := [b, c..e];
    ps := [b, c..e];
    ps := ps + [g] - [d];
    us := [g] + us - [d];
    if (ps <> [b, c, e, g]) or (us <> [b, c, e, g]) then
        ok := false;

    { 3. File fields inside packed record (ISO 6.6.5.2, CONF068) }
    rewrite(pf.fc);
    write(pf.fc, 'X');
    reset(pf.fc);
    read(pf.fc, ch);
    if ch <> 'X' then
        ok := false;

    { 4. new() on packed record pointer field & dispose() on function result (ISO 6.6.5.3, CONF129/130) }
    new(head);
    head^.tag := true;
    new(head^.next);
    head^.next^.tag := false;
    head^.next^.next := nil;
    if (not head^.tag) or head^.next^.tag then
        ok := false;
    dispose(nextptr(head));
    dispose(head);

    { 5. Packed file of non-word-multiple packed record (CONF073) }
    rewrite(pdat);
    dv.v := 42;
    dv.w := true;
    pdat^ := dv;
    put(pdat);
    reset(pdat);
    if (pdat^.v <> 42) or (not pdat^.w) then
        ok := false;

    { 6. write/read of record through non-text file of record (PAT File23) }
    rewrite(frec);
    rv1.a := 17;
    rv1.b := 'q';
    write(frec, rv1);
    reset(frec);
    read(frec, rv2);
    if (rv2.a <> 17) or (rv2.b <> 'q') then
        ok := false;

    { 7. Constant-folded negative dividend MOD (ISO 6.7.2.2, PAT Integer149..152) }
    if (((-10) mod 3) <> 2) or (((-1) mod 3) <> 2) or
       (((-6) mod 3) <> 0) or (((-15) mod 4) <> 1) then
        ok := false;

    { 8. String literal assigned to non-word-multiple packed file buffer (PAT String buf 2/4) }
    rewrite(fstr);
    fstr^ := 'abcdefghij';
    if (fstr^ <> 'abcdefghij') or (fstr^[10] <> 'j') then
        ok := false;

    if ok then
        writeln('ACK Pascal ISO 7185 ok')
    else
        writeln('ACK Pascal ISO 7185 failed')
end.
