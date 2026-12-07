program resultname;

{ Turbo Pascal (FPC, Delphi): "result" is the function result inside a
  function, and may be read as well as assigned. }

var i: integer;

function fact(n: integer): integer;
begin
    if n <= 1 then
        result := 1
    else
        result := n * fact(n - 1)
end;

function sum(n: integer): integer;
begin
    result := 0;
    while n > 0 do
    begin
        result := result + n;
        n := n - 1
    end
end;

procedure outer;
var i: integer;

    function inner: integer;
    begin
        result := 10
    end;

begin
    i := inner;
    writeln('inner ', i:1)
end;

begin
    writeln('fact ', fact(5):1);
    writeln('sum ', sum(4):1);
    outer;
    i := 0;
    writeln('i ', i:1)
end.
