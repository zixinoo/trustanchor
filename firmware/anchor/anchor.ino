/*
 * TrustAnchor UWB anchor skeleton (ESP32 + DW3000).
 *
 * Emits one JSON line per successful range measurement:
 *   {"v":1,"tag":"T1","d":123.4,"t":1699999999000,"seq":42}
 *
 * Required before flash:
 *   1. Install a DW3000 DS-TWR library (e.g. ESP32 UWB / dw3000 driver).
 *   2. Implement do_range() to return centimetres for a target tag id.
 *   3. Set the three tag addresses / IDs at provisioning.
 *
 * The host never trusts RSSI; it only trusts the TWR distance in "d".
 * TWR handshake timing is what resists relay attacks: a relayed signal adds
 * latency and therefore inflates the computed distance.
 */

#include <ArduinoJson.h>

#define NUM_TAGS 3
#define RANGE_INTERVAL_MS 200

static const char* TAGS[NUM_TAGS] = {"T1", "T2", "T3"};
static uint32_t seq[NUM_TAGS] = {0, 0, 0};
static unsigned long last_cycle = 0;

// Replace with your DW3000 driver's TWR result, in centimetres.
// Return -1 when the tag did not answer.
float do_range(const char* tag_id) {
  (void)tag_id;
  return -1.0f;  // TODO: call DW3000 DS-TWR here
}

void setup() {
  Serial.begin(115200);
  // TODO: init DW3000 SPI + antenna calibration
}

void loop() {
  if (millis() - last_cycle < RANGE_INTERVAL_MS) return;
  last_cycle = millis();

  for (int i = 0; i < NUM_TAGS; i++) {
    float cm = do_range(TAGS[i]);
    if (cm < 0.0f) continue;  // a missed range is NOT presence evidence

    StaticJsonDocument<128> doc;
    doc["v"] = 1;
    doc["tag"] = TAGS[i];
    doc["d"] = cm;
    doc["t"] = millis();
    doc["seq"] = seq[i]++;
    serializeJson(doc, Serial);
    Serial.println();
  }
}
