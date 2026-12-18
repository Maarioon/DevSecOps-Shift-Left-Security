"""Sample service: reads its DB password from the environment (injected by Vault/CI), never a literal."""
import os
import sqlite3


def db_password() -> str:
    pw = os.environ.get("DB_PASSWORD")
    if not pw:
        raise RuntimeError("DB_PASSWORD not set")
    return pw


def lookup(conn: sqlite3.Connection, sku: str):
    # parameterised query, no string formatting
    return conn.execute("SELECT qty FROM stock WHERE sku = ?", (sku,)).fetchone()


if __name__ == "__main__":
    print("ok")
