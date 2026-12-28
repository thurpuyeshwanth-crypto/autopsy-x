#include <stdio.h>

int main(int argc, char **argv) {
    FILE *in = fopen(argv[1], "r");
    int c = fgetc(in);
    return c == EOF;
}
