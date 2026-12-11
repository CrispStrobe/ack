program Sets;
{ Turbo51 set sizes on the 8051 targets: a set of an integer subrange
  takes the bytes up to its upper bound (Set of 0..7 is one byte), as in
  Turbo Pascal; sets of different sizes meet in assignments, parameters
  and operators }
type
  Small = Set of 0..7;
  Mid = Set of 0..15;
  Wide = Set of 0..31;
  Big = Set of 0..200;
  Overlay = record
              case Byte of
                0: (L: LongInt);
                1: (Bits: Wide);
            end;
var
  s, s2: Small;
  m: Mid;
  w: Wide;
  b: Big;
  o: Overlay;
  i, n: Integer;
  r: record a: Byte; f: Small; z: Byte end;
  arr: array[0..2] of Small;
  k: 0..2;

procedure Show(name: Char; x: Wide);
var
  k: Integer;
begin
  write(name, ':');
  for k := 0 to 31 do
    if k in x then write(' ', k);
  writeln
end;

function Odds(lim: Integer): Mid;
var
  r: Mid;
  k: Integer;
begin
  r := [];
  for k := 0 to lim do
    if Odd(k) then Include(r, k);
  Odds := r
end;

begin
  writeln('sizes ', SizeOf(Small), ' ', SizeOf(Mid), ' ', SizeOf(Wide), ' ', SizeOf(Big));
  s := [1, 3, 7];
  s2 := [0, 1, 2];
  Show('s', s);
  w := s;                       { widen }
  Include(w, 30);
  Show('w', w);
  writeln('in ', 30 in w, ' ', 1 in w, ' ', 20 in w, ' ', 15 in w, ' ', 0 in s);
  Exclude(w, 30); Include(w, 16); Include(w, 15);
  writeln('in ', 30 in w, ' ', 16 in w, ' ', 15 in w, ' ', 7 in w);
  Exclude(w, 16); Exclude(w, 15); Include(w, 30);
  m := w;                       { narrow: 30 dropped }
  Show('m', m);
  Show('+', s + m);
  Show('*', s * s2);
  Show('-', w - s2);
  Show('o', Odds(15) * w + [20]);
  writeln('eq ', s = [1, 3, 7], ' ', w = s, ' le ', s <= w, ' ', w <= s);
  writeln('wide ', s <= [1, 3, 7, 20], ' ', s = [1, 3, 7, 20], ' ', [1, 3, 7, 40] >= s, ' ', [20] <= s);
  b := [5, 100, 200];
  b := b + s;
  n := 0;
  for i := 0 to 200 do
    if i in b then n := n + 1;
  writeln('big ', n, ' ', 200 in b, ' ', 7 in b, ' ', 8 in b);
  o.L := 0;
  Include(o.Bits, 0);
  Include(o.Bits, 9);
  Include(o.Bits, 31);
  writeln('overlay ', o.L < 0, ' ', o.L and $FFFF);
  Exclude(o.Bits, 31);
  writeln('overlay ', o.L);
  r.a := 170; r.z := 85; r.f := [];
  Include(r.f, 7);
  Include(r.f, 0);
  r.f := r.f + [2] - [0];
  writeln('record ', SizeOf(r), ' ', r.a, ' ', r.z, ' ', 7 in r.f, ' ', 0 in r.f, ' ', 2 in r.f);
  for k := 0 to 2 do arr[k] := [k, 7];
  arr[1] := arr[1] * [1];
  writeln('array ', SizeOf(arr), ' ', 7 in arr[0], ' ', 7 in arr[1], ' ', 1 in arr[1], ' ', 2 in arr[2], ' ', 7 in arr[2])
end.
