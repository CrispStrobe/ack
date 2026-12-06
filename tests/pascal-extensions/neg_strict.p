program neg_strict;
var my_var: integer;
begin
  my_var := $10;
  case my_var of
    1..2: my_var := 0;
  otherwise my_var := 1
  end;
  writeln(my_var)
end.
