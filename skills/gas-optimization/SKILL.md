---
name: gas-optimization
description: Reduces Solidity gas costs by measurement - forge snapshot and gas reports before and after, storage packing, immutable and constant, caching SLOADs, calldata over memory, custom errors, transient storage, bitmaps, events instead of storage, optimizer runs and via-IR trade-offs - without trading away safety or readability for noise-level savings. Use when asked to make a contract cheaper to deploy or call, review a gas report, cut costs for a hot function, tune optimizer settings, or gate gas regressions in CI.
license: MIT
---

# Gas optimization

An optimization counts only when a snapshot proves it, the tests still pass, and the saving
matters at the function's real call volume. Storage access dominates almost every bill;
fix that before touching syntax. Never weaken a check, remove an event users rely on, or add
assembly to save a few hundred gas on a function called once.

## Workflow

```
- [ ] 1. Read AGENTS.md, foundry.toml / hardhat config (optimizer, runs, via_ir, evm_version)
- [ ] 2. Make sure tests exercise the hot paths with realistic state (warm vs cold matters)
- [ ] 3. Baseline: forge snapshot (commit it) and forge test --gas-report
- [ ] 4. Rank functions by cost x expected call volume; pick the top few
- [ ] 5. Apply one change at a time from the table below; re-snapshot after each
- [ ] 6. Keep a change only if tests pass and the saving is real; revert noise
- [ ] 7. Report before/after per function with the reasoning
```

```bash
forge snapshot                          # writes .gas-snapshot
forge test --gas-report                 # per-function min/avg/median/max, deploy cost
forge snapshot --diff .gas-snapshot     # compare current run with the saved file
forge snapshot --check                  # non-zero exit if anything changed (CI gate)
forge build --sizes                     # runtime and initcode size vs limits
```

For a readable diff between two saved snapshots with a regression threshold, run
`python3 scripts/gas_diff.py before.snap after.snap --threshold 1` (exit 1 when any test
regresses more than the threshold). Save the baseline with
`git show main:.gas-snapshot > before.snap`.

In Hardhat projects use `hardhat-gas-reporter` (bundled in the Hardhat 2 toolbox) or run the
Solidity tests through Foundry for snapshots.

## Cost model to reason with

| Operation | Approx. gas | Note |
|---|---|---|
| SSTORE zero to non-zero | 22,100 cold | The single most expensive common op |
| SSTORE non-zero to non-zero | 5,000 cold / 2,900 warm | |
| SLOAD | 2,100 cold / 100 warm | Cold = first access in the transaction |
| TSTORE / TLOAD (EIP-1153) | 100 | Cleared at end of transaction |
| Access a cold external address | 2,600 | `CALL`, `BALANCE`, `EXTCODESIZE` |
| LOG with one topic | 375 + 375 + 8 per byte | Far cheaper than storage for history |
| Calldata byte | 16 non-zero / 4 zero | On rollups, L1 data cost dominates instead |
| Storage refund | capped at 1/5 of tx gas | Clearing storage is not free money |

## Changes ranked by typical payoff

| Change | When it pays | Watch out |
|---|---|---|
| Pack storage: order fields so small types share a 32-byte slot | Structs and state read or written together | Only helps when packed fields are accessed together |
| `constant` / `immutable` for values fixed at compile time or deploy | Always | Immutables cannot be changed by upgrades of the same proxy implementation |
| Cache storage in a local variable inside a function | A slot read more than once | Write back once at the end |
| Avoid writing unchanged values; avoid zero-to-nonzero flips | Flags, counters that reset | Keep a non-zero sentinel (1/2 instead of 0/1) where it saves a 22k write |
| Bitmaps (`BitMaps`, `uint256` masks) for booleans | Claimed flags, allowlists | Readability; document bit layout |
| Events instead of storage for data never read on-chain | History, receipts | Off-chain consumers must index logs |
| Mappings instead of arrays for lookups | Membership checks | Lose iteration; keep a count if needed |
| `calldata` for external array and string params | Read-only inputs | Cannot modify calldata |
| Custom errors instead of revert strings | Every revert path | Already the default in modern code |
| Transient storage for reentrancy locks and per-tx flags | Chains supporting Cancun | Value must not need to survive the transaction |
| Merkle proofs instead of on-chain allowlists | Large allowlists | Users supply proofs |
| Minimal proxies (ERC-1167 clones) for many identical contracts | Factories | Extra DELEGATECALL per call (about 2.6k cold) |
| Batch operations (multicall, batch transfer) | Users doing many small calls | Bound batch size |

