; A macro without ENDM must be an error, not swallow the rest of the source.
 ORG 0
 DB 1
EMIT MACRO VALUE
 DB VALUE
 END
