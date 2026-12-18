import datetime as dt
import json

import gate

POLICY = {
    "trivy": {"fail_on": ["CRITICAL", "HIGH"], "ignore_unfixed": True},
    "checkov": {"fail_on_any": True},
    "waivers": [
        {"id": "CKV_AWS_144", "expires": "2027-03-31"},
        {"id": "CVE-2020-0001", "expires": "2024-01-01"},
    ],
}

TRIVY = {
    "Results": [
        {
            "Target": "app:ci (debian)",
            "Vulnerabilities": [
                {"VulnerabilityID": "CVE-2024-1", "Severity": "CRITICAL", "PkgName": "libx", "InstalledVersion": "1", "FixedVersion": "2"},
                {"VulnerabilityID": "CVE-2024-2", "Severity": "HIGH", "PkgName": "liby", "InstalledVersion": "1"},
                {"VulnerabilityID": "CVE-2024-3", "Severity": "MEDIUM", "PkgName": "libz", "InstalledVersion": "1", "FixedVersion": "2"},
                {"VulnerabilityID": "CVE-2020-0001", "Severity": "HIGH", "PkgName": "old", "InstalledVersion": "1", "FixedVersion": "9"},
            ],
        }
    ]
}

CHECKOV = {
    "results": {
        "failed_checks": [
            {"check_id": "CKV_AWS_20", "file_path": "/main.tf", "resource": "aws_s3_bucket.a"},
            {"check_id": "CKV_AWS_144", "file_path": "/main.tf", "resource": "aws_s3_bucket.a"},
        ]
    }
}


def test_trivy_flags_fixable_high_and_critical_only():
    ids = {f.id for f in gate.evaluate_trivy(gate.parse_trivy(TRIVY), POLICY, dt.date(2026, 6, 1))}
    # CVE-2024-2 has no fix -> ignored; CVE-2024-3 is MEDIUM -> ignored
    assert ids == {"CVE-2024-1", "CVE-2020-0001"}


def test_expired_waiver_does_not_apply():
    waived = gate.active_waivers(POLICY, dt.date(2026, 6, 1))
    assert "CKV_AWS_144" in waived
    assert "CVE-2020-0001" not in waived


def test_active_waiver_suppresses_checkov_finding():
    ids = {f.id for f in gate.evaluate_checkov(gate.parse_checkov(CHECKOV), POLICY, dt.date(2026, 6, 1))}
    assert ids == {"CKV_AWS_20"}


def test_checkov_accepts_list_of_reports():
    assert len(gate.parse_checkov([CHECKOV, CHECKOV])) == 4


def test_cli_exit_codes(tmp_path, capsys):
    pol = tmp_path / "p.yml"
    pol.write_text("trivy:\n  fail_on: [CRITICAL]\n")
    bad = tmp_path / "t.json"
    bad.write_text(json.dumps(TRIVY))
    assert gate.main(["trivy", str(bad), "--policy", str(pol)]) == 1
    assert "FAIL" in capsys.readouterr().out

    clean = tmp_path / "c.json"
    clean.write_text(json.dumps({"Results": []}))
    assert gate.main(["trivy", str(clean), "--policy", str(pol)]) == 0
    assert gate.main(["trivy", str(tmp_path / "missing.json"), "--policy", str(pol)]) == 2
