{ A separately compiled Pascal module. No program startup or static link. }
function adjust(var value: integer; delta: integer): integer;
begin
    if (delta < -10) or (delta > 10) then
        adjust := -3
    else
    begin
        value := value + delta;
        adjust := 0
    end
end;
