program turbostring;

{ Turbo Pascal strings: declaration, assignment with truncation,
  length, comparison, concatenation, write and element access. }

type
    short = string[5];

var
    s: short;
    t: string;
    i: integer;

begin
    s := 'abcdefgh';
    writeln(s);
    writeln(length(s):1);
    s := 'ab';
    writeln(s, '.', length(s):1);
    t := s + 'cd';
    writeln(t);
    writeln(length(t):1);
    writeln(s = 'ab', ' ', s < 'ac', ' ', s = t, ' ', t > s);
    writeln(s[1], s[2]);
    writeln(ord(s[0]):1);
    s[1] := 'X';
    writeln(s);
    writeln(length('hello'):1);
    writeln(length(''):1);
    t := '';
    writeln('[', t, ']', length(t):1)
end.
