// The servo physically operates the corner lamp switch.
#include <Arduino.h>
#include <WiFi.h>
#include <esp_now.h>
#include <esp_idf_version.h>
#include <ESP32Servo.h>
#include "../../../lib/device_protocol/Protocol.h"

Servo myServo;
constexpr int servoPin = 9;
constexpr int lampOnAngle = 140;
constexpr int lampOffAngle = 90;
QueueHandle_t commands;
bool ready = false;

#if ESP_IDF_VERSION_MAJOR >= 5
void onReceive(const esp_now_recv_info_t *info, const uint8_t *data, int length) {
    const uint8_t *mac = info ? info->src_addr : nullptr;
#else
void onReceive(const uint8_t *mac, const uint8_t *data, int length) {
#endif
    if (!mac || !data || length != 1) return;
    if (memcmp(mac, MAC_TRANSMITTER, 6) != 0) return;
    if (data[0] != CODE_TURN_ON && data[0] != CODE_TURN_OFF) return;

    // Only the latest requested switch position matters.
    xQueueOverwrite(commands, data);
}

void setup() {
    Serial.begin(115200);
    commands = xQueueCreate(1, sizeof(uint8_t));
    if (!commands || !WiFi.mode(WIFI_STA)) {
        Serial.println("Lamp setup failed");
        return;
    }
    WiFi.disconnect();
    if (esp_now_init() != ESP_OK || esp_now_register_recv_cb(onReceive) != ESP_OK) {
        Serial.println("ESP-NOW setup failed");
        return;
    }

    ESP32PWM::allocateTimer(0);
    ESP32PWM::allocateTimer(1);
    ESP32PWM::allocateTimer(2);
    ESP32PWM::allocateTimer(3);
    myServo.setPeriodHertz(50);
    myServo.attach(servoPin, 600, 2550);
    if (!myServo.attached()) {
        Serial.println("Servo setup failed");
        return;
    }
    ready = true;
}

void loop() {
    if (!ready) {
        delay(1000);
        return;
    }
    uint8_t command;
    if (xQueueReceive(commands, &command, portMAX_DELAY)) {
        if (command == CODE_TURN_ON) myServo.write(lampOnAngle);
        if (command == CODE_TURN_OFF) myServo.write(lampOffAngle);
    }
}
