#include <WiFi.h>

// Isolated lab: PC joins this AP; USB carries commands, Wi-Fi carries packets.
IPAddress gateway;
String mode;
unsigned int remaining = 0, sequence = 0;
unsigned long nextSend = 0;
unsigned int gapMs = 1000, portOffset = 0;

void setup() {
  Serial.begin(115200);
  Serial.setTimeout(100);
  WiFi.mode(WIFI_AP);
  WiFi.softAP("IoT-IDS-ESP32", "iotdemo32");
  Serial.println("READY esp32-gateway-v3 AP=192.168.4.1 COMMAND=RUN <pc-ip> <scenario> <count> [gap-ms] [port-offset]");
}

void loop() {
  if (Serial.available()) {
    String command = Serial.readStringUntil('\n');
    char address[32], scenario[16];
    unsigned int count, requestedGap = 0, offset = 0;
    int fields = sscanf(command.c_str(), "RUN %31s %15s %u %u %u", address, scenario, &count, &requestedGap, &offset);
    if (fields >= 3 &&
        gateway.fromString(address) && gateway[0] == 192 && gateway[1] == 168 &&
        gateway[2] == 4 && gateway[3] > 1 && gateway[3] < 255 &&
        count >= 1 && count <= 100 &&
        (fields < 4 || (requestedGap >= 20 && requestedGap <= 10000)) && offset < 20 &&
        (String(scenario) == "normal" || String(scenario) == "burst" || String(scenario) == "scan" || String(scenario) == "unavailable" ||
         String(scenario) == "multiservice" || String(scenario) == "healthcheck" || String(scenario) == "openscan" || String(scenario) == "slow_scan")) {
      mode = scenario; remaining = count; sequence = 0; nextSend = millis();
      gapMs = fields >= 4 ? requestedGap : (mode == "normal" ? 1000 : 50);
      portOffset = offset;
      Serial.println("START " + mode + " count=" + String(count));
    } else {
      Serial.println("ERROR invalid command (isolated AP subnet only, count 1..100)");
    }
  }
  if (remaining && (long)(millis() - nextSend) >= 0) {
    WiFiClient client;
    uint16_t port = (mode == "scan" || mode == "slow_scan") ? 18081 + (sequence + portOffset) % 20 :
                    (mode == "unavailable" ? 18081 + portOffset :
                     (mode == "multiservice" || mode == "openscan" ? 18101 + (sequence + portOffset) % 4 :
                      (mode == "healthcheck" ? 18101 + portOffset % 4 : 18080)));
    unsigned long started = millis();
    bool connected = client.connect(gateway, port, 350);
    bool replied = false;
    if (connected && (mode == "normal" || mode == "burst" || mode == "multiservice")) {
      String body = "{\"device\":\"esp32\",\"sequence\":" +
                    String(sequence) + ",\"uptime_ms\":" + String(millis()) +
                    ",\"free_heap\":" + String(ESP.getFreeHeap()) + "}";
      client.print("POST /telemetry HTTP/1.1\r\nHost: " + gateway.toString() +
                   "\r\nConnection: close\r\nContent-Type: application/json\r\nContent-Length: " +
                   String(body.length()) + "\r\n\r\n" + body);
      while (client.connected() && millis() - started < 1500) {
        while (client.available()) { client.read(); replied = true; }
        delay(1);
      }
    }
    client.stop();
    Serial.printf("SENT mode=%s seq=%u port=%u connected=%d replied=%d duration_ms=%lu\n",
                  mode.c_str(), sequence, port, connected, replied, millis() - started);
    remaining--; sequence++;
    nextSend = millis() + gapMs;
    if (!remaining) Serial.println("DONE " + mode);
  }
  delay(2);
}
