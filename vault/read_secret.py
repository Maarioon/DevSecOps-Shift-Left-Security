"""Fetch a KV v2 secret from Vault over its HTTP API (stdlib only)."""
import json
import os
import urllib.request


def read(path: str = "app/db") -> dict:
    addr = os.environ.get("VAULT_ADDR", "http://127.0.0.1:8200")
    req = urllib.request.Request(f"{addr}/v1/secret/data/{path}", headers={"X-Vault-Token": os.environ["VAULT_TOKEN"]})
    with urllib.request.urlopen(req, timeout=5) as resp:
        return json.load(resp)["data"]["data"]


if __name__ == "__main__":
    secret = read()
    print({"username": secret["username"], "password": "<redacted>"})
