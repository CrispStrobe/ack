program sets(output);
type color = (red, green, blue);
var chars: set of char;
    colors: set of color;
    flags: set of boolean;
    c: char;
    ok: boolean;
begin
    chars := ['a'..'c', 'e', 'z'..'x'];
    ok := ('a' in chars) and ('b' in chars) and ('c' in chars)
        and ('e' in chars) and not ('d' in chars)
        and not ('x' in chars) and not ('z' in chars);
    c := 'q';
    chars := [c, 'r'];
    ok := ok and ('q' in chars) and ('r' in chars) and not ('a' in chars);
    colors := [red, blue];
    ok := ok and (red in colors) and (blue in colors)
        and not (green in colors);
    flags := [false..true];
    ok := ok and (false in flags) and (true in flags);
    chars := [];
    ok := ok and not ('q' in chars);
    if ok then writeln('ACK Pascal sets ok')
    else writeln('ACK Pascal sets failed')
end.
