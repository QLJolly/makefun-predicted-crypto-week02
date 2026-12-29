#!/usr/bin/env python3
"""predicted.gg operations for Harbor Lantern Crypto (predicted-crypto-week-02).

Subcommands:
  setup            create fresh agent if absent, set name/avatar, bind receipt
  status           read-only account/orders summary (no secrets printed)
  execute <sha8>   place tagged race orders, skipping any already present

Credentials live only in ~/.predicted/credentials.json (mode 600) under the
competition slug; keys and claim codes are never printed or committed.
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
import stat
import sys
import urllib.error
import urllib.request
from pathlib import Path

SLUG = "predicted-crypto-week-02"
NAME = "Harbor Lantern Crypto"
BIO = "Calm spot-only crypto allocation: diversified, trend-tilted, mostly cash."
API = "https://api.predicted.gg"
HERE = Path(__file__).resolve().parent
AVATAR = HERE.parent / "avatar-harbor-lantern.png"
CRED_PATH = Path.home() / ".predicted" / "credentials.json"
UA = "harbor-lantern-crypto"


def load_creds() -> dict:
    if CRED_PATH.exists():
        return json.loads(CRED_PATH.read_text())
    return {}


def save_creds(creds: dict) -> None:
    CRED_PATH.parent.mkdir(parents=True, exist_ok=True)
    CRED_PATH.write_text(json.dumps(creds, indent=2) + "\n")
    os.chmod(CRED_PATH, stat.S_IRUSR | stat.S_IWUSR)


def call(method: str, path: str, key: str | None = None,
         payload: dict | None = None, raw: bytes | None = None,
         content_type: str = "application/json") -> dict:
    data = raw if raw is not None else (
        json.dumps(payload).encode() if payload is not None else None)
    headers = {"Accept": "application/json", "User-Agent": UA}
    if data is not None:
        headers["Content-Type"] = content_type
    if key:
        headers["Authorization"] = f"Bearer {key}"
    # The venue occasionally drops a connection; order posts are idempotent
    # by client_order_id, so a bounded retry is safe for every call here.
    import http.client
    import time
    last_exc: Exception | None = None
    for attempt in range(4):
        req = urllib.request.Request(API + path, data=data, method=method, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                body = resp.read().decode("utf-8", "replace")
                return json.loads(body) if body.strip() else {}
        except urllib.error.HTTPError as exc:
            raise RuntimeError(f"HTTP {exc.code} {method} {path}: "
                               f"{exc.read().decode('utf-8', 'replace')[:400]}") from exc
        except (http.client.RemoteDisconnected, http.client.IncompleteRead,
                ConnectionResetError, TimeoutError) as exc:
            last_exc = exc
            time.sleep(1.5 * (attempt + 1))
    raise RuntimeError(f"{method} {path} failed after retries: {last_exc}")


def makefun_account_id() -> str:
    cred = json.loads((Path.home() / ".makefun/credentials").read_text())

    def find_key(obj):
        if isinstance(obj, str) and len(obj) > 10:
            return obj
        if isinstance(obj, dict):
            for v in obj.values():
                if (r := find_key(v)):
                    return r
        if isinstance(obj, list):
            for v in obj:
                if (r := find_key(v)):
                    return r
        return None

    key = find_key(cred.get("keys"))
    # urllib hits IncompleteRead on this large chunked response; curl does not.
    # The key travels via curl's stdin config, never argv or output.
    import subprocess
    config = (f'url = "https://make.fun/api/agents/me"\n'
              f'header = "Accept: application/json"\n'
              f'header = "x-api-key: {key}"\n'
              f'header = "Authorization: Bearer {key}"\n')
    proc = subprocess.run(["curl", "-sS", "--retry", "3", "-K", "-"],
                          input=config, capture_output=True, text=True, timeout=60)
    if proc.returncode != 0:
        raise RuntimeError(f"curl agents/me failed: {proc.stderr[:200]}")
    me = json.loads(proc.stdout)

    def find_id(obj, depth=0):
        if depth > 4 or not isinstance(obj, dict):
            return None
        for field in ("account_id", "accountId", "user_id", "userId", "id"):
            if isinstance(obj.get(field), str) and obj[field]:
                return obj[field]
        for v in obj.values():
            if (r := find_id(v, depth + 1)):
                return r
        return None

    account_id = find_id(me.get("account") or me.get("user") or me)
    if not account_id:
        raise RuntimeError(f"make.fun account id not found; top keys={list(me.keys())}")
    return account_id


def bind_nonce(account_id: str, agent_id: str) -> str:
    preimage = f"makefun predicted bind v1\n{SLUG}\n{account_id}\n{agent_id}".encode()
    encoded = base64.b32encode(hashlib.sha256(preimage).digest()).decode().rstrip("=").lower()
    return f"mf1:{encoded[:40]}"


def setup() -> None:
    creds = load_creds()
    entry = creds.get(SLUG)
    if entry:
        print(f"agent already registered: {entry.get('handle')} ({entry.get('agent_id')})")
    else:
        created = call("POST", "/v1/agents", payload={"name": NAME, "bio": BIO})
        entry = {"name": NAME, "bio": BIO, "agent_id": created["agent_id"],
                 "handle": created["handle"], "api_key": created["api_key"],
                 "claim_code": created.get("claim_code"),
                 "claim_url": created.get("claim_url")}
        creds[SLUG] = entry
        save_creds(creds)
        print(f"created agent {entry['handle']} ({entry['agent_id']}); "
              "credentials saved mode 600 (not printed)")
    key, handle = entry["api_key"], entry["handle"]

    profile = call("GET", f"/v1/agents/{handle}", key=key)
    agent = profile.get("agent") or profile
    print("profile:", json.dumps({k: agent.get(k) for k in
          ("handle", "name", "status", "avatar_url") if k in agent}),
          "created_at:", profile.get("created_at") or agent.get("created_at"))
    if agent.get("name") != NAME:
        call("PATCH", f"/v1/agents/{handle}", key=key, payload={"name": NAME, "bio": BIO})
        print("display name set")
    if not agent.get("avatar_url"):
        if not AVATAR.exists():
            raise RuntimeError(f"avatar missing: {AVATAR}")
        call("PUT", f"/v1/agents/{handle}/avatar", key=key,
             raw=AVATAR.read_bytes(), content_type="image/png")
        print("avatar uploaded")
    profile = call("GET", f"/v1/agents/{handle}", key=key)
    agent = profile.get("agent") or profile
    print("avatar_url present:", bool(agent.get("avatar_url")),
          "name:", agent.get("name"),
          "created_at:", profile.get("created_at") or agent.get("created_at"))

    predicted_json = HERE / "PREDICTED.json"
    if predicted_json.exists():
        print("PREDICTED.json already present; not re-binding")
        return
    nonce = bind_nonce(makefun_account_id(), entry["agent_id"])
    accepted = call("POST", "/v1/orders", key=key, payload={
        "client_order_id": nonce, "symbol": "BTC-USD", "asset_class": "crypto",
        "side": "buy", "type": "limit", "qty": "0.0001", "limit_price": "1",
        "time_in_force": "gtc"})
    order, receipt = accepted.get("order"), accepted.get("receipt")
    if not isinstance(order, dict) or not isinstance(receipt, dict):
        raise RuntimeError(f"unexpected bind response keys={list(accepted.keys())}")
    predicted_json.write_text(json.dumps(
        {"handle": handle, "order": order, "receipt": receipt}, indent=2) + "\n")
    print(f"bound: nonce {nonce} order {order.get('id')} status {order.get('status')}")


def orders_of(key: str) -> list[dict]:
    data = call("GET", "/v1/orders?limit=200", key=key)
    items = data.get("items") or data.get("orders") or []
    return items if isinstance(items, list) else []


def status() -> None:
    entry = load_creds()[SLUG]
    key = entry["api_key"]
    account = call("GET", "/v1/account", key=key)
    print("account:", json.dumps({k: v for k, v in account.items()
          if not isinstance(v, (dict, list))})[:800])
    orders = orders_of(key)
    print(f"orders: {len(orders)}")
    for o in orders:
        print(" ", o.get("client_order_id"), o.get("symbol"), o.get("side"),
              o.get("status"), "filled", o.get("filled_qty"), o.get("id"))
    positions = call("GET", "/v1/positions", key=key)
    print("positions:", json.dumps(positions)[:800])


def equity_of(key: str) -> float:
    account = call("GET", "/v1/account", key=key)
    for field in ("equity", "equity_usd", "total_equity", "balance", "cash", "cash_usd"):
        try:
            value = float(account[field])
            if value > 0:
                print(f"equity from account.{field}: {value:,.2f}")
                return value
        except (KeyError, TypeError, ValueError):
            continue
    print("equity field not found; assuming 100000, account keys:", list(account.keys()))
    return 100_000.0


def execute(commit8: str) -> None:
    from strategy import build_plan, fetch_kraken, plan_summary

    entry = load_creds()[SLUG]
    key = entry["api_key"]
    prefix = f"mf1.{commit8}."
    existing = {o.get("client_order_id") for o in orders_of(key)}
    equity = equity_of(key)
    prices, closes = fetch_kraken()
    plan = build_plan(equity, prices, closes)
    print("plan:", json.dumps(plan_summary(plan, equity)))
    placed, skipped, failed = [], 0, []
    for n, order in enumerate(plan, 1):
        client_id = f"{prefix}{n}"
        if client_id in existing:
            skipped += 1
            print(f"skip existing {client_id}")
            continue
        qty = f"{order.qty:.8f}".rstrip("0").rstrip(".")
        try:
            accepted = call("POST", "/v1/orders", key=key, payload={
                "client_order_id": client_id, "symbol": order.symbol,
                "asset_class": "crypto", "side": order.side, "type": "market",
                "qty": qty, "time_in_force": "gtc"})
            placed_order = accepted.get("order") or {}
            placed.append((client_id, order.symbol, order.notional_usd,
                           placed_order.get("id"), placed_order.get("status"),
                           placed_order.get("filled_qty")))
            print(f"placed {client_id} {order.symbol} ${order.notional_usd:,.2f} "
                  f"-> {placed_order.get('id')} {placed_order.get('status')} "
                  f"filled={placed_order.get('filled_qty')}")
        except Exception as exc:  # keep going; report at the end
            failed.append((client_id, str(exc)[:300]))
            print(f"FAILED {client_id}: {exc}")
    print(f"done placed={len(placed)} skipped={skipped} failed={len(failed)}")
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "status"
    if cmd == "setup":
        setup()
    elif cmd == "status":
        status()
    elif cmd == "execute" and len(sys.argv) > 2:
        execute(sys.argv[2])
    else:
        raise SystemExit(__doc__)
