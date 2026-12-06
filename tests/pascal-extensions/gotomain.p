program gotomain;
{ ISO 7185 (-s): a non-local goto to the main program of a program
  without program parameters must not crash.  It exits with status 0
  only when the goto reaches label 1, skipping the division by zero. }
label 1;
var i: integer;

procedure p;
begin
  goto 1
end;

begin
  i := 0;
  p;
  i := 1 div i;
1:
end.
