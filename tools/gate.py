#!/usr/bin/env python3
"""Normalise scanner output and apply one policy.

usage:
    gate.py trivy  <trivy.json>   --policy policy/policy.yml
    gate.py checkov <checkov.json> --policy policy/policy.yml

Exit codes: 0 pass, 1 policy violation, 2 usage / input error.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from dataclasses import dataclass

import yaml

SEVERITY_ORDER = ["UNKNOWN", "LOW", "MEDIUM", "HIGH", "CRITICAL"]


@dataclass(frozen=True)
class Finding:
    id: str
    severity: str
    where: str
    fixed: bool = True

    def __str__(self) -> str:
        return f"{self.severity:<8} {self.id}  {self.where}"


def load_policy(path: str) -> dict:
    with open(path, encoding="utf-8") as fh:
        return yaml.safe_load(fh) or {}


def active_waivers(policy: dict, today: dt.date | None = None) -> set[str]:
    today = today or dt.date.today()
    out = set()
    for w in policy.get("waivers", []) or []:
        exp = w.get("expires")
        if isinstance(exp, str):
            exp = dt.date.fromisoformat(exp)
        if exp is None or exp >= today:
            out.add(w["id"])
    return out


def parse_trivy(doc: dict) -> list[Finding]:
    found = []
    for res in doc.get("Results", []) or []:
        for v in res.get("Vulnerabilities", []) or []:
            found.append(
                Finding(
                    id=v["VulnerabilityID"],
                    severity=v.get("Severity", "UNKNOWN").upper(),
                    where=f"{res.get('Target', '?')}:{v.get('PkgName', '?')}@{v.get('InstalledVersion', '?')}",
                    fixed=bool(v.get("FixedVersion")),
                )
            )
    return found


def parse_checkov(doc) -> list[Finding]:
    reports = doc if isinstance(doc, list) else [doc]
    found = []
    for rep in reports:
        for c in rep.get("results", {}).get("failed_checks", []) or []:
            found.append(
                Finding(
                    id=c["check_id"],
                    severity=(c.get("severity") or "HIGH").upper(),
                    where=f"{c.get('file_path', '?')}:{c.get('resource', '?')}",
                )
            )
    return found


def evaluate_trivy(findings: list[Finding], policy: dict, today=None) -> list[Finding]:
    cfg = policy.get("trivy", {})
    fail_on = {s.upper() for s in cfg.get("fail_on", ["CRITICAL", "HIGH"])}
    ignore_unfixed = cfg.get("ignore_unfixed", True)
    waived = active_waivers(policy, today)
    return [
        f for f in findings
        if f.severity in fail_on and f.id not in waived and not (ignore_unfixed and not f.fixed)
    ]


def evaluate_checkov(findings: list[Finding], policy: dict, today=None) -> list[Finding]:
    waived = active_waivers(policy, today)
    if not policy.get("checkov", {}).get("fail_on_any", True):
        return []
    return [f for f in findings if f.id not in waived]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("kind", choices=["trivy", "checkov"])
    ap.add_argument("report")
    ap.add_argument("--policy", default="policy/policy.yml")
    args = ap.parse_args(argv)
    try:
        with open(args.report, encoding="utf-8") as fh:
            doc = json.load(fh)
        policy = load_policy(args.policy)
    except (OSError, json.JSONDecodeError, yaml.YAMLError) as exc:
        print(f"gate: cannot read input: {exc}", file=sys.stderr)
        return 2

    if args.kind == "trivy":
        violations = evaluate_trivy(parse_trivy(doc), policy)
    else:
        violations = evaluate_checkov(parse_checkov(doc), policy)

    if violations:
        print(f"gate: FAIL ({len(violations)} violation(s))")
        for v in sorted(violations, key=lambda f: (-SEVERITY_ORDER.index(f.severity) if f.severity in SEVERITY_ORDER else 0, f.id)):
            print("  ", v)
        return 1
    print("gate: PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
