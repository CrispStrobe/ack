program random_bounds(output);
var i, checksum: integer;
begin
  writeln(random(0):1);
  writeln(random(-1):1);
  writeln(random(1):1);
  writeln(random(2):1);
  writeln(random(26):1);
  writeln(random(32767):1);
  checksum := 0;
  for i := 1 to 200 do
    checksum := checksum + random(26);
  writeln(checksum:1)
end.
