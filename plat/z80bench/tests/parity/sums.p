program sums(output);
{ Integer loop, procedure call and output through the port-0 latch. }
var i, s: integer;
function sq(x: integer): integer;
begin
  sq := x * x
end;
begin
  s := 0;
  for i := 1 to 10 do
    s := s + sq(i);
  writeln('P', s)
end.
