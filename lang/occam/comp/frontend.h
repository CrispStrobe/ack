/* Shared interfaces for the Occam frontend. */
#ifndef OCCAM_FRONTEND_H
#define OCCAM_FRONTEND_H

#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>

/* Occam values are the target's 32-bit long, including on an LP64 host. */
static inline long ocm_integer(uint32_t value)
{
    return value <= INT32_MAX ? (long)value : -1L - (long)(UINT32_MAX - value);
}

void report(const char *fmt, ...);
void warning(const char *fmt, ...);
void fatal(const char *fmt, ...);
void init_builtins(void);
int keyword(char *str);
char *lowerupper(char *str);
char *keyname(int key);
int scanner(void);
void occam(void);
int char_constant(char *s);
int character(char **s);
int indentation(char *s);
int hextoint(int c);
void set_line_file(char *line);
int set_file(char *file);
long number(char *s);
long hex_number(char *s);
char *string(char *s);

#endif
