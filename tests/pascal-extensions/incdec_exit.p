program incdec_exit(output);
{ Turbo Pascal inc, dec and exit }
type small = 1..10; colour = (red, green, blue);
var
  i: integer; s: small; c: colour; ch: char;
  a: array[1..3] of integer;
  pa: packed array[1..3] of char;
  k: integer;

function idx: integer;
begin
  k := k + 1;
  idx := 2
end;

function first_even(n: integer): integer;
var j: integer;
begin
  first_even := -1;
  for j := 1 to n do
    if not odd(j) then begin first_even := j; exit end;
  first_even := -2
end;

procedure early(flag: boolean);
begin
  if flag then exit;
  writeln('early: not taken')
end;

begin
  i := 10; inc(i); inc(i, 5); dec(i, 2); dec(i);
  writeln(i:1);
  s := 9; inc(s); dec(s, 3);
  writeln(s:1);
  c := red; inc(c); inc(c);
  writeln(ord(c):1);
  ch := 'a'; inc(ch, 2); dec(ch);
  writeln(ch);
  a[1] := 1; a[2] := 20; a[3] := 3;
  k := 0;
  inc(a[idx], 5);
  writeln(a[2]:1, ' ', k:1);
  pa := 'abc'; inc(pa[2]); dec(pa[3], 2);
  writeln(pa);
  writeln(first_even(5):1, ' ', first_even(1):1);
  early(true);
  early(false);
  if i > 0 then exit;
  writeln('not reached')
end.
