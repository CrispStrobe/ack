program textfiles;

{ Turbo Pascal text files: assign, rewrite, writeln, close, assign, reset,
  readln into a string, eof, and truncation when the line is too long. }

var
    f: text;
    s: string[40];
    t: string[5];
    i: integer;

begin
    assign(f, 'pascal-ext-text.tmp');
    rewrite(f);
    writeln(f, 'alpha');
    writeln(f, 'beta ', 42:1);
    close(f);
    assign(f, 'pascal-ext-text.tmp');
    reset(f);
    i := 0;
    while not eof(f) do
    begin
        readln(f, s);
        i := i + 1;
        writeln(i:1, ': ', s)
    end;
    close(f);
    assign(f, 'pascal-ext-text.tmp');
    rewrite(f);
    writeln(f, 'abcdefghij');
    close(f);
    assign(f, 'pascal-ext-text.tmp');
    reset(f);
    readln(f, t);
    writeln('[', t, '] ', length(t):1);
    close(f);
    close(f)
end.
