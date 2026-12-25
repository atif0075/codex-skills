#!/usr/bin/env python3
"""runbook_lib.py - safety backbone for converted runbooks: dry-run, idempotency, confirm, audit.

Python 3.8+ standard library only. Import it from a converted runbook script, or run it with
--selftest to exercise the gates on an in-memory fake runbook.

Core ideas (see references/automation-patterns.md):
- Dry-run is the default; mutations are logged as "would_run" and skipped unless executing.
- Destructive steps require confirmation (--yes non-interactively, or an interactive prompt).
- Every step logs a JSON audit line.
- Helpers: assert_true, assert_eventually, stop, confirm, already_done.

A runbook:
    rb = Runbook("name", description="...")
    @rb.preflight
    def _(ctx): rb.assert_true(ctx.args.host, "host required")
    @rb.step(observe=True)
    def read(ctx): ...
    @rb.step(destructive=True, rollback="...")
    def change(ctx): rb.confirm("do X"); sh("...")
    sys.exit(rb.main())
"""
import argparse
import json
import subprocess
import sys
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone


class StopRun(Exception):
    """Raised by rb.stop(): the runbook decided there is nothing to do (exit 0)."""


class RunbookError(Exception):
    """A precondition or verification failed (exit non-zero)."""


@dataclass
class ShResult:
    returncode: int
    stdout: str
    stderr: str

    @property
    def ok(self):
        return self.returncode == 0


def sh(cmd, check=True, timeout=120):
    """Run a shell command. In this library reads are always run; callers skip mutations in
    dry-run themselves or use rb.run(). Returns ShResult."""
    p = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=timeout)
    res = ShResult(p.returncode, p.stdout, p.stderr)
    if check and not res.ok:
        raise RunbookError(f"command failed ({p.returncode}): {cmd}\n{p.stderr.strip()}")
    return res


REDACT_KEYS = ("password", "token", "secret", "key", "authorization", "passwd")


def _redact(d):
    out = {}
    for k, v in (d or {}).items():
        out[k] = "[redacted]" if any(s in k.lower() for s in REDACT_KEYS) else v
    return out


@dataclass
class Ctx:
    args: argparse.Namespace
    state: dict = field(default_factory=dict)


@dataclass
class StepDef:
    fn: object
    name: str
    observe: bool = False
    destructive: bool = False
    rollback: str = ""


class Runbook:
    def __init__(self, name, description=""):
        self.name = name
        self.description = description
        self._steps = []
        self._preflight = []
        self._parser = argparse.ArgumentParser(description=description or name)
        self._parser.add_argument("--execute", action="store_true",
                                  help="actually perform mutations (default is dry-run)")
        self._parser.add_argument("--yes", action="store_true",
                                  help="auto-confirm destructive steps (required non-interactively)")
        self._parser.add_argument("--audit-log", default="-", help="audit log path, or - for stderr")
        self._parser.add_argument("--selftest", action="store_true", help=argparse.SUPPRESS)
        self._ctx = None
        self._audit_fh = None
        self.mutations_performed = 0

    # registration -------------------------------------------------------
    def add_arg(self, *a, **k):
        self._parser.add_argument(*a, **k)

    def preflight(self, fn):
        self._preflight.append(fn)
        return fn

    def step(self, observe=False, destructive=False, rollback=""):
        def deco(fn):
            self._steps.append(StepDef(fn, fn.__name__, observe, destructive, rollback))
            return fn
        return deco

    # helpers available to steps ----------------------------------------
    @property
    def dry_run(self):
        return not self._ctx.args.execute

    def assert_true(self, cond, msg):
        if not cond:
            raise RunbookError(msg)

    def assert_eventually(self, pred, timeout=60, interval=3, desc="condition"):
        if self.dry_run:
            self._audit("verify", "would_wait", detail=desc)
            return True
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            try:
                if pred():
                    return True
            except Exception:
                pass
            time.sleep(interval)
        raise RunbookError(f"timed out waiting for {desc} ({timeout}s)")

    def stop(self, reason):
        raise StopRun(reason)

    def already_done(self, cond, what=""):
        if cond:
            self._audit("idempotent_skip", "skipped", detail=what)
        return bool(cond)

    def confirm(self, action):
        """Gate a destructive action. In dry-run, records intent and signals skip via dry_run.
        When executing: needs --yes, or an interactive 'yes'."""
        if self.dry_run:
            self._audit("confirm", "would_run", detail=action)
            return False
        if self._ctx.args.yes:
            self._audit("confirm", "auto_yes", detail=action)
            return True
        if not sys.stdin.isatty():
            raise RunbookError(f"destructive step needs --yes (non-interactive): {action}")
        ans = input(f"CONFIRM destructive action: {action}  [type 'yes']: ").strip()
        ok = ans == "yes"
        self._audit("confirm", "yes" if ok else "declined", detail=action)
        if not ok:
            raise StopRun("user declined confirmation")
        return True

    def run(self, cmd, destructive=False):
        """Run a command, honoring dry-run for destructive commands."""
        if destructive and self.dry_run:
            self._audit("run", "would_run", detail=cmd)
            return ShResult(0, "", "")
        if destructive:
            self.mutations_performed += 1
        return sh(cmd)

    # audit --------------------------------------------------------------
    def _audit(self, step, outcome, detail=""):
        line = json.dumps({
            "ts": datetime.now(timezone.utc).isoformat(),
            "runbook": self.name, "step": step, "outcome": outcome,
            "dry_run": self.dry_run, "detail": detail,
            "args": _redact(vars(self._ctx.args)) if self._ctx else {},
        })
        if self._audit_fh:
            self._audit_fh.write(line + "\n")
            self._audit_fh.flush()
        else:
            print(line, file=sys.stderr)

    # driver -------------------------------------------------------------
    def main(self, argv=None):
        args = self._parser.parse_args(argv)
        if args.selftest:
            return _selftest()
        self._ctx = Ctx(args=args)
        if args.audit_log and args.audit_log != "-":
            self._audit_fh = open(args.audit_log, "a")
        mode = "DRY-RUN" if self.dry_run else "EXECUTE"
        print(f"[{self.name}] {mode}  (use --execute to apply, --yes to auto-confirm)", file=sys.stderr)
        try:
            for fn in self._preflight:
                fn(self._ctx)
            self._audit("preflight", "ok")
            for sd in self._steps:
                kind = "observe" if sd.observe else ("destructive" if sd.destructive else "mutate")
                if sd.destructive and sd.rollback:
                    self._audit(sd.name, "rollback_declared", detail=sd.rollback)
                result = sd.fn(self._ctx)
                self._audit(sd.name, "ok", detail=f"{kind}: {result or ''}")
            print(f"[{self.name}] completed ({'plan only' if self.dry_run else 'applied'})", file=sys.stderr)
            return 0
        except StopRun as e:
            self._audit("stop", "stopped", detail=str(e))
            print(f"[{self.name}] stopped: {e}", file=sys.stderr)
            return 0
        except RunbookError as e:
            self._audit("error", "failed", detail=str(e))
            print(f"[{self.name}] ERROR: {e}", file=sys.stderr)
            return 1
        finally:
            if self._audit_fh:
                self._audit_fh.close()


