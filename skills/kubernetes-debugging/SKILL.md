---
name: kubernetes-debugging
description: Diagnoses failing Kubernetes workloads from evidence - CrashLoopBackOff, ImagePullBackOff, CreateContainerConfigError, Pending pods, OOMKilled and exit code 137, failing probes, stuck rollouts, Service with no endpoints, DNS and network policy problems - using kubectl describe, events, logs --previous, kubectl debug ephemeral containers and node inspection. Use when pods crash, restart, never schedule, cannot be reached, or a deployment hangs, and the user wants the root cause and a fix rather than a restart.
license: MIT
---

# Kubernetes debugging

The job is a root cause backed by evidence (an event, an exit code, a log line, a
failing command) and a fix in the source manifests, not a pod deleted until it looks
green. Read before you change; read-only commands first, always.

## Ground rules

- Confirm context and namespace before every session: `kubectl config current-context`
  and `-n <ns>` on every command. Debugging the wrong cluster is the classic mistake.
- Read-only by default: `get`, `describe`, `logs`, `events`, `top`, `auth can-i`.
- Ask the user before anything that mutates a shared cluster: deleting pods, `rollout
  restart`, `rollout undo`, scaling, editing live objects, `kubectl debug` (it adds an
  ephemeral container or creates a pod), cordoning or draining nodes. In production also
  ask before `exec` into a running container.
- Never `kubectl delete pod --force --grace-period=0` on StatefulSet pods without explicit
  confirmation: it can run two copies of the same identity against one volume.
- Fix the cause in Git (manifest, chart values, overlay). A live `kubectl edit` is lost on
  the next sync and should only be a confirmed emergency stopgap.

kubectl needs cluster credentials and network. If they are unavailable in the sandbox,
give the user the exact commands to run and ask for the output.

## First five commands

```bash
kubectl get pods -n shop -o wide                                  # STATUS, RESTARTS, NODE
kubectl describe pod <pod> -n shop                                # Events + Last State block
kubectl events -n shop --for pod/<pod>                            # kubectl 1.26+; else get events --sort-by=.lastTimestamp
kubectl logs <pod> -n shop -c <container> --previous --tail=100   # the crashed instance
kubectl get deploy,rs -n shop -l app.kubernetes.io/name=orders    # which ReplicaSet is failing
```

The `Last State: Terminated` block in `describe` gives `Reason` and `Exit Code`; that
pair routes most crash investigations.

## Triage by status

| Status / signal | First look | Most likely causes |
|---|---|---|
| `Pending` | `describe` Events: `FailedScheduling` message | Requests exceed free capacity, taint without toleration, nodeSelector/affinity matches nothing, PVC unbound, topology spread too strict |
| `ImagePullBackOff` / `ErrImagePull` | Events: exact pull error | Tag does not exist, private registry without `imagePullSecrets`, wrong architecture (arm64 vs amd64), registry rate limit |
| `CreateContainerConfigError` | Events | Referenced ConfigMap/Secret or key missing |
| `CrashLoopBackOff` | `logs --previous`, exit code | App error on boot, missing env/config, bad command, failing liveness probe, OOM |
| `OOMKilled`, exit 137 | `describe` Last State, `kubectl top pod` | Memory limit below working set, runtime unaware of the limit (JVM, Node heap), leak |
| `Running` but `0/1 READY` | `describe` readiness probe failures | Wrong probe path/port, dependency down, probe timeout too short |
| `Terminating` forever | `get pod -o yaml` finalizers, node status | Finalizer controller gone, node unreachable |
| Rollout stuck | `rollout status`, new ReplicaSet pods | New pods never ready, quota exceeded, PDB plus maxUnavailable 0 with no capacity |
| `Evicted` | `describe` message | Node memory or ephemeral-storage pressure; pod exceeded `emptyDir` sizeLimit |

Exit codes: `0` process exited (wrong command for a long-running container), `1` app
error, `126`/`127` command not executable or not found, `137` SIGKILL (OOM or liveness
kill after grace), `139` segfault, `143` SIGTERM (normal on shutdown; on startup it means
something killed it, often a failing liveness probe).

