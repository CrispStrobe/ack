program Timer(output);
{ Turbo51 dialect on the 8051 targets: SFRs and bits of the System unit,
  absolute (SFR byte and SFR bit), Volatile, Interrupt <vector>; Using n,
  32-bit longint constants on a 16-bit target, no range checks
  by default (Turbo51 $R-) }
const
  Osc = 22118400;
  Reload = - Osc div 12 div 1000;   { 1 ms }
var
  Led: Boolean absolute P1.7;
  Aux: Byte absolute $8E; Volatile;
  Ticks: Word; Volatile;
  Toggles: Integer;
  i: Integer;

procedure TimerProc; Interrupt Timer0; Using 2;
begin
  TL0 := Lo(Reload);
  TH0 := Hi(Reload);
  Inc(Ticks);
  Led := not Led
end;

begin
  Ticks := 0;
  Toggles := 0;
  P1 := $FF;
  TMOD := (TMOD and $F0) or $01;
  TL0 := Lo(Reload); TH0 := Hi(Reload);
  TR0 := True;
  ET0 := True;
  EA := True;
  while Ticks < 5 do ;
  EA := False;
  TR0 := False;
  writeln('ticks ', Ticks >= 5, ' led ', Led, ' p1 ', P1);
  Aux := Aux or $40;
  writeln('aux ', Aux and $40);
  for i := 1 to 3 do
  begin
    Led := not Led;
    if Led then Inc(Toggles)
  end;
  writeln('toggles ', Toggles, ' reload ', Reload, ' hi ', Hi(Reload))
end.
