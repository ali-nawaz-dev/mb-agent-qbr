# SAM build target for MBBrandSummaryIngestFunction.
# SAM calls `make build-MBBrandSummaryIngestFunction ARTIFACTS_DIR=<build-output-dir>`.
# Heavy data-processing libs (pandas, numpy, etc.) are supplied by
# MBDataProcessingLayer — only source modules are copied here.

PROJECT_ROOT := $(abspath $(CURDIR)/../../..)

build-MBBrandSummaryIngestFunction:
	# Install function-specific Python dependencies
	pip install -r requirements.txt -t "$(ARTIFACTS_DIR)" --upgrade --quiet

	# Copy the handler entry point
	cp handler.py "$(ARTIFACTS_DIR)/"

	# Copy source modules needed by ingestion_worker + ingestion_pipeline
	cp -r "$(PROJECT_ROOT)/workers"  "$(ARTIFACTS_DIR)/"
	cp -r "$(PROJECT_ROOT)/parsers"  "$(ARTIFACTS_DIR)/"
	cp -r "$(PROJECT_ROOT)/store"    "$(ARTIFACTS_DIR)/"
	cp -r "$(PROJECT_ROOT)/models"   "$(ARTIFACTS_DIR)/"
	cp -r "$(PROJECT_ROOT)/config"   "$(ARTIFACTS_DIR)/"

	# Clean up bytecode
	find "$(ARTIFACTS_DIR)" -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	find "$(ARTIFACTS_DIR)" -name "*.pyc" -delete 2>/dev/null || true
