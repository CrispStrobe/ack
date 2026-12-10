unit W13UB;
interface
type TColor = (Red, Green, Blue);
function ColorName(c: TColor): string;
var BCount: integer;
implementation
function ColorName(c: TColor): string;
begin
  case c of
    Red: ColorName := 'red';
    Green: ColorName := 'green';
    Blue: ColorName := 'blue'
  end
end;
begin
  BCount := 7;
  writeln('UB init')
end.
