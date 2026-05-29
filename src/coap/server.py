"""
Module 1 Assignment — Task 2.1
CoAP Sensor Resource Server

Complete all TODO sections. The resource classes must match the
URIs and behaviours listed in the assignment spec.

Run with:  python -m src.coap.server
"""

import asyncio
import json
import logging
import random
from datetime import datetime, timezone

import aiocoap
import aiocoap.resource as resource
from aiocoap import Code, Message

logging.basicConfig(level=logging.INFO, format="%(asctime)s  %(levelname)-8s  %(message)s")
log = logging.getLogger(__name__)

# ── Sensor simulation helpers ─────────────────────────────────────────────────

SENSOR_CONFIG = {
    "temperature": {"unit": "C",    "base": 70.0, "noise": 3.0},
    "vibration":   {"unit": "mm/s", "base": 1.2,  "noise": 0.3},
    "power":       {"unit": "kW",   "base": 45.0, "noise": 5.0},
}

def _sim(sensor: str) -> dict:
    cfg = SENSOR_CONFIG[sensor]
    return {
        "value": round(cfg["base"] + random.gauss(0, cfg["noise"]), 3),
        "unit":  cfg["unit"],
        "ts":    datetime.now(timezone.utc).isoformat(),
    }

def _json(data: dict) -> bytes:
    return json.dumps(data).encode()


# ── Observable Sensor Resource ────────────────────────────────────────────────

class SensorResource(resource.ObservableResource):
    """
    An observable CoAP resource that represents a single sensor on a line.
    """

    def __init__(self, line: str, sensor_type: str):
        super().__init__()
        self.line        = line
        self.sensor_type = sensor_type
        self._reading    = _sim(sensor_type)
        asyncio.ensure_future(self._update_loop())

    async def _update_loop(self) -> None:
        while True:
            await asyncio.sleep(5)
            self._reading = _sim(self.sensor_type)
            log.info(f"[{self.line}/{self.sensor_type}] updated: {self._reading['value']} {self._reading['unit']}")
            self.updated_state()

    async def render_get(self, request: Message) -> Message:
        payload = _json(self._reading)
        return Message(
            code=Code.CONTENT,
            payload=payload,
            content_format=50,
        )


# ── Actuator Resource ─────────────────────────────────────────────────────────

class ActuatorResource(resource.Resource):
    """
    A CoAP resource representing a controllable fan actuator.
    """

    def __init__(self):
        super().__init__()
        self._state = "OFF"

    async def render_get(self, request: Message) -> Message:
        payload = _json({"state": self._state})
        return Message(
            code=Code.CONTENT,
            payload=payload,
            content_format=50,
        )

    async def render_put(self, request: Message) -> Message:
        try:
            data = json.loads(request.payload)
            new_state = data.get("state", "").upper()
            if new_state not in ("ON", "OFF"):
                raise ValueError("state must be ON or OFF")
            self._state = new_state
            log.info(f"Fan actuator set to {self._state}")
            return Message(
                code=Code.CHANGED,
                payload=_json({"state": self._state}),
                content_format=50,
            )
        except Exception as e:
            log.warning(f"Bad actuator PUT request: {e}")
            return Message(
                code=Code.BAD_REQUEST,
                payload=str(e).encode(),
            )


# ── Block-wise Manifest Resource ──────────────────────────────────────────────

class ManifestResource(resource.Resource):
    """
    A large resource that triggers CoAP Block2 transfer.
    Returns a firmware manifest >= 3072 bytes.
    """

    async def render_get(self, request: Message) -> Message:
        entries = []
        for i in range(50):
            entries.append({
                "id":          f"sensor-fw-{i:03d}",
                "component":   random.choice(["temperature", "vibration", "power"]),
                "line":        random.choice(["line1", "line2"]),
                "version":     f"{random.randint(1,3)}.{random.randint(0,9)}.{random.randint(0,20)}",
                "checksum":    "sha256:" + "".join(random.choices("0123456789abcdef", k=64)),
                "size_bytes":  random.randint(4096, 131072),
                "released_at": datetime.now(timezone.utc).isoformat(),
                "url":         f"coap://firmware.smartfactory.internal/fw/sensor-fw-{i:03d}.bin",
                "mandatory":   random.choice([True, False]),
                "notes":       f"Patch for sensor unit {i:03d}. Improves temperature calibration accuracy and reduces noise floor by approximately 12 percent.",
            })

        manifest = {
            "schema_version": "1.0",
            "generated_at":   datetime.now(timezone.utc).isoformat(),
            "factory":        "SmartFactory-Inc",
            "total_entries":  len(entries),
            "entries":        entries,
        }

        payload = _json(manifest)
        log.info(f"Manifest requested — payload size: {len(payload)} bytes")
        assert len(payload) >= 3072, f"Manifest too small: {len(payload)} bytes"

        return Message(
            code=Code.CONTENT,
            payload=payload,
            content_format=50,
        )


# ── Resource Tree & Server Setup ──────────────────────────────────────────────

async def build_server() -> aiocoap.Context:
    """Build the CoAP resource tree and create the server context."""
    root = resource.Site()

    root.add_resource(['factory', 'line1', 'temperature'], SensorResource('line1', 'temperature'))
    root.add_resource(['factory', 'line1', 'vibration'],   SensorResource('line1', 'vibration'))
    root.add_resource(['factory', 'line1', 'power'],       SensorResource('line1', 'power'))
    root.add_resource(['factory', 'line2', 'temperature'], SensorResource('line2', 'temperature'))
    root.add_resource(['actuator', 'line1', 'fan'],        ActuatorResource())
    root.add_resource(['factory', 'manifest'],             ManifestResource())

    root.add_resource(['.well-known', 'core'],
                      resource.WKCResource(root.get_resources_as_linkheader))

    context = await aiocoap.Context.create_server_context(root, bind=("127.0.0.1", 5683))
    return context


async def main() -> None:
    context = await build_server()
    log.info("CoAP server running on coap://localhost:5683")
    log.info("Resources: /factory/line{1,2}/{temperature,vibration,power}, /actuator/line1/fan, /factory/manifest")
    await asyncio.get_event_loop().create_future()


if __name__ == "__main__":
    asyncio.run(main())