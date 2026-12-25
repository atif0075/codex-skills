# Kafka client configuration reference

Read this when tuning producer throughput or latency, fixing consumer timeouts, or wiring
transactions. Names are the Java client property names; librdkafka (`confluent-kafka` for
Python, Go, .NET) uses the same names for nearly all of them. Check your client's docs for
defaults, because librdkafka and Java defaults differ in places (for example `linger.ms`).

## Producer

| Property | Recommended | Notes |
|---|---|---|
| `acks` | `all` | Default since Kafka 3.0. Required for idempotence |
| `enable.idempotence` | `true` | Default since 3.0. Needs `acks=all`, retries > 0, in-flight <= 5 |
| `max.in.flight.requests.per.connection` | `5` (max with idempotence) | Ordering is preserved with idempotence up to 5 |
| `delivery.timeout.ms` | 120000 (default) | Upper bound for a send including retries; raise for long broker outages |
| `linger.ms` | 5-50 | Batching delay. Higher means bigger batches, better compression, more latency |
| `batch.size` | 64-256 KB for high throughput | Per-partition batch bytes |
| `compression.type` | `zstd` or `lz4` | zstd compresses better, lz4 is cheaper on CPU |
| `max.request.size` | Keep default unless messages are large | Must align with broker `message.max.bytes` and topic `max.message.bytes` |

Large payloads (over about 1 MB): store the blob in object storage and send a reference.

## Consumer

| Property | Recommended | Notes |
|---|---|---|
| `enable.auto.commit` | `false` for at-least-once | Auto-commit can commit before processing completes |
| `auto.offset.reset` | `earliest` for pipelines, `latest` for live-only views | Only used when the group has no valid committed offset |
| `max.poll.interval.ms` | Longer than worst-case batch processing | Exceeding it removes the consumer from the group |
| `max.poll.records` (Java) | Lower it if batches take too long | librdkafka fetches internally; control batch size in your loop |
| `session.timeout.ms` | 45000 (Java default since 3.0) | Heartbeat-based liveness under the classic protocol |
| `partition.assignment.strategy` | `cooperative-sticky` (librdkafka) / `CooperativeStickyAssignor` (Java) | Incremental rebalances, fewer stop-the-world pauses |
| `group.protocol` | `consumer` on Kafka 4.0+ brokers and clients that support it | New server-side rebalance protocol (KIP-848); assignment strategy is then chosen by the broker |
| `group.instance.id` | Stable per pod | Static membership avoids rebalances on rolling restarts |
| `isolation.level` | `read_committed` when reading transactional output | Hides aborted and open transactions |
| `fetch.min.bytes`, `fetch.max.wait.ms` | Raise for throughput | Trades latency for fewer fetches |

## Transactions (consume-transform-produce)

```python
from confluent_kafka import Consumer, Producer

producer = Producer({"bootstrap.servers": BS, "transactional.id": "enricher-0"})
consumer = Consumer({"bootstrap.servers": BS, "group.id": "enricher",
                     "enable.auto.commit": False, "isolation.level": "read_committed"})
producer.init_transactions()
consumer.subscribe(["orders"])

while running:
    msgs = consumer.consume(num_messages=500, timeout=1.0)
    if not msgs:
        continue
    producer.begin_transaction()
    try:
        for m in msgs:
            producer.produce("orders.enriched", key=m.key(), value=enrich(m.value()))
        producer.send_offsets_to_transaction(
            consumer.position(consumer.assignment()),
            consumer.consumer_group_metadata(),
        )
        producer.commit_transaction()
    except Exception:
        producer.abort_transaction()
        # rewind to last committed offsets before retrying the batch
        raise
```

- `transactional.id` must be stable per logical producer instance (for example per pod ordinal)
  so a restarted instance fences its zombie predecessor.
- Transactions cover Kafka writes and offsets only. Side effects to databases or APIs inside
  the loop are not rolled back.
- Transaction timeouts (`transaction.timeout.ms`, default 60 s) must exceed batch processing
  time and stay below the broker's `transaction.max.timeout.ms`.

## Topic-level settings worth checking

| Config | Meaning |
|---|---|
| `min.insync.replicas` | Minimum replicas that must ack an `acks=all` write |
| `unclean.leader.election.enable` | Keep `false`; `true` can lose committed data |
| `retention.ms` / `retention.bytes` | Time or size limit per partition for `delete` topics |
| `cleanup.policy=compact` plus `min.compaction.lag.ms`, `delete.retention.ms` | Compaction timing and how long tombstones survive |
| `max.message.bytes` | Largest record batch the topic accepts |
