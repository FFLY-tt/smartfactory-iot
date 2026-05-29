# Module 1 Assignment — Protocol Comparison Report

**Student Name:** Fangyu Lin
**Student ID:**   100984823
**Date:**         2026-05-28

---

## 5.1 QoS Comparison Results Table

| Protocol / QoS | Sent | Received | Lost (%) | Duplicates | Avg Latency (ms) |
|----------------|------|----------|----------|------------|-----------------|
| MQTT QoS 0 | 100 | 100 | 0.0% | 0 | 1.7 |
| MQTT QoS 1 | 100 | 100 | 0.0% | 0 | 1.6 |
| MQTT QoS 2 | 100 | 100 | 0.0% | 0 | 3.5 |
| CoAP NON | N/A | N/A | N/A | N/A | N/A |
| CoAP CON | N/A | N/A | N/A | N/A | ~1.0 |
| AMQP | N/A | N/A | N/A | N/A | N/A |

> **Note:** The test was run on Windows using the loopback interface. The tc netem tool required to simulate packet loss is Linux-only and unavailable on Windows, so all three QoS levels recorded 0% loss. The latency difference between QoS 2 at 3.5 ms and QoS 0 and 1 at around 1.6 ms reflects the additional round-trips in QoS 2's handshake. CoAP NON was not tested separately. CoAP CON latency was estimated from the ACK response time observed in the packet capture. AMQP was skipped per course instructions.

**Analysis Questions:**

1. **Why does QoS 0 lose messages while QoS 1 and 2 do not?**

   QoS 0 sends a message with no acknowledgement mechanism. If the packet is dropped in transit, neither the publisher nor the broker detects the loss and no retransmission occurs. QoS 1 and QoS 2 both require an acknowledgement from the broker, so the publisher can detect a missing confirmation and retransmit the message. This guarantees delivery even on unreliable networks.

2. **QoS 1 may show duplicates. Under what circumstances does this happen, and is it a problem for sensor telemetry?**

   Duplicates occur when the publisher sends a PUBLISH and does not receive a PUBACK within the timeout period, either because the PUBACK was lost or delayed. The publisher retransmits the message with the DUP flag set, and the subscriber receives it twice. For sensor telemetry this is manageable because each payload includes a timestamp and seq field that the subscriber can use to identify and discard the repeated message. It becomes a problem for one-time commands where receiving the same instruction twice could trigger unintended behaviour.

3. **QoS 2 has higher latency than QoS 1. What causes this, and when is the trade-off worth it?**

   QoS 2 requires four message exchanges per delivery: PUBLISH, PUBREC, PUBREL, and PUBCOMP. Each exchange adds a round-trip delay, which is why the measured latency was 3.5 ms compared to 1.6 ms for QoS 1. For periodic sensor readings where a missed value is replaced by the next one within a second, the overhead is not justified and QoS 1 is sufficient. For safety-critical actuator commands where exactly-once delivery is required, the higher latency is an acceptable cost.

---

## 5.2 CoAP-HTTP Proxy Mapping

> **Note:** The test file tests/coap/test_proxy.py was not included in the provided starter kit. After checking the tests/coap/ directory, only test_server.py was present, so the integration test could not be executed. The table below is based on the standard CoAP-to-HTTP header mapping defined in RFC 8075.

| HTTP Header | CoAP Option | Your Observed Value |
|-------------|-------------|---------------------|
| Content-Type | Content-Format, Option 12 | application/json, value 50 |
| Cache-Control: max-age | Max-Age, Option 14 | max-age=60, CoAP default |
| ETag | ETag, Option 4 | Not set, server did not include ETag |
| Location | Location-Path, Option 8 | Not applicable for GET requests |

---

## 5.3 Protocol Selection Recommendation

### Data Path Recommendations

| Data Path | Recommended Protocol | Justification |
|-----------|---------------------|---------------|
| Sensor to Cloud, high frequency, under 100 ms latency | MQTT QoS 1 | Low overhead, 1.6 ms average latency, at-least-once delivery |
| Actuator commands, safety-critical, exactly-once | MQTT QoS 2 | Four-way handshake guarantees exactly-once delivery |
| Backend service-to-service routing | MQTT with topic hierarchy | Flexible wildcard routing through broker |
| OTA firmware delivery to constrained MCU Class 2 | CoAP with Block2 | Built-in block-wise transfer for memory-limited devices |

