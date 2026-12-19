# DevSecOps-Shift-Left-Security: step-by-step guide

> Follow this document from top to bottom and you will have the whole project running on your own machine, understand every moving part, and know exactly what to change to build your own version. Commands are given for **Windows PowerShell** and for **macOS / Linux (bash)** wherever they differ.

## Contents

1. [What you are building](#what-you-are-building)
2. [Prerequisites](#prerequisites)
3. [Get the code](#get-the-code)
4. [Project map: what every file is for](#project-map-what-every-file-is-for)
5. [Set up your local environment](#set-up-your-local-environment)
6. [Build and understand it, step by step](#build-and-understand-it-step-by-step)
7. [Deploy the infrastructure](#deploy-the-infrastructure)
8. [Verify it works](#verify-it-works)
9. [How the CI pipeline protects you](#how-the-ci-pipeline-protects-you)
10. [Make it your own](#make-it-your-own)
11. [Troubleshooting](#troubleshooting)
12. [Clean up](#clean-up)
13. [Further reading](#further-reading)

## What you are building

A reusable CI security gate for a containerised service plus its Terraform. Every pull request is scanned for leaked secrets, insecure code, insecure infrastructure-as-code, vulnerable dependencies and image CVEs; the build **fails** on policy violations; and only images that pass are SBOM'd and signed.

![Architecture](architecture.svg)

*Figure 1: the architecture you will assemble. The same diagram, with a written walkthrough of every box and arrow, is in [architecture.md](architecture.md).*

| | |
|---|---|
| Difficulty | Intermediate |
| Time to reproduce | 3 to 5 hours including cloud deployment |
| What you need | Git, Python 3.11+, Terraform 1.5+, AWS CLI v2, Docker Desktop (with Compose v2), GNU Make (optional) |
| Cloud cost | Deploying the Terraform creates billable AWS resources; see [Clean up](#clean-up). Running the tests costs nothing. |

**How much has been verified.** The unit tests pass (5 tests on the last run). `terraform validate` passes for the Terraform in this repo, but it has **not** been applied to a real AWS account by the author, so read the plan carefully before you apply. Anything not listed here is a design described in the documentation rather than something measured.

## Prerequisites

Install each tool below, then run its check command. Every check should print a version number rather than an error.

| Tool | Windows (PowerShell) | macOS (Homebrew) | Check |
|---|---|---|---|
| Git | `winget install --id Git.Git -e` | `brew install git` | `git --version` |
| Python 3.12+ | `winget install --id Python.Python.3.12 -e` | `brew install python@3.12` | `python --version` |
| Terraform 1.5+ | `winget install --id Hashicorp.Terraform -e` | `brew install hashicorp/tap/terraform` | `terraform version` |
| AWS CLI v2 | `winget install --id Amazon.AWSCLI -e` | `brew install awscli` | `aws --version` |
| Docker Desktop (with Compose v2) | `winget install --id Docker.DockerDesktop -e` | `brew install --cask docker` | `docker compose version` |
| GNU Make (optional) | `winget install --id GnuWin32.Make -e` | `xcode-select --install` | `make --version` |

On Linux use your package manager (`apt`, `dnf`, ...) or the vendor's download page for the same tools.

**An AWS account** is also required for the deployment steps. Create one at <https://aws.amazon.com>, then create an IAM user or SSO profile for yourself (do not use the root user for daily work), and configure it:

```bash
aws configure sso        # recommended: short-lived credentials
# or: aws configure         # access key + secret for an IAM user
aws sts get-caller-identity   # prints the account you are about to change
```
Always run that last command before `terraform apply`. It prints the account ID and ARN that Terraform will act on. **Never paste that account ID into a public repository, issue or screenshot.**

## Get the code

```bash
git clone https://github.com/Maarioon/DevSecOps-Shift-Left-Security.git
cd DevSecOps-Shift-Left-Security
```
Look around before you run anything:

```bash
ls            # macOS / Linux
dir           # Windows
```
## Project map: what every file is for

| Path | What it is |
|---|---|
| `.editorconfig` | Editor formatting rules |
| `.github/workflows/security.yml` | YAML configuration |
| `.github/workflows/sign.yml` | YAML configuration |
| `.gitignore` | Files Git must never track (virtualenvs, state, secrets) |
| `LICENSE` | MIT license |
| `Makefile` | Shortcut targets: test, gate-iac |
| `README.md` | Project overview |
| `app/Dockerfile` | Container image build |
| `app/main.py` | Sample service: reads its DB password from the environment (injected by Vault/CI), never a literal. |
| `conftest.py` | pytest configuration so tests can import the project from the repo root |
| `docs/architecture.md` | Documentation |
| `docs/architecture.svg` | Architecture diagram (vector) |
| `docs/verify-signature.md` | Documentation |
| `examples/insecure/main.tf` | Terraform configuration (4 resources) |
| `examples/secure/main.tf` | Terraform configuration (7 resources) |
| `policy/policy.yml` | YAML configuration |
| `requirements-dev.txt` | Python dependencies |
| `rules/python-security.yml` | YAML configuration |
| `tests/test_gate.py` | Unit tests (5 test functions) |
| `tools/gate.py` | Normalise scanner output and apply one policy. |
| `vault/compose.yml` | YAML configuration |
| `vault/read_secret.py` | Fetch a KV v2 secret from Vault over its HTTP API (stdlib only). |
| `vault/seed.sh` | Shell script |

## Set up your local environment

**Step 1. Create an isolated Python environment** so this project's packages do not mix with anything else on your machine.

Windows PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```
If PowerShell refuses to run the script, run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once and retry.

macOS / Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
```
Your prompt now starts with `(.venv)`. Everything you install from here stays inside this folder.

**Step 2. Install the dependencies.**

```bash
pip install -r requirements-dev.txt
```
`requirements-dev.txt` lists exactly what is needed:

```text
pytest>=8
PyYAML>=6
ruff>=0.5
```
**Step 3. Run the tests.** This is the quickest way to prove your environment is correct.

```bash
python -m pytest -v
```
What you should see: every test line ending in `PASSED`, and a final summary like:

```text
5 passed, 1 warning in 0.15s
```
## Build and understand it, step by step

This is the heart of the guide. Each step explains **what** you are building, **why** it is designed that way, and shows the real code from this repository so you can copy the approach for your own project.

### Step 1. Sample service: reads its DB password from the environment (injected by Vault/CI),...

**What and why.** Sample service: reads its DB password from the environment (injected by Vault/CI), never a literal.

**Files for this step:** `app/main.py`

`app/main.py` explained: Sample service: reads its DB password from the environment (injected by Vault/CI), never a literal.

| Name | Kind | Signature | Notes |
|---|---|---|---|
| `db_password` | def | `() -> str` | Raises: `RuntimeError('DB_PASSWORD not set')` |
| `lookup` | def | `(conn: sqlite3.Connection, sku: str)` | see source |

**Reading guide.** Read the code in this order; each entry says what the function takes, what it decides, what it calls and what it gives back, so you can follow the logic before reading the lines.

- `db_password` (line 6)
  - **Decides on** `not pw`
  - **Calls** `RuntimeError`
  - **Returns** `pw`
  - **Raises** `RuntimeError('DB_PASSWORD not set')`
- `lookup` (line 13)
  - **Takes** `conn` (`sqlite3.Connection`), `sku` (`str`)
  - **Calls** `fetchone`, `execute`
  - **Returns** `conn.execute('SELECT qty FROM stock WHERE sku = ?', (sku,)).fetchone()`

<details>
<summary><code>app/main.py</code> (19 lines) &mdash; click to read the full file</summary>

```python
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
```

</details>

**Checkpoint 1.** Run `python -m pytest -v` again; the tests that exercise these files must still pass. If a test fails, the failure message names the exact function and the expected value.

### Step 2. Normalise scanner output and apply one policy.

**What and why.** Normalise scanner output and apply one policy.

**Files for this step:** `tools/gate.py`

`tools/gate.py` explained: Normalise scanner output and apply one policy. usage: gate.py trivy <trivy.json> --policy policy/policy.yml gate.py checkov <checkov.json> --policy policy/policy.yml Exit codes: 0 pass, 1 policy violation, 2 usage / input error.

| Name | Kind | Signature | Notes |
|---|---|---|---|
| `Finding` | class | `` | see source |
| `load_policy` | def | `(path: str) -> dict` | see source |
| `active_waivers` | def | `(policy: dict, today: dt.date | None=None) -> set[str]` | see source |
| `parse_trivy` | def | `(doc: dict) -> list[Finding]` | see source |
| `parse_checkov` | def | `(doc) -> list[Finding]` | see source |
| `evaluate_trivy` | def | `(findings: list[Finding], policy: dict, today=None) -> list[Finding]` | see source |
| `evaluate_checkov` | def | `(findings: list[Finding], policy: dict, today=None) -> list[Finding]` | see source |
| `main` | def | `(argv: list[str] | None=None) -> int` | see source |

**Reading guide.** Read the code in this order; each entry says what the function takes, what it decides, what it calls and what it gives back, so you can follow the logic before reading the lines.

- `load_policy` (line 34)
  - **Takes** `path` (`str`)
  - **Calls** `open`, `safe_load`
  - **Returns** `yaml.safe_load(fh) or {}`
- `active_waivers` (line 39)
  - **Takes** `policy` (`dict`), `today` (`dt.date | None`)
  - **Decides on** `isinstance(exp, str)`; `exp is None or exp >= today`
  - **Calls** `today`, `fromisoformat`
  - **Returns** `out`
- `parse_trivy` (line 51)
  - **Takes** `doc` (`dict`)
  - **Calls** `Finding`, `bool`
  - **Returns** `found`
- `parse_checkov` (line 66)
  - **Takes** `doc`
  - **Calls** `Finding`
  - **Returns** `found`
- `evaluate_trivy` (line 81)
  - **Takes** `findings` (`list[Finding]`), `policy` (`dict`), `today`
  - **Calls** `active_waivers`
  - **Returns** `[f for f in findings if f.severity in fail_on and f.id not in waived a`
- `evaluate_checkov` (line 92)
  - **Takes** `findings` (`list[Finding]`), `policy` (`dict`), `today`
  - **Decides on** `not policy.get('checkov', {}).get('fail_on_any', True)`
  - **Calls** `active_waivers`
  - **Returns** `[f for f in findings if f.id not in waived]`; `[]`
- `main` (line 99)
  - **Takes** `argv` (`list[str] | None`)
  - **Decides on** `args.kind == 'trivy'`; `violations`
  - **Calls** `ArgumentParser`, `add_argument`, `parse_args`, `print`, `load_policy`, `evaluate_trivy`, `evaluate_checkov`, `open`
  - **Returns** `0`; `1`; `2`

<details>
<summary><code>tools/gate.py</code> (128 lines) &mdash; click to read the full file</summary>

```python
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
```

</details>

**Checkpoint 2.** Run `python -m pytest -v` again; the tests that exercise these files must still pass. If a test fails, the failure message names the exact function and the expected value.

### Step 3. Fetch a KV v2 secret from Vault over its HTTP API (stdlib only).

**What and why.** Fetch a KV v2 secret from Vault over its HTTP API (stdlib only).

**Files for this step:** `vault/read_secret.py`

`vault/read_secret.py` explained: Fetch a KV v2 secret from Vault over its HTTP API (stdlib only).

| Name | Kind | Signature | Notes |
|---|---|---|---|
| `read` | def | `(path: str='app/db') -> dict` | see source |

**Reading guide.** Read the code in this order; each entry says what the function takes, what it decides, what it calls and what it gives back, so you can follow the logic before reading the lines.

- `read` (line 7)
  - **Takes** `path` (`str`)
  - **Calls** `Request`, `urlopen`, `load`
  - **Returns** `json.load(resp)['data']['data']`

<details>
<summary><code>vault/read_secret.py</code> (16 lines) &mdash; click to read the full file</summary>

```python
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
```

</details>

**Checkpoint 3.** Run `python -m pytest -v` again; the tests that exercise these files must still pass. If a test fails, the failure message names the exact function and the expected value.

### Running the code directly

These modules have a command-line entry point. Run each with `--help` first to see its options (modules without argparse will simply run):

```bash
python -m app.main --help
```

```bash
python -m tools.gate --help
```

```bash
python -m vault.read_secret --help
```

### Shortcut commands

The `Makefile` wraps the common commands. Available targets:

```text
test
gate-iac
```
Run one with `make <target>`. On Windows without `make`, open the `Makefile` and run the listed commands by hand.

### Environment variables this project reads

Set these in the same terminal before running the commands that need them. Never commit real values.

| Variable | Used in |
|---|---|
| `DB_PASSWORD` | `app/main.py` |
| `VAULT_ADDR` | `vault/read_secret.py` |
| `VAULT_TOKEN` | `vault/read_secret.py` |

Windows PowerShell:

```powershell
$env:DB_PASSWORD = "your-value-here"
$env:VAULT_ADDR = "your-value-here"
$env:VAULT_TOKEN = "your-value-here"
```
macOS / Linux:

```bash
export DB_PASSWORD="your-value-here"
export VAULT_ADDR="your-value-here"
export VAULT_TOKEN="your-value-here"
```
### Commands and notes from the project documentation

These sections come from the project's own README and cover the project-specific commands in the order the author uses them.

**Vault demo**

```bash
docker compose -f vault/compose.yml up -d
./vault/seed.sh                     # writes secret/app/db
VAULT_ADDR=http://127.0.0.1:8200 VAULT_TOKEN=dev-only-token python vault/read_secret.py
```

Dev mode, in-memory, throwaway token: this shows the access pattern, it is not a hardened Vault. For production use integrated storage, auto-unseal, AppRole or cloud auth, and short-lived dynamic database credentials.

## Deploy the infrastructure

> **Read this first.** The commands below create real AWS resources in your account, and some of them cost money while they exist. `terraform plan` is free and changes nothing, so always run it and read it before `apply`. When you finish experimenting run `terraform destroy` (see [Clean up](#clean-up)).

### Terraform root: `examples/insecure`

Files: `main.tf`. Providers: see versions.tf.

**Resources it creates and why each exists**

| Resource | Name | Purpose |
|---|---|---|
| `aws_s3_bucket` | `logs` | S3 bucket |
| `aws_s3_bucket_acl` | `logs` | Supporting resource; see the file |
| `aws_security_group` | `ssh_open` | Stateful firewall rules |
| `aws_iam_policy` | `admin` | Customer-managed IAM policy |

**Step 1. Move into the folder and download the providers**

```bash
cd examples/insecure
terraform init
```
`init` downloads the provider plugins and prepares the working directory. It is safe to run repeatedly.

**Step 2. Format and validate** (catches typos and wrong argument names without touching AWS)

```bash
terraform fmt -check
terraform validate
```
You should see `Success! The configuration is valid.`

**Step 3. (Optional) override variables.** Create `terraform.tfvars` next to the `.tf` files. It is git-ignored, so values stay private:

```hcl
# no variables to set
```
**Step 4. Preview the changes**

```bash
terraform plan -out tfplan
```
Read the list. `+` means create, `~` update in place, `-` destroy. On a first run you should see only `+` lines. If you see anything you do not understand, stop and ask before continuing.

**Step 5. Apply exactly the plan you reviewed**

```bash
terraform apply tfplan
```
**Step 6. Confirm the result**

```bash
terraform output
terraform state list
```
<details>
<summary><code>examples/insecure/main.tf</code> (27 lines) &mdash; click to read the full file</summary>

```hcl
# Deliberately insecure. Used to prove the IaC gate fails. Never apply this.
resource "aws_s3_bucket" "logs" {
  bucket = "example-insecure-logs"
}

resource "aws_s3_bucket_acl" "logs" {
  bucket = aws_s3_bucket.logs.id
  acl    = "public-read"
}

resource "aws_security_group" "ssh_open" {
  name = "ssh-open"
  ingress {
    from_port   = 22
    to_port     = 22
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }
}

resource "aws_iam_policy" "admin" {
  name = "everything"
  policy = jsonencode({
    Version   = "2012-10-17"
    Statement = [{ Effect = "Allow", Action = "*", Resource = "*" }]
  })
}
```

</details>

### Terraform root: `examples/secure`

Files: `main.tf`. Providers: see versions.tf.

**Resources it creates and why each exists**

| Resource | Name | Purpose |
|---|---|---|
| `aws_kms_key` | `logs` | Customer-managed encryption key (rotation on) used to encrypt data at rest |
| `aws_s3_bucket` | `logs` | S3 bucket |
| `aws_s3_bucket_public_access_block` | `logs` | Blocks all public access to a bucket |
| `aws_s3_bucket_versioning` | `logs` | Turns on object versioning for a bucket |
| `aws_s3_bucket_server_side_encryption_configuration` | `logs` | Default encryption for a bucket |
| `aws_security_group` | `ssh_restricted` | Stateful firewall rules |
| `aws_iam_policy` | `read_logs` | Customer-managed IAM policy |

**Step 1. Move into the folder and download the providers**

```bash
cd examples/secure
terraform init
```
`init` downloads the provider plugins and prepares the working directory. It is safe to run repeatedly.

**Step 2. Format and validate** (catches typos and wrong argument names without touching AWS)

```bash
terraform fmt -check
terraform validate
```
You should see `Success! The configuration is valid.`

**Step 3. (Optional) override variables.** Create `terraform.tfvars` next to the `.tf` files. It is git-ignored, so values stay private:

```hcl
# no variables to set
```
**Step 4. Preview the changes**

```bash
terraform plan -out tfplan
```
Read the list. `+` means create, `~` update in place, `-` destroy. On a first run you should see only `+` lines. If you see anything you do not understand, stop and ask before continuing.

**Step 5. Apply exactly the plan you reviewed**

```bash
terraform apply tfplan
```
**Step 6. Confirm the result**

```bash
terraform output
terraform state list
```
<details>
<summary><code>examples/secure/main.tf</code> (55 lines) &mdash; click to read the full file</summary>

```hcl
resource "aws_kms_key" "logs" {
  description         = "logs bucket key"
  enable_key_rotation = true
}

resource "aws_s3_bucket" "logs" {
  bucket = "example-secure-logs"
}

resource "aws_s3_bucket_public_access_block" "logs" {
  bucket                  = aws_s3_bucket.logs.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_versioning" "logs" {
  bucket = aws_s3_bucket.logs.id
  versioning_configuration { status = "Enabled" }
}

resource "aws_s3_bucket_server_side_encryption_configuration" "logs" {
  bucket = aws_s3_bucket.logs.id
  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm     = "aws:kms"
      kms_master_key_id = aws_kms_key.logs.arn
    }
  }
}

resource "aws_security_group" "ssh_restricted" {
  name        = "ssh-restricted"
  description = "SSH from the bastion subnet only"
  ingress {
    description = "ssh from bastion"
    from_port   = 22
    to_port     = 22
    protocol    = "tcp"
    cidr_blocks = ["10.0.1.0/24"]
  }
}

data "aws_iam_policy_document" "read_logs" {
  statement {
    actions   = ["s3:GetObject"]
    resources = ["${aws_s3_bucket.logs.arn}/*"]
  }
}

resource "aws_iam_policy" "read_logs" {
  name   = "read-logs"
  policy = data.aws_iam_policy_document.read_logs.json
}
```

</details>

## Verify it works

The tests are the executable specification of the behaviour. Run them all, then one file or one test while you work:

```bash
python -m pytest -v
python -m pytest tests/ -k <word-in-test-name> -v
```
| Test file | Test | What it proves |
|---|---|---|
| `tests/test_gate.py` | `test_trivy_flags_fixable_high_and_critical_only` | Trivy flags fixable high and critical only. |
| `tests/test_gate.py` | `test_expired_waiver_does_not_apply` | Expired waiver does not apply. |
| `tests/test_gate.py` | `test_active_waiver_suppresses_checkov_finding` | Active waiver suppresses checkov finding. |
| `tests/test_gate.py` | `test_checkov_accepts_list_of_reports` | Checkov accepts list of reports. |
| `tests/test_gate.py` | `test_cli_exit_codes` | Cli exit codes. |

To see that a test genuinely protects behaviour, break the code on purpose (for example change a threshold constant), run the tests, watch the matching test fail with a clear message, then undo the change.

## How the CI pipeline protects you

This repository has no CI workflow. To add one, create `.github/workflows/ci.yml` that installs the dependencies and runs the test command above.

## Make it your own

Follow this checklist to turn the project into your own, not a copy of mine:

1. **Fork or copy.** Click *Fork* on GitHub (or `git clone` then delete `.git` and run `git init`) so history starts clean.
2. **Rename identifiers.** Search for the project's resource and package names and replace them with yours: `git grep -n "<old-name>"`.
3. **Set your own values.** Put your region, domain names and sizing in `terraform.tfvars`; nothing account-specific is committed. Never commit state files or credentials.
4. **Change one resource at a time.** Edit a `.tf` file, run `terraform plan`, read the diff, apply, and commit. Small steps are easy to roll back.
5. **Keep the tests green.** They are your safety net when you change thresholds, schemas or rules.
6. **Update the diagram** in `docs/architecture.svg` and the notes in `docs/architecture.md` whenever the design changes, so the documentation stays true.
7. **Never commit secrets or account IDs.** Use environment variables or a secret manager; `.gitignore` already excludes common secret files.

## Troubleshooting

| Symptom | Likely cause | Fix |
|---|---|---|
| `python` is not recognized | Python not on PATH | Reinstall and tick *Add python.exe to PATH*; or use `py` on Windows |
| `ModuleNotFoundError` when running tests | Virtual environment not active or dependencies not installed | Activate `.venv`, then re-run the install command |
| PowerShell: *running scripts is disabled* | Execution policy | `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` |
| `pytest` collects 0 tests | Wrong directory | Run it from the repository root, where `conftest.py` lives |
| `Error: No valid credential sources found` | AWS credentials missing or expired | `aws sso login` or `aws configure`, then `aws sts get-caller-identity` |
| `AccessDenied` during apply | The IAM identity lacks permission | Attach the permissions the failing service needs; the message names the action |
| `BucketAlreadyExists` / name taken | S3 and some other names are global | Add a unique suffix variable to the name |
| `Error acquiring the state lock` | A previous run was interrupted | Confirm nobody else is running, then `terraform force-unlock <ID>` |
| Plan wants to destroy something unexpectedly | Resource renamed or moved | Use `terraform state mv` or a `moved` block instead of recreating |
| Provider download fails (`PROTOCOL_ERROR`, timeout) | Flaky network | Re-run `terraform init`; set `TF_PLUGIN_CACHE_DIR` to cache providers |
| `Cannot connect to the Docker daemon` | Docker Desktop not running | Start it and wait for the whale icon to settle |
| Port already allocated | Another program uses the port | Stop it or change the left side of the port mapping |
| Container keeps restarting | Dependency not ready or bad config | `docker compose logs <service>` |

## Clean up

Destroy cloud resources as soon as you finish so they stop costing money:

```bash
terraform destroy
```
Review the list, type `yes`, and wait. Afterwards check the AWS console (or `terraform state list`, which should be empty). Some resources such as KMS keys are scheduled for deletion after a waiting period; that is normal.

Leave the Python environment with `deactivate` and delete the `.venv` folder when you no longer need it.

## Further reading

- [Terraform AWS provider docs](https://registry.terraform.io/providers/hashicorp/aws/latest/docs)
- [Argo CD and Argo Rollouts docs](https://argo-rollouts.readthedocs.io/)
- [pytest documentation](https://docs.pytest.org/)
- [AWS documentation](https://docs.aws.amazon.com/)

- Architecture write-up for this repo: [architecture.md](architecture.md)

