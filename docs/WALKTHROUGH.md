# Hands-on walkthrough: shift-left security gates in CI

"Shift left" means finding security problems when the code is written, not after release. You will assemble six automatic gates that every pull request must pass (secrets, static analysis, infrastructure-as-code scanning, image scanning, dynamic scanning, signing) and a small **policy engine** that decides what counts as a failure and who may waive it, with an expiry date.

Time: about 2 hours. You need Python 3.11+, Git, Docker Desktop and a GitHub fork (the pipeline runs on GitHub Actions). Cloud accounts are not needed.

---

## The gates, in the order a change meets them

| Gate | Tool | Question it answers | Where |
|---|---|---|---|
| Unit | ruff, pytest | Is the code correct and tidy? | job `unit` |
| Secrets | gitleaks | Did anyone commit a credential, anywhere in history? | job `secrets` (`fetch-depth: 0` so it scans history) |
| SAST | semgrep | Does the code contain dangerous patterns? | job `sast`, custom rules in `rules/` |
| IaC | checkov | Is the Terraform insecure? | job `iac` |
| Image | trivy | Does the container ship known vulnerabilities? | job `image` |
| DAST | OWASP ZAP baseline | Does the running service show common web weaknesses? | job `dast` |
| Supply chain | syft SBOM, cosign | Can we prove what is inside the image and who built it? | workflow `sign.yml` |

---

## Step 1. Run the unit tests and the policy engine locally

```powershell
git clone https://github.com/Maarioon/DevSecOps-Shift-Left-Security.git
cd DevSecOps-Shift-Left-Security
python -m venv .venv; .\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
pytest -q
```

Expected: `5 passed`. The tests cover `tools/gate.py`, the piece that turns scanner output into a pass or fail.

---

## Step 2. Understand the policy gate (`tools/gate.py` + `policy/policy.yml`)

Scanners print findings; they do not decide your risk appetite. Decision logic belongs in **versioned policy**, reviewed like code. `policy/policy.yml`:

```yaml
trivy:
  fail_on: [CRITICAL, HIGH]
  ignore_unfixed: true
checkov:
  fail_on_any: true
waivers:
  - id: CKV_AWS_144
    reason: "single-region dev workload; replication not required"
    owner: platform-team
    expires: 2027-03-31
```

- Image rule: fail on CRITICAL or HIGH vulnerabilities, but ignore ones with **no fix available** (`ignore_unfixed`) because the team cannot act on them yet.
- IaC rule: fail on any checkov finding that is not waived.
- A **waiver** names the check, a reason, an owner and an **expiry date**. After `expires`, `active_waivers` stops honouring it and the finding blocks the build again. Exceptions that never expire become permanent holes; this makes every exception a decision someone must renew.

Try it with a fake Trivy report (this is the real output from running it):

```powershell
@'
{"Results":[{"Target":"app:ci (debian)","Vulnerabilities":[
 {"VulnerabilityID":"CVE-2099-0001","Severity":"CRITICAL","PkgName":"libfoo","InstalledVersion":"1.0","FixedVersion":"1.1"},
 {"VulnerabilityID":"CVE-2099-0002","Severity":"HIGH","PkgName":"libbar","InstalledVersion":"2.0"},
 {"VulnerabilityID":"CVE-2099-0003","Severity":"LOW","PkgName":"libbaz","InstalledVersion":"3.0","FixedVersion":"3.1"}]}]}
'@ | Set-Content trivy-demo.json
python tools/gate.py trivy trivy-demo.json --policy policy/policy.yml
```

```text
gate: FAIL (1 violation(s))
    CRITICAL CVE-2099-0001  app:ci (debian):libfoo@1.0
```

Why only one violation of three? `CVE-2099-0001` is CRITICAL and fixable: **blocks**. `CVE-2099-0002` is HIGH but has no `FixedVersion`: ignored by `ignore_unfixed`. `CVE-2099-0003` is LOW: below the threshold. Exit code 1 fails the CI step. An empty report prints `gate: PASS` and exits 0; an unreadable file exits 2 (so a broken scanner can never silently pass).

**Exercise:** add `CVE-2099-0001` as a waiver with a future `expires` and rerun: PASS. Set `expires` to a past date: FAIL again.

---

## Step 3. Secrets and code patterns

