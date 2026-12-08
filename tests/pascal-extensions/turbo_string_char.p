program turbostringchar(output);

{ Non-constant char variables in Turbo Pascal string operations:
  concatenation (left, right, both), assignment, comparison, and
  truncating string value parameters. }

type
    str5 = string[5];

var
    s, t: string;
    s5: str5;
    c, d: char;

function check5(x: str5): boolean;
begin
    check5 := (x = 'zab12') and (length(x) = 5)
end;

begin
    c := 'b';
    d := 'z';
    s := 'a';
    s := s + c;
    t := d + s;
    if (s <> 'ab') or (t <> 'zab') or (c + d <> 'bz') then
        writeln('FAIL concat');
    if not ((s = 'ab') and (c = 'b') and ('b' = c)) then
        writeln('FAIL compare');
    s := c;
    if (s <> c) or (length(s) <> 1) then
        writeln('FAIL assign');
    s5 := t + c + d + '99';
    if (s5 <> 'zabbz') or not check5(t + '12345') then
        writeln('FAIL param');
    writeln('ACK Turbo string char ok')
end.
