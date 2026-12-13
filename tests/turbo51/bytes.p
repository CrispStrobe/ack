program bytes;
{ Turbo51's byte-sized storage (lang/pc/comp/lookup.c, T51Bytes): Byte,
  Char, Boolean, ShortInt and small enumerations take one byte in globals,
  arrays, records and behind pointers and var parameters. Every access
  below must see its own byte and leave its neighbours alone. }
type
  TColor = (Red, Green, Blue);
  TRec = record
    a: Byte;
    w: Word;
    c: Char;
    f: Boolean;
    s: ShortInt;
    k: TColor
  end;
  PByte = ^Byte;

var
  b1, b2, b3: Byte;
  ch: Char;
  ok: Boolean;
  si: ShortInt;
  col: TColor;
  arr: array [0..6] of Byte;
  bools: array [1..4] of Boolean;
  name: array [1..5] of Char;
  r: TRec;
  rs: array [0..2] of TRec;
  p: PByte;
  i, code: Integer;
  init: Byte = 77;
  alias: Byte absolute b2;
  w: Word;
  lo: Byte absolute w;

procedure Bump(var x: Byte);
begin
  x := x + 1
end;

procedure Flip(var f: Boolean);
begin
  f := not f
end;

procedure Neg(var s: ShortInt);
begin
  s := -s
end;

function Sum: Integer;
var
  k, t: Integer;
begin
  t := 0;
  for k := 0 to 6 do
    t := t + arr[k];
  Sum := t
end;

procedure Locals;
var
  lb: Byte;
begin
  lb := 200;
  Bump(lb);
  writeln('local ', lb)
end;

begin
  b1 := 1; b2 := 2; b3 := 3;
  Bump(b2);
  writeln('globals ', b1, ' ', b2, ' ', b3, ' alias ', alias);
  for i := 0 to 6 do
    arr[i] := i * 10;
  Bump(arr[3]);
  writeln('array ', arr[2], ' ', arr[3], ' ', arr[4], ' sum ', Sum);
  for i := 1 to 4 do
    bools[i] := odd(i);
  Flip(bools[2]);
  writeln('bools ', bools[1], ' ', bools[2], ' ', bools[3], ' ', bools[4]);
  name[1] := 'H'; name[2] := 'e'; name[3] := 'l'; name[4] := 'l'; name[5] := 'o';
  writeln('chars ', name[1], name[2], name[3], name[4], name[5]);
  r.a := 250; r.w := 1000; r.c := 'z'; r.f := true; r.s := -5; r.k := Blue;
  Bump(r.a);
  Flip(r.f);
  Neg(r.s);
  writeln('record ', r.a, ' ', r.w, ' ', r.c, ' ', r.f, ' ', r.s, ' ', ord(r.k));
  for i := 0 to 2 do
  begin
    rs[i].a := i + 1;
    rs[i].w := 300 + i;
    rs[i].c := chr(ord('a') + i)
  end;
  Bump(rs[1].a);
  writeln('records ', rs[0].a, ' ', rs[1].a, ' ', rs[2].a, ' ', rs[0].w, ' ', rs[2].w, ' ', rs[1].c);
  p := @b3;
  p^ := p^ + 40;
  writeln('pointer ', b2, ' ', b3, ' ', p^);
  ch := 'q'; ok := true; si := -100; col := Green;
  Neg(si);
  writeln('scalars ', ch, ' ', ok, ' ', si, ' ', ord(col));
  si := -7;
  writeln('signed ', si, ' ', si * 3);
  Val('123', b1, code);
  writeln('val ', b1, ' ', code, ' ', b2);
  writeln('init ', init);
  w := $1234;
  writeln('low byte ', lo);
  Locals;
  writeln('sizes ', SizeOf(Byte), ' ', SizeOf(TRec), ' ', SizeOf(arr))
end.
