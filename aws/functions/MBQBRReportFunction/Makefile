# SAM build target for MBQBRReportFunction.
# SAM calls `make build-MBQBRReportFunction ARTIFACTS_DIR=<build-output-dir>`.
# Heavy deps are supplied by MBDataProcessingLayer and MBAILibsLayer —
# only source modules + the handler are copied here.

PROJECT_ROOT := $(abspath $(CURDIR)/../../..)

build-MBQBRReportFunction:
	# Install function-specific Python dependencies
	pip install -r requirements.txt -t "$(ARTIFACTS_DIR)" --upgrade --quiet

	# Copy the handler entry point
	cp handler.py "$(ARTIFACTS_DIR)/"

	# Copy all source modules needed by the full QBR pipeline
	cp -r "$(PROJECT_ROOT)/workers"   "$(ARTIFACTS_DIR)/"
	cp -r "$(PROJECT_ROOT)/qbr_agent" "$(ARTIFACTS_DIR)/"
	cp -r "$(PROJECT_ROOT)/parsers"   "$(ARTIFACTS_DIR)/"
	cp -r "$(PROJECT_ROOT)/store"     "$(ARTIFACTS_DIR)/"
	cp -r "$(PROJECT_ROOT)/models"    "$(ARTIFACTS_DIR)/"
	cp -r "$(PROJECT_ROOT)/agents"    "$(ARTIFACTS_DIR)/"
	cp -r "$(PROJECT_ROOT)/tools"     "$(ARTIFACTS_DIR)/"
	cp -r "$(PROJECT_ROOT)/services"  "$(ARTIFACTS_DIR)/"
	cp -r "$(PROJECT_ROOT)/config"    "$(ARTIFACTS_DIR)/"

	# Copy PPTX master template asset (needed by deck_assembler.py)
	@if [ -d "$(PROJECT_ROOT)/assets" ]; then cp -r "$(PROJECT_ROOT)/assets" "$(ARTIFACTS_DIR)/"; fi

	# Clean up bytecode
	find "$(ARTIFACTS_DIR)" -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	find "$(ARTIFACTS_DIR)" -name "*.pyc" -delete 2>/dev/null || true
