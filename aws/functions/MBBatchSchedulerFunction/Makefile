# SAM build target for MBBatchSchedulerFunction.
# SAM calls `make build-MBBatchSchedulerFunction ARTIFACTS_DIR=<build-output-dir>`.
# This function only uses boto3 (Lambda runtime) — no source modules to copy,
# no extra pip installs needed.

build-MBBatchSchedulerFunction:
	# Copy the handler — no additional deps or source modules required
	cp handler.py "$(ARTIFACTS_DIR)/"
