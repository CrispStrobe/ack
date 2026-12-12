program norange(output);
{ Wave 13: code without range checks ($R-): array elements addressed by
  plain arithmetic (no descriptor), for any lower bound, element size
  and packing; and Boolean "and"/"or" conditions as jumping code }
{$R-}
type
  TRec = record a: integer; c: char end;
var
  a: array[-3..5] of integer;
  b: array['a'..'e'] of char;
  r: array[10..12] of TRec;
  p: packed array[1..6] of char;
  m: array[1..3, 0..2] of integer;
  i, j, n: integer;
  t, f: boolean;

function side(v: boolean): boolean;
begin
  n := n + 1;
  side := v
end;

begin
  for i := -3 to 5 do a[i] := i * i;
  for i := -3 to 5 do write(a[i], ' ');
  writeln;
  b['a'] := 'x'; b['e'] := 'y';
  writeln(b['a'], b['e']);
  for i := 10 to 12 do begin r[i].a := i * 2; r[i].c := chr(ord('A') + i - 10) end;
  writeln(r[10].a, r[11].c, r[12].a);
  p := 'abcdef';
  writeln(p[1], p[6], p);
  for i := 1 to 3 do for j := 0 to 2 do m[i, j] := i * 10 + j;
  writeln(m[1, 0], ' ', m[3, 2], ' ', m[2][1]);
  t := true; f := false; n := 0;
  if t or side(true) then write('or1 ');
  if f or side(true) then write('or2 ');
  if f or side(false) then write('or3 ') else write('notor3 ');
  if t and side(true) then write('and1 ');
  if f and side(true) then write('and2 ') else write('notand2 ');
  if (t and f) or (t and not f) then write('mix ');
  while (n < 5) and (t or f) do n := n + 1;
  writeln('calls ', n)
end.
