program trapname;

{ A run-time error must be reported with the name of the source file and
  the line, which the run-time library takes from data block 1. }

var i, j: integer;

begin
    i := 0;
    j := 1 div i;
    writeln(j)
end.
