unit W13UA;
interface
uses W13UB;
function Describe(c: TColor): string;
implementation
uses SysUtils;
function Describe(c: TColor): string;
begin
  Describe := 'color ' + ColorName(c) + ' #' + IntToStr(BCount)
end;
initialization
  writeln('UA init, BCount=', BCount)
finalization
  writeln('UA fini')
end.
