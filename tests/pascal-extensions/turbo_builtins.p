program turbobuiltins;

{ Turbo Pascal predefined routines that do not need a string result type:
  random, randomize, sizeof, the integer subranges, copy, pos, delete,
  insert, upcase, inttostr, str, val, paramcount and write of an
  enumerated value. }

type
    colour = (red, green, blue);

var
    c: colour;
    s: string[20];
    i, code: integer;
    r: real;
    b: byte;
    w: word;
    sh: shortint;
    lw: longword;

begin
    randomize;
    r := random;
    writeln('real in range: ', (r >= 0.0) and (r < 1.0));
    i := random(1);
    writeln('random(1): ', i:1);
    for i := 1 to 20 do
    begin
        b := random(10);
        if (b < 0) or (b > 9) then writeln('out of range')
    end;
    b := 200; w := 60000; sh := -100; lw := 1000000;
    writeln(b:1, ' ', w:1, ' ', sh:1, ' ', lw:1);
    writeln(sizeof(integer):1, ' ', sizeof(byte):1, ' ', sizeof(char):1,
            ' ', sizeof(shortint):1);
    s := inttostr(-12345);
    writeln('[', s, ']', length(s):1);
    s := copy('abcdefgh', 3, 4);
    writeln('[', s, ']');
    writeln(pos('cd', 'abcdef'):1, ' ', pos('zz', 'abcdef'):1);
    s := 'abcdefgh';
    delete(s, 2, 3);
    writeln('[', s, ']');
    s := 'abc';
    insert('XY', s, 2);
    writeln('[', s, ']');
    writeln(upcase('q'), upcase('Q'), upcase('1'));
    s := '';
    str(-42, s);
    writeln('[', s, ']');
    val('  99 ', i, code);
    writeln(i:1, ' ', code:1);
    val('12x', i, code);
    writeln(i:1, ' ', code:1);
    writeln(paramcount:1);
    c := blue;
    writeln(ord(c):1);
    writeln(c:1)
end.
