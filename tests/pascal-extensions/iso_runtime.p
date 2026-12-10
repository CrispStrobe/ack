program iso_runtime(output);
{ ISO 7185 run-time fixes found with BSI PVS CONFORM:
  CONF139 succ/pred of a subrange yield the host type,
  CONF202 real output in a field of width w is exactly w wide,
  CONF221 the file designator of read is evaluated once,
  CONF149 "i in s" is false (no trap) outside the set's base type. }
type colour = (red, orange, yellow, green, blue);
var some: orange..green;
    f: array [1..3] of text;
    i, j, k: integer;
    s: set of 0..15;
begin
  some := orange;
  writeln(ord(pred(some)), ' ', ord(succ(some)));
  some := green;
  writeln(ord(succ(some)));
  writeln('[', 1.0:12, ']');
  writeln('[', -2.5:15, ']');
  writeln('[', 0.0:3, ']');
  for i := 1 to 3 do
  begin
    rewrite(f[i]); writeln(f[i], i:3, i:3, i:3); reset(f[i])
  end;
  i := 1; j := 1; k := 1;
  read(f[i + j], i, j, k);
  writeln(i:2, j:2, k:2);
  s := [0, 7, 15];
  for i := -20 to 40 do
    if i in s then write(i:3);
  writeln
end.
