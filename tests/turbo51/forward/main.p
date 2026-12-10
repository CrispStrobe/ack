program forward;
{ Turbo51: a unit's absolute Forward variables bound here, and a text file
  that writes through a procedure (Assign(f, WriteProc)) }
uses Pins;

var
  Pins.Led: Boolean absolute P1.3;
  Pins.Port: Byte absolute P2;
  cnt, sum: Integer;
  Counter, Uart: Text;

{ a driver with the character as its argument }
procedure Count(c: Char);
begin
  cnt := cnt + 1;
  sum := sum + Ord(c)
end;

{ Turbo51's kind: the character in A }
procedure ToUart; Assembler;
asm
  MOV   SBUF, A
@Wait:
  JNB   TI, @Wait
end;

begin
  P1 := 0;
  P2 := 5;
  Blink(3);
  writeln('p1 ', P1, ' p2 ', P2, ' ', LedOn, ' ', Led);
  Led := False;
  writeln('p1 ', P1, ' ', LedOn);
  Hits := 40;
  Pulse;
  Pulse;
  Pulse;
  P2 := $A7;
  writeln('hits ', Hits, ' ', Led, ' low ', Low4, ' ', Low4 + 1);
  Assign(Counter, Count);
  Write(Counter, 'abc');
  Writeln(Counter);
  writeln('count ', cnt, ' sum ', sum);
  TI := True;
  Assign(Uart, ToUart);
  Writeln(Uart, 'through A')
end.
