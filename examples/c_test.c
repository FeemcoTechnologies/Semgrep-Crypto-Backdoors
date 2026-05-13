#include <stdio.h>
#include <stdlib.h>
#include <fcntl.h>
#include <unistd.h>

int main() {
    unsigned char key[32] = {1,2,3};
    int fd = open("/proc/self/mem", O_RDONLY);
    write(fd, key, 32); // memory dump
    printf("%s", key);  // logging sensitive data
}
