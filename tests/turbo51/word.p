(* A Word above 32767 is written as the number it is, in an Integer's
   default width *)
program w;
var a: Word; i: Integer;
begin
  a := $CDAB; i := -5;
  writeln(a, ' ', a:7, ' ', i, ' ', 65535);
  a := 100;
  writeln(a);
end.
