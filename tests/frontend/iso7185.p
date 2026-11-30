{ ISO 7185 Level 0 & Level 1 conformance regressions for em_pc. }
program iso7185(output);
type
    pint = ^integer;
    pbool = ^boolean;
    myint = integer;
    index2 = 1..2;
    arr2 = array[index2] of integer;
    bigset = set of 0..127;
    et = (a, b, c, d, e, f, g, h);
    pset = packed set of et;
    uset = set of et;
    str10 = packed array[1..10] of char;
    str3 = packed array[1..3] of char;
    uarr3 = array[-1..1] of char;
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
    varrec = record
        case boolean of
            true: (vi: integer);
            false: (vp: pint)
    end;
var
    a1, b1, c1, d1: arr2;
    ps: pset;
    us: uset;
    bs: bigset;
    pf: packfile;
    pdat: packed file of packdata;
    dv: packdata;
    frec: file of recval;
    rv1, rv2: recval;
    fstr: file of str10;
    head: nodeptr;
    vr: varrec;
    ua: uarr3;
    pa: str3;
    ch: char;
    iv: integer;
    ok: boolean;

procedure confassign(x, y: array[l1..u1: index2] of integer;
                 var u, v: array[l2..u2: index2] of integer);
begin
    y[u1] := x[l1];
    x := y;
    v[u2] := u[l2];
    u := v
end;

{ ISO 6.6.3.1 (CONF104): local var may shadow type used in formal heading. }
procedure shadowtype(i1: myint);
var
    myint: char;
begin
    myint := 'Z';
    if (i1 <> 2) or (myint <> 'Z') then
        ok := false
end;

{ ISO 6.6.3.1 (CONF105): function result type resolved outside parameter scope. }
function resoutside(myint: integer): myint;
begin
    resoutside := myint
end;

{ ISO 6.6.4.1 (CONF116): user procedure may redefine standard write. }
procedure redefwrite(var x: integer);
procedure write(var y: integer);
begin
    y := y + 2
end;
begin
    write(x)
end;

{ ISO 6.6.3.7 (LEV1F06/07/51): pack/unpack with conformant array parameters. }
procedure confpack(var unp: array[la..ua: integer] of char;
                   var pac: packed array[lz..uz: integer] of char);
begin
    unp[la] := '0';
    unp[la + 1] := '1';
    unp[ua] := '2';
    pack(unp, la, pac);
    if (pac[lz] <> '0') or (pac[lz + 1] <> '1') or (pac[uz] <> '2') then
        ok := false;
    unp[la] := 'X';
    unpack(pac, unp, la);
    if (unp[la] <> '0') or (unp[ua] <> '2') then
        ok := false
end;

{ ISO 6.6.3.7.2 (LEV1F24/45): string constants and parenthesized actuals to
  value conformant packed array of char. }
procedure confstr(s1: packed array[l1..u1: integer] of char;
                  s2: packed array[l2..u2: integer] of char);
var
    i: integer;
begin
    if (l1 <> 1) or (u1 <> 3) or (l2 <> 1) or (u2 <> 3) then
        ok := false
    else
        for i := 1 to 3 do
            if s1[i] <> s2[i] then
                ok := false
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

    { 9. Forward pointer to pervasive type + tagless variant (CONF003/126) }
    vr.vi := 77;
    if vr.vi <> 77 then
        ok := false;

    { 10. Heading vs block & result-type scopes (CONF104/105) }
    shadowtype(2);
    if resoutside(2) <> 2 then
        ok := false;

    { 11. Redefining standard write procedure (ISO 6.6.4.1, CONF116) }
    iv := 40;
    redefwrite(iv);
    if iv <> 42 then
        ok := false;

    { 12. Default 0..127 integer sets and inverted empty range (CONF145/149/159) }
    bs := [0..127] - [127..0];
    if (not (0 in bs)) or (not (127 in bs)) or ([127..0] <> []) then
        ok := false;

    { 13. Conformant arrays in pack/unpack (ISO 6.6.3.7, LEV1F06/07/51) }
    confpack(ua, pa);

    { 14. String literal & parenthesized actuals to value conformant char array (LEV1F24/45) }
    pa := 'abc';
    confstr('abc', pa);
    confstr(('abc'), (pa));

    if ok then
        writeln('ACK Pascal ISO 7185 ok')
    else
        writeln('ACK Pascal ISO 7185 failed')
end.
