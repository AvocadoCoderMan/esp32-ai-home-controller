// USB serial bridge for one-byte ESP-NOW commands.
#include <Arduino.h>
#include <WiFi.h>
#include <esp_now.h>
#include <esp_idf_version.h>
#include "command.h"

bool ready = false;

// Keep the serial output out of the Wi-Fi callback.
struct Reply {
    uint8_t mac[6];
    uint8_t payload[250];
    int length;
};
QueueHandle_t replies;

#if ESP_IDF_VERSION_MAJOR >= 5
void onReceive(const esp_now_recv_info_t *info, const uint8_t *data, int length) {
    const uint8_t *mac = info ? info->src_addr : nullptr;
#else
void onReceive(const uint8_t *mac, const uint8_t *data, int length) {
#endif
    Reply reply;
    if (!mac || !data || length < 1 || static_cast<size_t>(length) > sizeof(reply.payload)) return;
    memcpy(reply.mac, mac, 6);
    memcpy(reply.payload, data, length);
    reply.length = length;
    xQueueSend(replies, &reply, 0);
}

void setup() {
    Serial.begin(115200);
    replies = xQueueCreate(4, sizeof(Reply));
    if (!replies || !WiFi.mode(WIFI_STA)) {
        Serial.println("Bridge setup failed");
        return;
    }
    WiFi.disconnect();
    WiFi.setTxPower(WIFI_POWER_8_5dBm);
    if (esp_now_init() != ESP_OK || esp_now_register_recv_cb(onReceive) != ESP_OK) {
        Serial.println("ESP-NOW setup failed");
        return;
    }
    ready = true;
}

void forwardCommand(const char *line, size_t length) {
    uint8_t target[6], code;
    if (!parseCommand(line, length, target, code)) { // check valid mac/command and overwrite target/code to binary
        Serial.println("Invalid MAC or command code");
        return;
    }

    if (!esp_now_is_peer_exist(target)) {
        esp_now_peer_info_t peer = {};
        memcpy(peer.peer_addr, target, 6);
        if (esp_now_add_peer(&peer) != ESP_OK) {
            Serial.println("Could not register ESP-NOW peer");
            return;
        }
    }
    if (esp_now_send(target, &code, sizeof(code)) != ESP_OK) {
        Serial.println("Could not queue ESP-NOW command");
    }
}

void loop() {
    if (!ready) {
        delay(1000);
        return;
    }

    static char line[22];  // 17 MAC characters, separator, 3 digits, optional CR
    static size_t length = 0;
    static bool overflow = false;
    while (Serial.available()) { // send command to devices
        int c = Serial.read();
        if (c < 0) break;
        if (c == '\n') {
            if (overflow) {
                Serial.println("Serial command too long");
            }
            else {
                if (length && line[length - 1] == '\r') --length;
                forwardCommand(line, length);
            }
            length = 0;
            overflow = false;
        }
        else if (length < sizeof(line)) {
            line[length++] = static_cast<char>(c);
        }
        else {
            // Discard the whole line so a valid-looking suffix can't run.
            overflow = true;
        }
    }

    Reply reply;
    if (xQueueReceive(replies, &reply, 0)) {
        for (int i = 0; i < 6; ++i) Serial.printf("%02X%c", reply.mac[i], i < 5 ? ':' : '|');
        Serial.write(reply.payload, reply.length);
        Serial.println();
    }
    delay(1);
}
