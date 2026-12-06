program recurse(output);
var seen:integer;
function total(n:integer):integer;
var t:integer;
begin if n=0 then total:=0 else begin seen:=seen+1; t:=total(n-1); total:=n+t end end;
begin seen:=0; writeln(total(60):1, ' ', (seen+1):1) end.
