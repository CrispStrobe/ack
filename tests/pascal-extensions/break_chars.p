program break_chars(output);
{ Turbo Pascal break/continue, #nn character constants, longint }
const
  crlf = #13#10;
  bell = #7;
  mixed = 'ab'#9'c'#$41;
var
  i, j, n: integer;
  big: longint;
  s: packed array[1..5] of char;
  t: packed array[1..2] of char;
begin
  n := 0;
  for i := 1 to 10 do
  begin
    if odd(i) then continue;
    if i > 8 then break;
    n := n + i
  end;
  writeln('for: ', n:1, ' ', i:1);
  i := 0; n := 0;
  while true do
  begin
    i := i + 1;
    if i mod 3 = 0 then continue;
    if i > 10 then break;
    n := n + i
  end;
  writeln('while: ', n:1);
  i := 0; n := 0;
  repeat
    i := i + 1;
    if i = 2 then continue;
    for j := 1 to 100 do
      if j > i then break else n := n + 1;
    if i = 5 then break
  until false;
  writeln('repeat: ', n:1, ' ', i:1);
  t := crlf;
  writeln(ord(t[1]):1, ' ', ord(t[2]):1, ' ', ord(bell):1);
  s := mixed;
  writeln(s, ' ', ord(s[3]):1);
  write('x',
#65);
  writeln;
  big := 2147483647;
  writeln(big:1)
end.
