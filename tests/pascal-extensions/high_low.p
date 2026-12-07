program highlow;

{ Turbo Pascal high() and low() of arrays, strings, subranges,
  enumerations and the predefined ordinal types. }

type
    vec = array [1..10] of integer;
    matrix = array [0..3, 'a'..'c'] of integer;
    colour = (red, green, blue);
    small = 1..7;

var
    v: vec;
    m: matrix;
    s: string[33];
    c: colour;
    k: small;

begin
    writeln(high(v):1, low(v):1);
    writeln(high(m):1, low(m):1);
    writeln(high(s):1, low(s):1);
    writeln(high(colour):1, low(colour):1);
    writeln(high(small):1, low(small):1);
    writeln(high(boolean):1, low(boolean):1);
    writeln(high(char):1, low(char):1);
    writeln(high(integer):1, low(integer):1);
    c := green;
    writeln(high(c):1, low(c):1);
    k := 4;
    writeln(high(k):1, low(k):1);
    for k := low(k) to high(k) do write(ord(k):1);
    writeln
end.
