PYTHON ?= python3
.PHONY: all host assets fetch-assets check test stage target module clean
all: host
stage:
	$(PYTHON) tools/stage.py
	$(PYTHON) tools/stage.py --reference
host: stage
	$(MAKE) -C build/mfilm/ml-dev/filmos/sim out/sim out/devtest out/devtest-arm out/mkcr2 out/graintest
	$(MAKE) -C build/reference/ml-dev/filmos/sim out/sim out/devtest out/devtest-arm out/mkcr2 out/graintest
	$(PYTHON) tools/build_host.py
fetch-assets: stage
	$(PYTHON) build/mfilm/ml-dev/films/getluts.py
assets: host
	$(PYTHON) build/mfilm/ml-dev/filmos/tools/gentables.py build/assets/tables --films build/mfilm/ml-dev/filmos/sim/out/FOSFILMS.BIN --devtest build/mfilm/ml-dev/filmos/sim/out/devtest
check:
	$(PYTHON) tools/audit.py --check
	$(PYTHON) tools/parity.py --check
test: host
	$(PYTHON) -m unittest discover -s tests -v
target:
	$(PYTHON) tools/build_target.py
module:
	$(PYTHON) tools/build_module.py
clean:
	rm -rf build/mfilm build/assets build/test build/prototype