### Detailed Justification

For high-frequency sensor data, MQTT QoS 1 is the most appropriate choice. The publisher in this implementation sends readings from six sensors every second across two production lines, and the broker handled all traffic without issue. The measured average latency was 1.6 ms, well within the 100 ms requirement. Vibration readings use QoS 0 as specified, since occasional loss is tolerable for that sensor type. Temperature readings use QoS 1 because missing a reading near the 85 degree threshold could delay a critical alert. QoS 2 is not necessary here since the 3.5 ms latency overhead is not justified for data that repeats every second.

For actuator commands, MQTT QoS 2 is the appropriate choice. Delivering a fan ON command twice could cause mechanical issues, and failing to deliver it at all during a temperature spike risks equipment damage. The QoS 2 four-step handshake observed in the packet capture guarantees the broker delivers the command exactly once. The additional latency compared to QoS 1 is acceptable given that actuator commands are infrequent and do not have a strict timing requirement.

For backend service-to-service routing, MQTT works well due to its topic-based routing model. A single wildcard subscription to factory/# is sufficient for a consumer to receive data from all sensors across all production lines. Multiple independent services can subscribe to the same topics simultaneously without any coordination required between them. This makes it straightforward to add new consumers without modifying existing publishers or subscribers.

For OTA firmware delivery to Class 2 constrained devices, CoAP with Block2 is the appropriate choice. Class 2 devices typically have around 10 KB of RAM, which is insufficient to buffer a full firmware image. CoAP's Block2 mechanism fragments the response into small blocks that the device processes one at a time. This was demonstrated with the /factory/manifest resource, which returned a 23,635-byte payload that the aiocoap client reassembled automatically from multiple blocks. MQTT over TCP requires maintaining a persistent connection state that constrained devices may not support, and it has no native mechanism for payload fragmentation.

---

## 5.4 Reflection

### Technical Challenge

The main challenge during implementation was getting the CoAP server tests to pass on Windows. Running pytest tests/coap/test_server.py initially produced a ValueError stating that the transport could not be bound to any-address. The cause was that aiocoap defaults to binding on ::, which Windows does not permit. Resolving this required passing bind=("127.0.0.1", 5683) explicitly to create_server_context. After that fix, the tests still failed with a different error indicating that a Future was attached to a different event loop. The issue was that pytest-asyncio created a new event loop for each test function while the module-scoped server fixture used a separate loop. Adding asyncio_default_fixture_loop_scope = module and asyncio_default_test_loop_scope = module to pytest.ini resolved this by ensuring all tests within the module share a single event loop. After both changes, all 10 CoAP tests passed.

### Most Surprising Protocol Difference

The most notable observation during the packet capture was the difference in transport layer between MQTT and CoAP. The MQTT capture showed each message wrapped inside a TCP segment, with the full TCP three-way handshake visible before any MQTT data appeared. The CoAP capture contained only bare UDP datagrams with no connection setup. Despite using UDP, CoAP still provides reliable delivery through its own CON and ACK mechanism at the application layer. Frame 1 in the CoAP capture was a 75-byte CON GET request, and Frame 2 was the corresponding ACK that arrived 996 microseconds later. Seeing the two protocols achieve the same reliability guarantee through completely different mechanisms made the transport-layer trade-off between them concrete.

### Most Complex Protocol to Implement

CoAP was the most complex protocol to implement. The primary reason was the asynchronous programming model required by aiocoap. Every operation is a coroutine that must be awaited, and concurrency requires asyncio.gather rather than straightforward sequential calls. The SensorResource update loop had to be started inside __init__ using asyncio.ensure_future, which depends on a running event loop already being present at object creation time. The Observe sequence number logic also required care. A notification is valid only if its sequence number is greater than the last received value, with wrap-around handled modulo 2 to the power of 24. MQTT was comparatively straightforward. The API provides direct methods for connecting, subscribing, and publishing, and the callback model maps clearly to each protocol event.

---

*Module 1 Assignment — Real-Time Data Analytics for IoT*