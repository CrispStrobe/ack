MODULE aliases;
FROM SYSTEM IMPORT ADDRESS, SIZET, SSIZET;
FROM TestIO IMPORT testfinish;
VAR n, divisor, maxsigned: SIZET; s, zero: SSIZET;
BEGIN
  IF (SIZE(SIZET) # SIZE(ADDRESS)) OR (SIZE(SSIZET) # SIZE(ADDRESS))
    THEN testfinish(2) END;
  n := MAX(SIZET);
  divisor := 2; maxsigned := MAX(SSIZET);
  IF n DIV divisor # maxsigned THEN testfinish(2) END;
  s := -1;
  zero := 0;
  IF s >= zero THEN testfinish(2) END;
  testfinish(0)
END aliases.
