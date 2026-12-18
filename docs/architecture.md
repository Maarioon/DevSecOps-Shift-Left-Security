# Architecture

![Architecture](architecture.svg)

Gates run in parallel on every pull request. Trivy and Checkov results are normalised by `tools/gate.py` and judged against a single `policy/policy.yml`. On `main`, only after the gates pass, the image is built by digest, an SBOM is generated and the image and SBOM are signed with Cosign using the workflow's OIDC identity, so there is no signing key to protect.
