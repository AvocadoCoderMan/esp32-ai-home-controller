#pragma once

#include <cstddef>
#include <cstdint>

inline int hexDigit(char c) {
    if (c >= '0' && c <= '9') return c - '0';
    if (c >= 'a' && c <= 'f') return c - 'a' + 10;
    if (c >= 'A' && c <= 'F') return c - 'A' + 10;
    return -1;
}

// Parse exactly AA:BB:CC:DD:EE:FF|0 through AA:BB:CC:DD:EE:FF|255.
inline bool parseCommand(const char *line, size_t length, uint8_t mac[6], uint8_t &code) {
    if (length < 19 || length > 21 || line[17] != '|') return false;

    bool allZero = true;
    for (int i = 0; i < 6; ++i) {
        if (i > 0 && line[3 * i - 1] != ':') return false;
        int high = hexDigit(line[3 * i]);
        int low = hexDigit(line[3 * i + 1]);
        if (high < 0 || low < 0) return false;
        mac[i] = (high << 4) | low;
        if (mac[i] != 0) allZero = false;
    }
    // Only send to individual devices, never a group or broadcast address.
    if (allZero || (mac[0] & 1)) return false;

    int value = 0;
    for (size_t i = 18; i < length; ++i) {
        if (line[i] < '0' || line[i] > '9') return false;
        value = value * 10 + (line[i] - '0');
    }
    if (value > 255) return false;
    code = static_cast<uint8_t>(value);
    return true;
}
