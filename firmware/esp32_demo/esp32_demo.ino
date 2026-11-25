#include <WiFi.h>
#include <WebServer.h>
WebServer server(80);
unsigned long requests = 0;
String status() {
  return String("{\"device\":\"esp32-demo\",\"uptime_ms\":") + millis() +
    ",\"free_heap\":" + ESP.getFreeHeap() + ",\"http_requests\":" + requests +
    ",\"clients\":" + WiFi.softAPgetStationNum() + "}";
}
void setup() {
  Serial.begin(115200);
  WiFi.mode(WIFI_AP);
  if (!WiFi.softAP("IoT-IDS-ESP32", "iotdemo32")) {
    Serial.println("ERROR: AP start failed");
    return;
  }
  server.on("/", []() {
    requests++;
    server.send(200, "text/html", "<!doctype html><meta name='viewport' content='width=device-width'><title>ESP32 IoT Demo</title><h1>ESP32 IoT Demo</h1><p>Real device telemetry. IDS inference runs separately on PC.</p><pre id='s'></pre><script>async function tick(){document.getElementById('s').textContent=JSON.stringify(await(await fetch('/telemetry')).json(),null,2)}setInterval(tick,2000);tick()</script>");
  });
  server.on("/telemetry", []() { requests++; server.send(200, "application/json", status()); });
  server.onNotFound([]() { requests++; server.send(404, "text/plain", "Not found"); });
  server.begin();
  Serial.println("READY SSID=IoT-IDS-ESP32 PASSWORD=iotdemo32 HTTP=http://192.168.4.1");
}
void loop() {
  server.handleClient();
  static unsigned long previous = 0;
  if (millis() - previous >= 2000) { previous = millis(); Serial.println(status()); }
  delay(2);
}
