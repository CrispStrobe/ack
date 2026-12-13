unit Pins;
{ Turbo51 "absolute Forward": the unit's code (Pascal and asm) drives an
  LED and a port that the program places (main.p: Pins.Led: Boolean
  absolute P1.3) }

interface

var
  Led: Boolean absolute Forward;
  Port: Byte absolute Forward;
  Hits: Byte;       { in internal RAM: Pulse's asm names it }

procedure Blink(n: Integer);
function LedOn: Boolean;
procedure Pulse;
function Low4: Byte;

implementation

{ asm that names the Forward pin (the program's bit address) and the
  interface variable }
procedure Pulse; Assembler;
asm
  CPL   Led
  INC   Hits
end;

{ <Function>_Result, and a Byte result returned in A }
function Low4: Byte; Assembler;
asm
  MOV   Low4_Result, Port
  ANL   Low4_Result, #0FH
  MOV   A, Low4_Result
end;

procedure Blink(n: Integer);
var
  i: Integer;
begin
  for i := 1 to n do
    Led := not Led;
  Port := Port + 1
end;

function LedOn: Boolean;
begin
  LedOn := Led
end;

end.
