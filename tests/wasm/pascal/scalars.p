program scalars(output);
procedure inspect;
type tiny = 0..255;
var number: integer;
    ready: boolean;
    letter: char;
    count: tiny;
    rawready: integer absolute ready;
    rawletter: integer absolute letter;
begin
  number := -17;
  ready := true;
  letter := chr(233);
  count := 233;
  writeln(number:1, ' ', ord(ready):1, ' ', ord(letter):1, ' ', count:1);
  ready := false;
  letter := chr(0);
  writeln(ord(ready):1, ' ', ord(letter):1);
  rawready := 2;
  rawletter := 256;
  writeln(rawready:1, ' ', rawletter:1)
end;
begin
  inspect
end.