For the detailed decision trees per status, plus DNS and network-policy checks, read
[references/failure-playbook.md](references/failure-playbook.md) when the triage table
does not settle the cause within a few commands.

## Getting inside

Distroless and slim images have no shell, so `kubectl exec ... sh` fails. Attach an
ephemeral debug container that shares the target's process namespace (ask first):

```bash
kubectl debug -it <pod> -n shop --image=busybox:1.37 --target=<container> -- sh
# inside: ps aux, ls /proc/1/root/app, wget -qO- localhost:8080/healthz
```

Crashing too fast to attach? Copy the pod with a different command:

```bash
kubectl debug <pod> -n shop -it --copy-to=<pod>-dbg --container=<container> -- sh
```

Delete the `-dbg` copy afterwards (confirm with the user). For node problems,
`kubectl debug node/<node> -it --image=busybox:1.37` gives a shell with the host
filesystem at `/host`.

## Connectivity

Work outward one hop at a time:

```bash
kubectl get endpointslices -n shop -l kubernetes.io/service-name=orders   # empty => selector or readiness problem
kubectl get svc orders -n shop -o jsonpath='{.spec.selector}'; echo
kubectl get pods -n shop -l app.kubernetes.io/name=orders --show-labels
kubectl port-forward -n shop svc/orders 8080:80                           # bypasses ingress and network policy
kubectl run -it --rm nettest -n shop --image=busybox:1.37 --restart=Never -- \
  sh -c 'nslookup orders.shop.svc.cluster.local && wget -qO- -T 3 http://orders.shop/healthz'
kubectl get networkpolicy -n shop
```

- No endpoints: Service selector does not match pod labels, or no pod is Ready, or
  `targetPort` names a port the container does not declare.
- Port-forward works, in-cluster call fails: NetworkPolicy, wrong port, or DNS.
- In-cluster works, ingress fails: Ingress/Gateway backend, host rules, TLS, or the
  controller's logs.

## Resource evidence

```bash
kubectl top pod <pod> -n shop --containers
kubectl describe node <node> | sed -n '/Allocated resources/,/Events/p'
kubectl get pod <pod> -n shop -o jsonpath='{.status.qosClass}'; echo
```

`kubectl top` needs metrics-server. Memory near the limit right before restarts confirms
OOM; raise the limit only after checking the runtime's heap settings respect it.

## Workflow

```
- [ ] 1. Confirm context, namespace, and which workload and since when
- [ ] 2. get / describe / events / logs --previous for one failing pod
- [ ] 3. Route with the triage table; form one hypothesis
- [ ] 4. Prove it with a read-only command (or a confirmed debug container)
- [ ] 5. Fix in source (manifest, values, overlay, app code)
- [ ] 6. After the user deploys the fix: watch rollout, restarts stay at 0 for 10+ min
- [ ] 7. Write the report
```

If a recent change correlates with the failure, `kubectl rollout history deploy/<name>`
and `kubectl rollout undo` are available, but rollback is a production action: propose
it, do not run it without a yes.

## Verification

```bash
kubectl rollout status deploy/orders -n shop --timeout=5m
kubectl get pods -n shop -l app.kubernetes.io/name=orders -w     # RESTARTS stays flat
kubectl events -n shop --types=Warning
```

The fix is proven when the original symptom is gone, restarts do not increase over a
period longer than the original crash interval, and no new Warning events appear.

## Report template

```markdown
**Symptom:** orders pods CrashLoopBackOff in shop-prod since 14:02 UTC (deploy 1.14.2)
**Evidence:** Last State OOMKilled, exit 137; working set 498Mi vs 512Mi limit just before each crash
**Root cause:** 1.14.2 added an in-memory cache sized at 300 MB; memory limit unchanged
**Fix:** limit/request 512Mi -> 1Gi in overlays/production; cache size made configurable (PR #812)
**Verified:** after rollout, 0 restarts in 30 min, working set steady at 610Mi
**Not done:** no restart or rollback performed by me; follow-up alert on working set > 85% of limit
```
