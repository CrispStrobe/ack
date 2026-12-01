{$i256}
program sets(output);
type index = 0..255;
     indices = set of index;
var s: indices; i, n, sum: integer;
begin
  s := [0,7,8,15,16,31,32,63,64,127,128,255];
  n := 0; sum := 0;
  for i := 0 to 255 do
    if i in s then begin n := n+1; sum := sum+i end;
  if (n<>12) or (sum<>746) then writeln('FAIL sparse set');
  s := [0..255]; n := 0;
  for i := 0 to 255 do if i in s then n := n+1;
  if n<>256 then writeln('FAIL full set');
  s := [0..7]; n := 0;
  for i := 0 to 255 do if i in s then n := n+1;
  if n<>8 then writeln('FAIL low byte');
  s := []; n := 0;
  for i := 0 to 255 do if i in s then n := n+1;
  if n<>0 then writeln('FAIL empty set');
  writeln('CPEM sets OK')
end.
