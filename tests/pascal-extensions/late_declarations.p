program late_declarations;

{ Turbo Pascal allows a const, type or var part between the routines and
  after them; ISO 7185 allows none of these. }

var g: integer;

procedure setg;
begin
    g := 1
end;

const
    incr = 2;

procedure outer;
var i: integer;

    procedure inner;
    begin
        i := i + incr;
        writeln('inner ', i:1)
    end;

begin
    i := 10;
    inner;
    writeln('outer ', i:1)
end;

var h: integer;

begin
    g := 2;
    h := 3;
    setg;
    writeln('g ', g:1, ' h ', h:1);
    outer
end.
