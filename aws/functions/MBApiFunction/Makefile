# SAM build target for MBApiFunction.
# SAM calls `make build-MBApiFunction ARTIFACTS_DIR=<build-output-dir>`.
# This Makefile installs function-specific deps and copies all source modules
# that app/ depends on into the artifacts directory.

PROJECT_ROOT := $(abspath $(CURDIR)/../../..)

build-MBApiFunction:
	# Install function-specific Python dependencies
	pip install -r requirements.txt -t "$(ARTIFACTS_DIR)" --upgrade --quiet

	# Copy the handler entry point
	cp handler.py "$(ARTIFACTS_DIR)/"

	# Copy application source modules needed by the FastAPI app
	cp -r "$(PROJECT_ROOT)/app"      "$(ARTIFACTS_DIR)/"
	cp -r "$(PROJECT_ROOT)/store"    "$(ARTIFACTS_DIR)/"
	cp -r "$(PROJECT_ROOT)/models"   "$(ARTIFACTS_DIR)/"
	cp -r "$(PROJECT_ROOT)/agents"   "$(ARTIFACTS_DIR)/"
	cp -r "$(PROJECT_ROOT)/tools"    "$(ARTIFACTS_DIR)/"
	cp -r "$(PROJECT_ROOT)/services" "$(ARTIFACTS_DIR)/"
	cp -r "$(PROJECT_ROOT)/workers"  "$(ARTIFACTS_DIR)/"
	cp -r "$(PROJECT_ROOT)/parsers"  "$(ARTIFACTS_DIR)/"
	cp -r "$(PROJECT_ROOT)/qbr_agent" "$(ARTIFACTS_DIR)/"
	cp -r "$(PROJECT_ROOT)/config"   "$(ARTIFACTS_DIR)/"

	# Copy static assets (PPTX master template lives here)
	@if [ -d "$(PROJECT_ROOT)/assets" ]; then cp -r "$(PROJECT_ROOT)/assets" "$(ARTIFACTS_DIR)/"; fi

	# Remove bytecode and caches to keep the package lean
	find "$(ARTIFACTS_DIR)" -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	find "$(ARTIFACTS_DIR)" -name "*.pyc" -delete 2>/dev/null || true
