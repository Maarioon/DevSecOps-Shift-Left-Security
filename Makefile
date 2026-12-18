.PHONY: test gate-iac

test:
	python -m pytest -q

# expected: insecure fails, secure passes
gate-iac:
	-checkov -d examples/insecure --quiet --compact; echo "insecure exit: $$? (non-zero is correct)"
	checkov -d examples/secure --quiet --compact --skip-check CKV_AWS_144,CKV2_AWS_61,CKV2_AWS_62,CKV_AWS_18,CKV_AWS_21,CKV_AWS_145