- **gitleaks** scans the whole git history for credential shapes (keys, tokens). History matters: a secret deleted in the next commit is still compromised.
- **semgrep** runs your own rules in `rules/python-security.yml` plus the community `p/python` set, with `--error` so any finding fails the build. The custom rules forbid `subprocess(..., shell=True)` (command injection), hard-coded `password = "..."` style literals, `yaml.load` without a safe loader and MD5 for passwords.

`app/main.py` is written to *pass* those rules: the DB password is read from `DB_PASSWORD` and the missing case raises an error; the SQL uses a parameterised query (`?` placeholder) instead of string formatting. Introduce a violation on a branch (for example `password = "hunter22hunter"` in `app/main.py`), push, and see `secrets` or `sast` fail; remove it and the checks recover.

---

## Step 4. Infrastructure-as-code scanning with proof the gate works

`examples/insecure/main.tf` is *deliberately* bad: a public-read bucket ACL, SSH open to `0.0.0.0/0`, and an IAM policy with `Action: "*"` on `Resource: "*"`. `examples/secure/main.tf` fixes each: KMS key with rotation, public access block, versioning, KMS encryption, SSH limited to a bastion range.

The `iac` job does something clever that you should copy for any gate you build:

1. Scan the **insecure** fixture and require the gate to **fail**. If it passes, the pipeline errors with *"the gate passed on the insecure fixture; the gate is broken"*.
2. Scan the **secure** fixture and require the gate to **pass**.

A security check that has never been seen failing is a check you cannot trust. These two fixtures are the regression tests for your scanner configuration.

Never apply the insecure example. It exists only to be scanned.

---

## Step 5. Image scanning and dynamic scanning

- `image` job: builds `app/Dockerfile` (non-root user, minimal files), runs Trivy with `exit-code: "0"` (so Trivy itself never fails the job) and pipes its JSON report to **your** policy via `tools/gate.py trivy ...`. The decision is yours, not the tool's default.
- `dast` job: starts a sample nginx target and runs the OWASP ZAP baseline scan against `http://localhost:8080` with `fail_action: true`. Baseline mode is passive: it spiders and inspects responses and headers; it does not attack. Replace the nginx target with your own service started in the job.

---

## Step 6. Sign what you ship (`sign.yml`)

On every push to `main`:

1. Build and push `ghcr.io/<owner>/<repo>:<sha>`.
2. **syft** (`anchore/sbom-action`) produces an SPDX **SBOM** (a bill of materials: every package inside the image).
3. **cosign** signs the image and attaches the SBOM as an attestation using **keyless** signing: the job's GitHub OIDC identity (`id-token: write`) gets a short-lived certificate, so there is no private key to store or leak.

Verify later (replace the placeholders):

```powershell
cosign verify ghcr.io/<owner>/<repo>@sha256:<digest> `
  --certificate-identity-regexp "https://github.com/<owner>/<repo>/.*" `
  --certificate-oidc-issuer https://token.actions.githubusercontent.com
```

---

## Step 7. Secrets in practice with Vault (local)

`vault/compose.yml` starts a dev-mode Vault, `vault/seed.sh` writes a random password to `secret/app/db`, and `vault/read_secret.py` shows an application reading it at runtime. Dev-mode Vault is in-memory with a fixed root token and exists only for learning; never use it for real secrets. The principle to take away: the application receives secrets at run time from a secret manager, and the repository contains none.

---

## Step 8. Wire it into your own repository

1. Copy `.github/workflows/security.yml`, `policy/`, `rules/` and `tools/gate.py` into your project.
2. Change the paths in the `ruff` and `semgrep` commands to your source folders.
3. Start in **report-only** mode (`|| true`) for a week, fix the noise, then make each job required in branch protection one at a time.
4. Keep a waiver list with owners and expiry dates; review it monthly.

## Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| gitleaks finds a secret that was already removed | It is in history | Rotate the secret first; rewriting history is secondary |
| semgrep flags a rule you disagree with | Rule too broad | Add a justified `# nosemgrep: <rule-id>` or narrow the rule |
| `gate: cannot read input` (exit 2) | Scanner crashed so no report | Fix the scanner step; do not ignore exit 2 |
| ZAP reports warnings on nginx | Missing security headers on the sample target | Expected for the demo target; add headers on your real service |
| cosign verify fails | Wrong identity regex or issuer | Use the exact workflow identity and the Actions OIDC issuer |
