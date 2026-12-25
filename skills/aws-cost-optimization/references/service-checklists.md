# Per-service cost checklists

Read only the section for a service that is in the top five of the bill. Every action that
deletes, stops, resizes or purchases needs explicit user approval. Prices mentioned are
approximate us-east-1 list prices; confirm current regional pricing before quoting savings.

## EC2 and EBS

| Check | How | Fix and trade-off |
|---|---|---|
| Low utilization | Compute Optimizer: `aws compute-optimizer get-ec2-instance-recommendations` (must be opted in) | Downsize one step at a time; watch p99 latency and memory, which CloudWatch does not collect without the agent |
| x86 on a portable stack | Instance family list | Graviton equivalents are usually cheaper per hour; rebuild images for arm64 and load-test |
| Previous-generation families (`m4`, `c4`, `t2`) | describe-instances | Current generation is cheaper and faster; requires a stop/start |
| gp2 volumes | `describe-volumes --filters Name=volume-type,Values=gp2` | `aws ec2 modify-volume --volume-id vol-x --volume-type gp3` is online; gp3 includes 3,000 IOPS and 125 MB/s; gp2 volumes over 1 TB have a higher baseline (3 IOPS per GB), so provision matching gp3 IOPS and throughput for them |
| io1/io2 with low IOPS use | CloudWatch `VolumeReadOps`/`VolumeWriteOps` | gp3 with provisioned IOPS up to its limit |
| Unattached volumes | status `available` | Snapshot, then delete after confirmation |
| Old snapshots and AMIs | `describe-snapshots --owner-ids self`, `describe-images --owners self` | Data Lifecycle Manager policies; snapshot archive tier for long retention |
| Spot candidates | Batch, CI runners, stateless workers | Spot with diversified instance types and capacity-optimized allocation |

## Networking

| Check | How | Fix |
|---|---|---|
| NAT gateway processing | Usage type `NatGateway-Bytes`; VPC Flow Logs to find top destinations | Gateway endpoints for S3 and DynamoDB (no charge); interface endpoints for ECR, CloudWatch Logs, STS, Secrets Manager when the per-GB saving beats the hourly endpoint cost per AZ |
| One NAT gateway per AZ in dev | describe-nat-gateways | A single NAT for non-production (accepting AZ failure risk) |
| Cross-AZ transfer | Usage type `DataTransfer-Regional-Bytes` | Co-locate chatty services, use AZ-aware routing, avoid cross-AZ replicas in dev |
| Internet egress | `DataTransfer-Out-Bytes` | Serve static and cacheable content via CloudFront; compress responses |
| Idle public IPv4 | `PublicIPv4:IdleAddress`, `InUseAddress` | Release unused Elastic IPs; private subnets behind load balancers; IPv6 where clients support it |
| Idle load balancers | CloudWatch `RequestCount` (ALB) or `ActiveFlowCount` (NLB) near zero for 14 days | Delete after confirmation; consolidate many small ALBs with host-based routing |

## S3

| Check | How | Fix |
|---|---|---|
| Storage by class and bucket | S3 Storage Lens dashboard | Lifecycle transitions; Intelligent-Tiering for unknown access patterns |
| Incomplete multipart uploads | Storage Lens metric | Lifecycle `AbortIncompleteMultipartUpload` after 7 days |
| Noncurrent versions | Storage Lens, versioned buckets | `NoncurrentVersionExpiration` with `NewerNoncurrentVersions` |
| Request-heavy workloads | Usage types `Requests-Tier1`/`Tier2` | Batch small objects, cache in front, avoid LIST-heavy polling |
| Tiny objects in IA/Glacier | Average object size | Minimum billable size and duration make tiering tiny objects counterproductive |

## RDS and Aurora

| Check | How | Fix |
|---|---|---|
| Extended Support | Engine version vs end of standard support | Upgrade the major version |
| Oversized instances | `CPUUtilization`, `FreeableMemory` over 30 days | Downsize; Graviton classes (`r7g`, `m7g`) |
| Aurora I/O cost | Billing: `StorageIOUsage` | Aurora I/O-Optimized when I/O is above roughly 25% of cluster cost |
| Idle dev databases | Connections near zero | Aurora Serverless v2 with min 0 ACU and auto-pause, or stop RDS instances (they restart automatically after 7 days) |
| Manual snapshots kept forever | describe-db-snapshots `--snapshot-type manual` | Retention policy, confirm before deleting |
| Reserved Instances | Coverage report | RIs for steady production after right-sizing |

## Lambda

| Check | How | Fix |
|---|---|---|
| Memory over-provisioned | `Max Memory Used` vs configured in REPORT logs | Power-tune; lower memory only when duration does not rise proportionally |
| x86_64 | Function config | arm64 is cheaper per GB-second |
| Long init | `Init Duration` | Init is billed; trim imports and bundle size |
| Provisioned concurrency always on | Config and utilization metric | Schedule it to business hours or drop it |
| Polling loops | Invocation count vs useful work | Event-driven triggers instead of scheduled polling |

## Containers (ECS, EKS)

| Check | How | Fix |
|---|---|---|
| Task/pod requests far above usage | Container Insights | Right-size CPU/memory; for Fargate use the smallest valid pair that fits p95 |
| Always-on non-production | Desired count | Scale to zero outside hours with scheduled scaling |
| Interruptible work on on-demand | Workload type | Fargate Spot or EC2 Spot node groups (Karpenter) |
| Idle EKS nodes | Node utilization | Karpenter consolidation, smaller nodes, fewer node groups |

## CloudWatch

| Check | How | Fix |
|---|---|---|
| Log ingestion | Usage type `DataProcessing-Bytes`; `IncomingBytes` per log group | Lower verbosity, drop noisy lines at source, sample debug |
| Storage | Log groups with no retention | Set retention (14-90 days typical) and export long-term logs to S3 |
| Custom metrics | Count of metrics with high-cardinality dimensions | Remove per-request or per-user dimensions; use EMF with care |
| Detailed monitoring and dashboards | Billing line items | Disable 1-minute EC2 metrics where unused |

## DynamoDB

| Check | How | Fix |
|---|---|---|
| Provisioned capacity unused | `ConsumedReadCapacityUnits` vs provisioned | Auto scaling or on-demand for spiky tables |
| On-demand at steady high load | Consumption pattern | Provisioned with auto scaling and reserved capacity |
| Rarely read tables | Access pattern | Standard-IA table class |
| Large items and scans | Item size, Scan usage | Projections, GSIs with sparse keys, avoid Scan in hot paths |
