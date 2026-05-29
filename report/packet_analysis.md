# Module 1 Assignment — Packet Analysis
## Task 4: Wire-Level Protocol Annotation

---

## 4.2 MQTT Packet Annotations

### CONNECT Packet

| Field | Offset (bytes) | Raw Hex | Decoded Value |
|-------|---------------|---------|---------------|
| Frame type + flags (byte 1) | 0 | `10` | Type=CONNECT (0001), flags=0000 |
| Remaining length (byte 2) | 1 | `45` | 69 bytes |
| Protocol name length | 2–3 | `00 04` | 4 |
| Protocol name | 4–7 | `4D 51 54 54` | "MQTT" |
| Protocol version | 8 | `04` | 4 (MQTT v3.1.1) |
| Connect flags | 9 | `2C` | See breakdown below |
| Keep-alive | 10–11 | `00 3C` | 60 seconds |
| Client ID length | 12–13 | `00 1A` | 26 |
| Client ID | 14–39 | `73 6D 61 72 74 …` | "smartfactory-publisher-001" |

**Connect Flags byte breakdown (`0x2C` = `0010 1100`):**

| Bit | Name | Value | Meaning |
|-----|------|-------|---------|
| 7 | Username flag | 0 | Username not present in payload |
| 6 | Password flag | 0 | Password not present in payload |
| 5 | Will retain | 1 | LWT message will be retained by broker |
| 4–3 | Will QoS | 01 | Will QoS = 1 (At least once) |
| 2 | Will flag | 1 | LWT configured (topic: factory/line1/status, payload: offline) |
| 1 | Clean session | 0 | Persistent session — broker retains subscriptions on reconnect |
| 0 | Reserved | 0 | — |

---

### QoS 1 PUBLISH Packet

| Field | Offset (bytes) | Raw Hex | Decoded Value |
|-------|---------------|---------|---------------|
| Fixed header byte 1 | 0 | `32` | Type=PUBLISH(0011), DUP=0, QoS=01, RETAIN=0 |
| Remaining length | 1 | `A3` | 163 bytes |
| Topic length | 2–3 | `00 19` | 25 |
| Topic string | 4–28 | `66 61 63 74 6F 72 79 …` | "factory/line1/temperature" |
| Packet Identifier | 29–30 | `2C 49` | 11337 |
| Payload | 31–… | `7B 22 6C 69 6E 65 …` | {"line": "line1", "sensor": "temperature", "value": 69.992, "unit": "C", "seq": 1} |

**Fixed header byte 1 bit expansion (`0x32` = `0011 0010`):**

| Bits 7–4 (packet type) | Bit 3 (DUP) | Bits 2–1 (QoS) | Bit 0 (RETAIN) |
|------------------------|-------------|----------------|----------------|
| `0011` = PUBLISH (3)  | `0` = not duplicate | `01` = QoS 1 | `0` = not retained |

---

### PUBACK Packet

| Field | Offset | Raw Hex | Decoded Value |
|-------|--------|---------|---------------|
| Fixed header | 0 | `40` | Type=PUBACK (0100), Reserved=0000 |
| Remaining length | 1 | `02` | 2 bytes |
| Packet Identifier | 2–3 | `2C 49` | 11337 |

**Packet Identifier match:** PUBLISH PKT ID = 11337 ; PUBACK PKT ID = 11337 ; **Match? YES ✓**

---

## 4.3 CoAP Packet Annotations

### CON GET Request

```
Bytes: 42  01  E1 6A  BA B8  39 6C 6F …
       [Hdr][Code][MID  ][Token][Options...]
```

| Field | Bits/Bytes | Raw Value | Decoded Value |
|-------|-----------|-----------|---------------|
| Version (bits 7–6) | 2 bits | `01` | 1 (always 1 per RFC 7252) |
| Type (bits 5–4) | 2 bits | `00` | 0 = CON (Confirmable) |
| TKL (bits 3–0) | 4 bits | `0010` | Token length = 2 |
| Code (byte 1) | 8 bits | `01` | 0.01 = GET |
| Message ID (bytes 2–3) | 16 bits | `E1 6A` | 57706 |
| Token (bytes 4–5) | 2 bytes | `BA B8` | 0xBAB8 |
| Option #1 Delta/Length | 4+4 bits | `39` | Delta=3 → Option#3 (Uri-Host), Length=9 |
| Option #1 Value | 9 bytes | `6C 6F 63 61 6C 68 6F 73 74` | "localhost" |
| Option #2 Delta/Length | 4+4 bits | `30` | Delta=3 → Option#6 (Observe), Length=0 |
| Option #2 Value | 0 bytes | — | 0 = Register observation |
| Option #3 Delta/Length | 4+4 bits | `57` | Delta=5 → Option#11 (Uri-Path), Length=7 |
| Option #3 Value | 7 bytes | `66 61 63 74 6F 72 79` | "factory" |
| Option #4 Delta/Length | 4+4 bits | `05` | Delta=0 → Option#11 (Uri-Path), Length=5 |
| Option #4 Value | 5 bytes | `6C 69 6E 65 32` | "line2" |
| Option #5 Delta/Length | 4+4 bits | `0B` | Delta=0 → Option#11 (Uri-Path), Length=11 |
| Option #5 Value | 11 bytes | `74 65 6D 70 65 72 61 74 75 72 65` | "temperature" |

**Byte 0 full expansion (`0x42` = `0100 0010`):**

| Bit 7 | Bit 6 | Bit 5 | Bit 4 | Bit 3 | Bit 2 | Bit 1 | Bit 0 |
|-------|-------|-------|-------|-------|-------|-------|-------|
| Ver   | Ver   | T     | T     | TKL   | TKL   | TKL   | TKL   |
| `0`   | `1`   | `0`   | `0`   | `0`   | `0`   | `1`   | `0`   |

Ver=01=1, Type=00=CON, TKL=0010=2

---

### ACK 2.05 Content Response

| Field | Bytes | Raw Hex | Decoded Value |
|-------|-------|---------|---------------|
| Fixed header byte 0 | 0 | `62` | Ver=01, T=10 (ACK), TKL=02 |
| Code byte 1 | 1 | `45` | 2.05 = Content (class 2, detail 05) |
| Message ID | 2–3 | `E1 6A` | 57706 (matches request? **YES ✓**) |
| Token | 4–5 | `BA B8` | 0xBAB8 (matches request? **YES ✓**) |
| Option: Content-Format | 6–7 | `C1 32` | Option#12 (Content-Format), Value=50 (application/json) |
| Payload Marker | 8 | `FF` | 0xFF — separates options from payload |
| Payload | 9–… | `7B 22 76 61 6C 75 65 …` | {"value": 67.228, "unit": "C", "ts": "2026-05-28T19:36:37..."} |

---

### Observe Notification

| Field | Value |
|-------|-------|
| Observe option number | 6 |
| Observe sequence value | 1 (increments by 1 every 5 seconds) |
| Message type | CON (Confirmable) — server requires ACK to ensure delivery |
| Response code | 2.05 Content |

The server sends CON notifications so that if the client misses one, the server retransmits. The client responds with an Empty ACK (MID matches, empty payload) to confirm receipt.

---

## 4.4 AMQP Frame Annotations

> **Note:** Per course instructions, AMQP (Task 3) is skipped for this assignment. The AMQP packet annotations are omitted accordingly.

---

*Module 1 Assignment — Real-Time Data Analytics for IoT*