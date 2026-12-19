// Copy to Protocol.h and replace the example MACs with your device addresses.
// Keep the shared addresses and command codes in sync with Protocol.json.
#ifndef PROTOCOL_H
#define PROTOCOL_H

#include <cstdint>

#define CODE_TURN_ON 0x01
#define CODE_TURN_OFF 0x02
#define MAC_CORNER_LAMP "02:00:00:00:00:02"

uint8_t MAC_TRANSMITTER[6] = {0x02, 0x00, 0x00, 0x00, 0x00, 0x01};

#endif
