set windows-shell := ["pwsh", "-NoLogo", "-NoProfile", "-Command"]

deps:
    vx uv pip install --python "{{env_var('PUBLISHER_TEST_PYTHON')}}" --target "{{env_var('PUBLISHER_TEST_DEPS')}}" "pyblish-base==1.8.12" "qtpy>=2.4,<3"
    vx uv pip install --python "{{env_var('PUBLISHER_TEST_PYTHON')}}" --target "{{env_var('PUBLISHER_TEST_DEPS')}}" --no-deps -r requirements/host-tests.txt

test:
    vx uv run --no-project --python 3.11 python scripts/check.py

lint:
    vx uvx ruff check src tests scripts
    vx uvx ruff format --check src tests scripts

web-install:
    cd frontend && vx node@22 ../scripts/npm.cjs ci --ignore-scripts
    vx node@22 frontend/node_modules/esbuild/install.js

web-build:
    vx node@22 frontend/node_modules/typescript/bin/tsc --noEmit -p frontend
    cd frontend && vx node@22 node_modules/vite/bin/vite.js build

web-test:
    cd frontend && vx node@22 node_modules/vitest/vitest.mjs run

check: test lint web-test web-build

package: web-build
    vx uv run --no-project --python 3.11 --with build python -m build
    vx uv run --no-project --python 3.11 python scripts/check_package.py

demo:
    vx uv run --with .[standalone] python -m pyblish_auroraview --demo
