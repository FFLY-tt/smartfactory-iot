"""
Module 1 Assignment — Task 2.2
CoAP Observer Client

Complete all TODO sections.

Run with:  python -m src.coap.observer
"""

import asyncio
import json
import logging
from datetime import datetime, timezone

import aiocoap
from aiocoap import Message, Code

logging.basicConfig(level=logging.INFO, format="%(asctime)s  %(levelname)-8s  %(message)s")
log = logging.getLogger(__name__)

SERVER_BASE = "coap://localhost"
OBSERVE_DURATION = 60   # seconds before clean deregister


class FactoryObserver:
    """Observes CoAP sensor resources and reassembles Block2 transfers."""

    def __init__(self):
        self._ctx = None
        self._last_seq: dict[str, int] = {}
        self._stale_count: dict[str, int] = {}

    # ── Setup ──────────────────────────────────────────────────────────────────

    async def start(self) -> None:
        """Create the aiocoap client context."""
        self._ctx = await aiocoap.Context.create_client_context()

    async def stop(self) -> None:
        """Clean up the context."""
        if self._ctx:
            await self._ctx.shutdown()

    # ── Observation ────────────────────────────────────────────────────────────

    async def observe_resource(self, uri: str) -> None:
        request = Message(code=Code.GET, uri=uri, observe=0)
        pr = self._ctx.request(request)

        try:
            # Get the first response (the initial ACK)
            response = await pr.response
            self._handle_notification(uri, response)

            # Then iterate over subsequent notifications for OBSERVE_DURATION seconds
            async def _collect():
                async for notification in pr.observation:
                    self._handle_notification(uri, notification)

            await asyncio.wait_for(_collect(), timeout=OBSERVE_DURATION)

        except asyncio.TimeoutError:
            pass
        finally:
            pr.observation.cancel()
            log.info(f"Deregistered from {uri}")

    def _handle_notification(self, uri: str, response: Message) -> None:
        seq = response.opt.observe

        if seq is None:
            # Not an observe notification (e.g. plain response)
            seq = 0

        last = self._last_seq.get(uri, -1)

        # Check for stale: wrap-around threshold at 2^23
        if last >= 0:
            diff = (seq - last) % (2 ** 24)
            is_stale = diff == 0 or diff > (2 ** 23)
            if is_stale:
                self._stale_count[uri] = self._stale_count.get(uri, 0) + 1
                log.warning(f"STALE notification on {uri}: seq={seq} <= last={last}")
                return

        self._last_seq[uri] = seq

        try:
            data = json.loads(response.payload)
            value = data.get("value", "?")
            unit = data.get("unit", "")
            ts = data.get("ts", datetime.now(timezone.utc).isoformat())
            log.info(f"[OBSERVE] {uri}  seq={seq}  val={value} {unit}  @ {ts}")
        except Exception:
            log.info(f"[OBSERVE] {uri}  seq={seq}  payload={response.payload!r}")

    # ── Block2 Transfer ────────────────────────────────────────────────────────

    async def fetch_manifest(self) -> None:
        uri = f"{SERVER_BASE}/factory/manifest"
        request = Message(code=Code.GET, uri=uri)
        response = await self._ctx.request(request).response

        payload = response.payload
        log.info(f"Manifest received: {len(payload)} bytes")

        try:
            data = json.loads(payload)
            entries = data.get("entries", data)
            count = len(entries) if isinstance(entries, list) else len(data)
            log.info(f"Firmware entries in manifest: {count}")
        except Exception as e:
            log.warning(f"Could not parse manifest JSON: {e}")

        log.info("Block2 transfer complete")

    # ── Run ────────────────────────────────────────────────────────────────────

    async def run(self) -> None:
        await self.start()
        try:
            uri1 = f"{SERVER_BASE}/factory/line1/temperature"
            uri2 = f"{SERVER_BASE}/factory/line2/temperature"

            log.info(f"Starting observations (duration={OBSERVE_DURATION}s)...")
            await asyncio.gather(
                self.observe_resource(uri1),
                self.observe_resource(uri2),
            )

            log.info("Observations complete. Fetching manifest...")
            await self.fetch_manifest()

            log.info("── Stale Notification Summary ──")
            for uri in (uri1, uri2):
                count = self._stale_count.get(uri, 0)
                log.info(f"  {uri}: {count} stale notifications")

        finally:
            await self.stop()


# ── Entry point ───────────────────────────────────────────────────────────────
if __name__ == "__main__":
    observer = FactoryObserver()
    asyncio.run(observer.run())