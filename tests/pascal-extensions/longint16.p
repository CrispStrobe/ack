program longint16(output);
{ Wave 13: longint is 32 bits on 16-bit targets too (Turbo Pascal and
  Turbo51), and integer literals above maxint are longint constants:
  constant folding, mixed integer/longint arithmetic, initialised
  variables, hex literals and output }
const
  Osc = 22118400;
  BaudRate = 19200;
  Reload = 256 - Osc div 12 div 32 div BaudRate;
  Big = $12345678;
  Mega = 1000 * 1000;
var
  l, m: longint;
  i: integer;
  sum: longint;
  code: integer;
begin
  writeln(Osc, ' ', Reload, ' ', Big, ' ', Mega);
  l := Osc;
  writeln(l div 12 div 32 div BaudRate);
  i := 1000;
  m := l * 2 - i;
  writeln(m, ' ', m mod 7, ' ', -m div 1000);
  sum := 0;
  for i := 1 to 1000 do
  begin
    l := i;                 { integer * integer is 16-bit, as in TP }
    sum := sum + l * l
  end;
  writeln('sum of squares ', sum);
  l := 65535; l := l + 1;
  writeln(l, ' ', l > 65535, ' ', l = $10000);
  i := Reload;
  writeln(i);
  { a LongInt control variable, both directions, past 65535 }
  sum := 0;
  for l := 65530 to 65540 do
    sum := sum + l;
  writeln('for to ', sum);
  m := 0;
  for l := 100002 downto 99998 do
    m := m + 1;
  writeln('for downto ', m, ' ', l);
  writeln('high ', High(LongInt), ' low ', Low(LongInt));
  Val('123456', l, code);
  writeln('val ', l, ' ', code);
  Val('-70000', l, code);
  writeln('val ', l, ' ', code);
  l := 1000;
  i := Random(l);
  writeln('random ', (i >= 0) and (i < 1000))
end.