## Packing example

```solidity
// Before: 3 slots. owner (slot 0), amount (slot 1), openedAt + closed (slot 2)
struct Position { address owner; uint256 amount; uint64 openedAt; bool closed; }

// After: 2 slots. amount (slot 0), owner + openedAt + closed = 29 bytes (slot 1)
struct Position { uint256 amount; address owner; uint64 openedAt; bool closed; }
```

A `uint256` between small fields forces each small field into its own slot. Verify the
layout instead of guessing:

```bash
forge inspect Vault storageLayout
```

Pick widths that cannot overflow in the protocol's lifetime (`uint64` seconds lasts beyond
any deployment; `uint96` amounts cap at about 7.9e28 wei) and cast with `SafeCast`.

## Caching example

```solidity
// Before: reads `totalStaked` and `rewardRate` from storage on every iteration
for (uint256 i; i < users.length; i++) {
    rewards[users[i]] += stakes[users[i]] * rewardRate / totalStaked;
}

// After: two SLOADs total, calldata array
function distribute(address[] calldata users) external onlyKeeper {
    uint256 rate = rewardRate;
    uint256 total = totalStaked;
    uint256 n = users.length;
    for (uint256 i; i < n; ++i) {
        address u = users[i];
        rewards[u] += stakes[u] * rate / total;
    }
}
```

## Compiler settings

| Setting | Guidance |
|---|---|
| `optimizer_runs` | Low (200 or less) favours deploy size; high (10,000+) favours runtime for hot contracts. Measure both with `--gas-report` |
| `via_ir = true` | Often cheaper runtime and fixes stack-too-deep; slower compiles. Re-run the full suite and diff bytecode size after switching |
| `evm_version` | Newer versions enable cheaper opcodes (PUSH0, MCOPY, TSTORE) but must be supported on every target chain |
| Solidity version | 0.8.22+ removes overflow checks on simple `for` loop increments automatically; manual `unchecked { ++i; }` is no longer needed there |

Changing optimizer settings on an already-deployed upgradeable contract changes bytecode
but not storage; still re-run the full suite and storage-layout checks.

## Micro-optimizations: usually skip

`!= 0` vs `> 0`, `++i` vs `i++`, `external` vs `public`, and short-circuit ordering save
single-digit to tens of gas with modern solc. Apply them only in loops that run many times,
and only when a snapshot shows the difference. Inline assembly is a last resort: it removes
compiler safety checks, needs a comment explaining the memory and stack assumptions, and must
have dedicated fuzz tests.

## L2 considerations

On rollups, execution gas is cheap and the L1 data fee is often the larger part of a user's
cost. Measure on the target chain (or its fork with the right `chainType`) before optimizing
execution. Reducing calldata (tighter argument types, packed encodings) matters more there
than saving SLOADs.

## Hard rules

- Never remove access control, input validation, reentrancy guards or events to save gas.
- Never use `unchecked` without a comment proving the bound.
- Each optimization is its own commit with its snapshot delta in the message.
- A gas regression gate in CI uses `forge snapshot --check` or the diff script with a
  tolerance; do not make every one-gas change a failure.

## Report template

```markdown
**Baseline:** main @ abc123, solc 0.8.28, optimizer 200 runs
| Function | Before | After | Delta | Change |
|---|---|---|---|---|
| deposit | 71,240 | 52,110 | -26.9% | packed Position, cached rewardRate |
| claim | 48,900 | 46,700 | -4.5% | bitmap for claimed flags |
**Deploy cost:** 1,412,000 -> 1,380,500
**Rejected:** via_ir (runtime -1%, compile time x4; not worth it here)
**Tests:** all pass; storage layout unchanged / changed (non-upgradeable)
```
