program compoundassign;

{ Turbo Pascal compound assignment: += -= *=, with the designator read
  once, for the ordinal, real and string types. }

var i: integer;
    l: longint;
    r: real;
    s: string[8];
    st: array [1..3] of integer;

begin
    i := 10;
    i += 5;
    writeln('i ', i:1);
    i -= 3;
    writeln('i ', i:1);
    i *= 2;
    writeln('i ', i:1);
    l := 100000;
    l += 1;
    writeln('l ', l:1);
    r := 1.5;
    r += 0.25;
    writeln('r ', r:6:3);
    r *= 2.0;
    writeln('r ', r:6:3);
    s := 'ab';
    s += 'cd';
    writeln('[', s, ']');
    s += 'efghijkl';
    writeln('[', s, ']');
    st[2] := 7;
    st[2] += 5;
    writeln('st ', st[2]:1)
end.
