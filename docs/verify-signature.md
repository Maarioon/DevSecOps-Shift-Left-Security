# Verifying a signed image

```bash
cosign verify ghcr.io/OWNER/REPO@sha256:<digest> \
  --certificate-identity-regexp 'https://github.com/OWNER/REPO/.github/workflows/sign.yml@refs/heads/main' \
  --certificate-oidc-issuer https://token.actions.githubusercontent.com
```

Deploy-side admission control (Kyverno or Sigstore policy-controller) should run this same check, so unsigned or differently-signed images cannot start in the cluster.