def _selftest():
    """Exercise the gates with an in-memory fake runbook; no external effects."""
    import io
    failures = []

    # 1. dry-run skips destructive mutation and does not raise for missing --yes
    rb = Runbook("selftest")
    rb.add_arg("--boom", action="store_true")
    @rb.step(destructive=True, rollback="none")
    def change(ctx):
        if not rb.confirm("delete the thing"):
            return "skipped (dry-run)"
        rb.run("false", destructive=True)  # would fail if executed
    rc = rb.main(["--audit-log", "-"])  # dry-run default
    if rc != 0 or rb.mutations_performed != 0:
        failures.append("dry-run should be a no-op with rc=0")

    # 2. executing a destructive step without --yes in non-interactive mode fails
    rb2 = Runbook("selftest2")
    @rb2.step(destructive=True)
    def change2(ctx):
        rb2.confirm("delete")
    # force non-interactive
    real_isatty = sys.stdin.isatty
    sys.stdin.isatty = lambda: False
    try:
        rc2 = rb2.main(["--execute"])
    finally:
        sys.stdin.isatty = real_isatty
    if rc2 != 1:
        failures.append("execute without --yes should fail (rc=1)")

    # 3. stop() exits 0
    rb3 = Runbook("selftest3")
    @rb3.step()
    def nothing(ctx):
        rb3.stop("nothing to do")
    rc3 = rb3.main([])
    if rc3 != 0:
        failures.append("stop() should exit 0")

    # 4. preflight failure stops before steps, rc=1
    rb4 = Runbook("selftest4")
    @rb4.preflight
    def pf(ctx):
        rb4.assert_true(False, "precondition fails")
    ran = {"v": False}
    @rb4.step(destructive=True)
    def never(ctx):
        ran["v"] = True
    rc4 = rb4.main(["--execute", "--yes"])
    if rc4 != 1 or ran["v"]:
        failures.append("preflight failure must stop before steps")

    # 5. executing with --yes performs the mutation and counts it
    rb5 = Runbook("selftest5")
    @rb5.step(destructive=True)
    def change5(ctx):
        if rb5.confirm("touch"):
            rb5.run("true", destructive=True)
    rc5 = rb5.main(["--execute", "--yes"])
    if rc5 != 0 or rb5.mutations_performed != 1:
        failures.append("execute --yes should perform exactly one mutation")

    if failures:
        print("SELFTEST FAILED:", file=sys.stderr)
        for f in failures:
            print("  -", f, file=sys.stderr)
        return 1
    print("selftest ok: dry-run no-op, confirm gate, stop, preflight-stop, execute all pass")
    return 0


if __name__ == "__main__":
    sys.exit(_selftest() if "--selftest" in sys.argv else Runbook("runbook_lib").main())
