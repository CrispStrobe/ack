unit Pins;
{ Turbo51 "absolute Forward": the unit's code drives an LED and a port
  that the program places (main.p: Pins.Led: Boolean absolute P1.3) }

interface

var
  Led: Boolean absolute Forward;
  Port: Byte absolute Forward;

procedure Blink(n: Integer);
function LedOn: Boolean;

implementation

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
