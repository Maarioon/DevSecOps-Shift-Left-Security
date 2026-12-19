# DevSecOps-Shift-Left-Security

> **New here? Start with the [step-by-step guide](docs/STEP-BY-STEP.md)** and the **[hands-on walkthrough](docs/WALKTHROUGH.md).** The guide walks through prerequisites, setup, building each component, deploying, verifying, troubleshooting and adapting the project to your own.

A reusable CI security gate for a containerised service plus its Terraform. Every pull request is scanned for leaked secrets, insecure code, insecure infrastructure-as-code, vulnerable dependencies and image CVEs; the build **fails** on policy violations; and only images that pass are SBOM'd and signed.

![Architecture](docs/architecture.svg)

## Gates

| Stage | Tool | Fails the build when |
|---|---|---|
| Secrets | gitleaks | any secret in the diff or history |
| SAST | Semgrep (`rules/` + registry `p/python`) | any `ERROR` finding |
| IaC | Checkov (+ tfsec rules via Checkov) | a failed check not in `policy/policy.yml` waivers |
| Image | Trivy | HIGH/CRITICAL with a fix available, per `policy.yml` thresholds |
| Supply chain | Syft + Cosign | SBOM is generated for every image; signing happens only on `main` after all gates pass |
| DAST | OWASP ZAP baseline | new medium+ alerts against the running container |
| Secrets runtime | HashiCorp Vault (dev compose) | demonstrates fetching DB creds at runtime instead of baking them in |

Scanner output differs per tool, so `tools/gate.py` normalises Trivy and Checkov JSON and applies **one** policy file. That keeps the rules reviewable in one place, makes waivers explicit (with owner and expiry date) and gives the gate unit tests.

## Proof that the gate works

`examples/insecure/` is a deliberately bad Terraform module (public S3 bucket, open SSH, wildcard IAM). `examples/secure/` is the fixed version. CI runs the gate against both and asserts that the first **fails** and the second **passes**. A gate nobody has seen fail is not evidence.

```bash
make gate-iac          # needs checkov installed: expected result: insecure FAIL, secure PASS
python tools/gate.py trivy reports/trivy.json --policy policy/policy.yml
python -m pytest       # gate logic unit tests
```

## Policy

`policy/policy.yml`:

```yaml
trivy:
  fail_on: [CRITICAL, HIGH]
  ignore_unfixed: true
checkov:
  fail_on_any: true
waivers:
  - id: CKV_AWS_144         # cross-region replication
    reason: "single-region dev workload"
    owner: platform-team
    expires: 2027-03-31
```

Expired waivers stop working automatically, so exceptions cannot silently become permanent.

## Vault demo

```bash
docker compose -f vault/compose.yml up -d
./vault/seed.sh                     # writes secret/app/db
VAULT_ADDR=http://127.0.0.1:8200 VAULT_TOKEN=dev-only-token python vault/read_secret.py
```

Dev mode, in-memory, throwaway token: this shows the access pattern, it is not a hardened Vault. For production use integrated storage, auto-unseal, AppRole or cloud auth, and short-lived dynamic database credentials.

## Layout

```
tools/gate.py           policy engine (Trivy / Checkov JSON -> exit code)
policy/policy.yml       thresholds and waivers
rules/                  custom Semgrep rules
examples/               insecure and secure Terraform fixtures
app/                    sample service scanned by the pipeline
vault/                  dev Vault + client
.github/workflows/      security.yml (gates), sign.yml (SBOM + Cosign)
tests/                  gate unit tests
```

## License

MIT
