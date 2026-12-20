#include <cassert>
#include <cstring>
#include "../src/antenna/command.h"

int main() {
    uint8_t address[6], code;
    auto parse = [&](const char *line) {
        return parseCommand(line, strlen(line), address, code);
    };

    const uint8_t expected[] = {0x02, 0xab, 0xcd, 0x00, 0x10, 0xff};
    assert(parse("02:ab:CD:00:10:fF|1"));
    assert(memcmp(address, expected, 6) == 0 && code == 1);
    assert(parse("02:00:00:00:00:02|0") && code == 0);
    assert(parse("02:00:00:00:00:02|255") && code == 255);

    assert(!parse(""));
    assert(!parse("02:00:00:00:00:02|"));
    assert(!parse("02:00:00:00:00:02|256"));
    assert(!parse("02:00:00:00:00:02|-1"));
    assert(!parse("02:00:00:00:00:02|1x"));
    assert(!parse("02:00:00:00:00:02|0001"));
    assert(!parse("02:00:00:00:00:02:1"));
    assert(!parse("02:00:00:00:00:zz|1"));
    assert(!parse("02-00:00:00:00:02|1"));
    assert(!parse("00:00:00:00:00:00|1"));
    assert(!parse("FF:FF:FF:FF:FF:FF|1"));
    assert(!parse("01:00:00:00:00:01|1"));
}
