"""
Module 1 Assignment — Task 1.2
MQTT Wildcard Subscriber

Complete all TODO sections. Do not modify the function signatures.
"""

import json
import logging
import time
from collections import defaultdict
from datetime import datetime, timezone
from typing import Any

import paho.mqtt.client as mqtt

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger(__name__)

# ── Configuration ─────────────────────────────────────────────────────────────
BROKER_HOST  = "localhost"
BROKER_PORT  = 1883
CLIENT_ID    = "smartfactory-subscriber-001"

TOPIC_ALL        = "factory/#"
TOPIC_TEMP       = "factory/+/temperature"

CRITICAL_TEMP    = 85.0
SUMMARY_INTERVAL = 30   # seconds


class SmartFactorySubscriber:
    """Subscribes to SmartFactory sensor topics and processes incoming data."""

    def __init__(self, broker_host: str = BROKER_HOST, broker_port: int = BROKER_PORT):
        self.broker_host  = broker_host
        self.broker_port  = broker_port
        self._client      = mqtt.Client(client_id=CLIENT_ID, clean_session=False)
        self._msg_counts: dict[str, int] = defaultdict(int)
        self._last_summary = time.time()
        self._alerts_fired = 0

        self._client.on_connect = self.on_connect
        self._client.on_message = self.on_message

    # ── Connection ─────────────────────────────────────────────────────────────

    def on_connect(self, client, userdata, flags: dict, rc: int) -> None:
        if rc == 0:
            log.info("Connected to broker")
            client.subscribe(TOPIC_ALL, qos=1)
            client.subscribe(TOPIC_TEMP, qos=2)
        else:
            log.error(f"Connection failed: {rc}")

    # ── Message Handling ───────────────────────────────────────────────────────

    def on_message(self, client, userdata, msg: mqtt.MQTTMessage) -> None:
        self._msg_counts[msg.topic] += 1
        try:
            payload = json.loads(msg.payload)
        except Exception:
            payload = msg.payload.decode()
        self._print_message(msg, payload)
        if msg.topic.endswith("/temperature"):
            self._check_temperature_alert(msg.topic, payload)
        if time.time() - self._last_summary >= SUMMARY_INTERVAL:
            self._print_summary()
            self._last_summary = time.time()

    def _print_message(self, msg: mqtt.MQTTMessage, payload: Any) -> None:
        ts = datetime.now(timezone.utc).strftime("%H:%M:%S")
        if isinstance(payload, dict) and "value" in payload:
            val = f"{payload['value']} {payload.get('unit', '')}".strip()
        else:
            val = str(payload)
        print(f"[{ts}] {msg.topic}  val={val}  QoS={msg.qos}  retain={bool(msg.retain)}")

    def _check_temperature_alert(self, topic: str, payload: Any) -> None:
        if isinstance(payload, dict) and payload.get("value", 0) > CRITICAL_TEMP:
            self._alerts_fired += 1
            ts = payload.get("timestamp", datetime.now(timezone.utc).isoformat())
            print(f"╔══════════════════════════════════════╗")
            print(f"║  ⚠ CRITICAL ALERT — {topic}")
            print(f"║  Temperature: {payload['value']}°C  (threshold: {CRITICAL_TEMP}°C)")
            print(f"║  Time: {ts}")
            print(f"╚══════════════════════════════════════╝")

    def _print_summary(self) -> None:
        print("── Message Summary ──────────────────────")
        for topic, count in self._msg_counts.items():
            print(f"  {topic:<50}  {count:>6} msgs")
        total = sum(self._msg_counts.values())
        print(f"  Total: {total} messages  |  Alerts fired: {self._alerts_fired}")
        print("─────────────────────────────────────────")

    # ── Run ────────────────────────────────────────────────────────────────────

    def run(self) -> None:
        """Connect and block until interrupted."""
        self._client.connect(self.broker_host, self.broker_port, keepalive=60)
        log.info("Listening for messages (Ctrl-C to stop)")
        try:
            self._client.loop_forever()
        except KeyboardInterrupt:
            log.info("Subscriber stopped")
        finally:
            self._client.disconnect()


# ── Entry point ───────────────────────────────────────────────────────────────
if __name__ == "__main__":
    sub = SmartFactorySubscriber()
    sub.run()