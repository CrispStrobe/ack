// Delphi/FPC line comment before program heading
program turboext2(output);
uses
    System.SysUtils,
    math
{$IFDEF WINDOWS}, Windows{$ENDIF}
    ;
{$IFDEF FPC}
    {$MODE DELPHI}{$CODEALIGN proc=16}
{$IFEND}
{$DEFINE MYFLAG}
{$IFDEF MYFLAG}
const
    cond_ok = 1;
{$ELSE}
const
    cond_ok = 0;
{$ENDIF}

const
    shift_val = 1 shl 4;        // 16
    mask_val  = ($ff xor $0f);  // 240
    bit_or    = (1 shl 2) or 1; // 5
    bit_and   = $3f and $15;    // 21
    cap8      = 4 + 4;          // 8
    typed_i: integer = 40 + 2;
    typed_r: double = 1.25;
    typed_s: string = 'hi';
    typed_b: byte = 7;

type
    str8 = string[cap8];
    str12 = string(12);
    idx_range = 0..cap8 - 1;
    buf_arr = array[0..cap8 - 1] of integer;

var
    d: double;
    si: single;
    ex: extended;
    c: cardinal;
    sm: smallint;
    ss: shortstring;
    an: ansistring;
    a, b: integer;
    buf: buf_arr;
    idx: idx_range;
    u32: uint32;
    i16: int16;
    s12: str12;
    g_init_i: integer = 123;
    g_init_s: string = 'init';
    u64: uint64;
    i64: int64;
    qw: qword;

const
    late_const_before_proc = 99;

procedure noop();
var
    l_init: integer = 77;
begin
    if l_init <> 77 then
        writeln('FAIL local init')
end;

function fortytwo(): integer;
begin
    fortytwo := typed_i
end;

function tag(const prefix: string; const n: integer): string;
begin
    result := prefix + inttostr(n)
end;

function cut8(const s: str8): str8;
begin
    cut8 := s + '!'
end;

procedure check_xor_ident;
var
    xor: integer;
begin
    xor := 7;
    if (xor xor 3) <> 4 then
        writeln('FAIL xor ident')
end;

begin
    d := 1.5;
    si := 2.5;
    ex := d + si;
    c := 100;
    sm := -42;
    ss := 'short';
    an := 'ansi';
    a := $5a;
    b := $3c;
    if (shift_val <> 16) or (mask_val <> 240) or (bit_or <> 5) or (bit_and <> 21) then
        writeln('FAIL const expr');
    if ((a and b) <> $18) or ((a or b) <> $7e) or ((a xor b) <> $66) then
        writeln('FAIL bitwise');
    if ((a shl 2) <> $168) or ((a shr 2) <> $16) or ((not a) <> (-$5b)) then
        writeln('FAIL shift/not');
    if not ((true xor false) and not (true xor true)) then
        writeln('FAIL bool xor');
    check_xor_ident;
    if (tag('A', 1) + '-' + tag('B', 2)) <> 'A1-B2' then
        writeln('FAIL str func');
    if cut8('123456789') <> '12345678' then
        writeln('FAIL str8 func');
    if (ex < 3.9) or (ex > 4.1) or (c <> 100) or (sm <> -42) or (ss + an <> 'shortansi') then
        writeln('FAIL aliases');
    noop();
    idx := cap8 - 1;
    buf[idx] := fortytwo();
    if (buf[7] <> 42) or (typed_b <> 7) or (typed_r < 1.2) or (typed_r > 1.3) or (typed_s <> 'hi') then
        writeln('FAIL wave2a');
    u32 := 1234;
    i16 := -321;
    s12 := 'hello';
    if (u32 <> 1234) or (i16 <> -321) or (s12 <> 'hello') or (pi < 3.14) or (pi > 3.15) then
        writeln('FAIL wave3a');
    if (g_init_i <> 123) or (g_init_s <> 'init') then
        writeln('FAIL wave4a');
    u64 := 1000;
    i64 := -500;
    qw := 2000;
    if (cond_ok <> 1) or (late_const_before_proc <> 99) or (u64 <> 1000) or (i64 <> -500) or (qw <> 2000) or (maxlongint <> maxint) then
        writeln('FAIL wave5a');
    writeln('ACK Turbo ext2 ok')
end. // trailing comment at EOF without newline needed
