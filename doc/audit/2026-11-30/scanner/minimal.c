#include <stdio.h>
#include <string.h>
extern int ack_test_scan(const char *, const char *, ...);
int main(void) {
    char text[603], marker = '?';
    unsigned value = 999;
    int count = -1, result;
    memset(text, '0', 600);
    strcpy(text + 600, "1Z");
    result = ack_test_scan(text, "%u%n%c", &value, &count, &marker);
    printf("result=%d value=%u count=%d next=%c\n", result, value, count, marker);
    return result != 2 || value != 1 || count != 601 || marker != 'Z';
}
