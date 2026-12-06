program p(output);
label 9;
procedure bail; begin writeln('in'); goto 9; writeln('never') end;
begin bail; writeln('skipped');
9: writeln('out')
end.
