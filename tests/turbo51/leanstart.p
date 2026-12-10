program leanstart;
{ -T's lean start keeps the main program's frame only where it is needed:
  here a procedure that jumps to a label of the main program }
label 9;
var
  n: Integer;

procedure Leave;
begin
  n := n + 1;
  goto 9
end;

begin
  n := 0;
  Leave;
  n := 100;
9:
  writeln('after goto ', n)
end.
