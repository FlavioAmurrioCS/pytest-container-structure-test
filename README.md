# pytest-container-structure-test

[![Tests](https://github.com/FlavioAmurrioCS/pytest-container-structure-test/actions/workflows/main.yaml/badge.svg?branch=main)](https://github.com/FlavioAmurrioCS/pytest-container-structure-test/actions/workflows/main.yaml?query=branch%3Amain)
[![PyPI - Version](https://img.shields.io/pypi/v/pytest-container-structure-test.svg)](https://pypi.org/project/pytest-container-structure-test)
[![PyPI - Python Version](https://img.shields.io/pypi/pyversions/pytest-container-structure-test.svg)](https://pypi.org/project/pytest-container-structure-test)

A pytest plugin that runs
[container-structure-test](https://github.com/GoogleContainerTools/container-structure-test)
configs. Each test in your YAML config becomes its own pytest test, next to your
Python tests.

```console
$ pytest -v
structure.yaml::command:os-release PASSED                    [ 25%]
structure.yaml::command:gunicorn-installed PASSED            [ 50%]
structure.yaml::file-existence:app-dir PASSED                [ 75%]
test_app.py::test_healthcheck PASSED                         [100%]
```

## Install

```sh
pip install pytest-container-structure-test
```

It needs Python 3.11 or newer. Version 0.0.3 is the last one that runs on Python
3.10.

The plugin runs the `container-structure-test` binary from your `PATH`. You can
install it in any of these ways:

- Run `pip install container-structure-test`. The
  [PyPI wheel](https://pypi.org/project/container-structure-test/) puts the
  binary in your environment.
- Use Homebrew or a release, as the
  [upstream instructions](https://github.com/GoogleContainerTools/container-structure-test#installation)
  describe.
- Set `PYTEST_CONTAINER_STRUCTURE_TEST_BINARY` to the path of a binary.

You need a running Docker daemon to run the tests, but not to collect them.

## Usage

List your config files and the image for each one in the
`container_structure_tests` option of your pytest configuration. Each entry has
the form `<path/to/config.yaml>=<image>`:

```toml
# pyproject.toml
[tool.pytest.ini_options]
container_structure_tests = [
  "tests/structure/web.yaml=myorg/web:${WEB_VERSION:-latest}",
  "tests/structure/db.yaml=${DB_IMAGE}",
  "tests/structure/cli.yaml=myorg/cli:latest",
]
```

Paths are relative to the pytest root directory, and must be in a directory that
pytest collects, such as `tests/`.

The image can use environment variables, so its name or tag can come from CI:

- `$VAR` or `${VAR}` uses the variable. An unset variable is a collection error.
- `${VAR:-default}` uses `default` when `VAR` is unset or empty, so local runs
  work without it.

The plugin expands them when it collects the config file, so a `conftest.py` can
set them first. See
[Compute image values in Python](#compute-image-values-in-python).

Write the config files as `container-structure-test` expects them:

```yaml
# tests/structure/web.yaml
schemaVersion: 2.0.0
commandTests:
  - name: gunicorn-installed
    command: gunicorn
    args: [--version]
fileExistenceTests:
  - name: app-dir
    path: /app
    shouldExist: true
metadataTest:
  exposedPorts: ["8000"]
```

Then run pytest. Every entry in `commandTests`, `fileExistenceTests`,
`fileContentTests` and `licenseTests` becomes a pytest test, and so does the
`metadataTest` block. A failure shows the errors, stdout and stderr that the tool
reported:

```console
$ pytest -v tests/
tests/structure/web.yaml::command:gunicorn-installed PASSED
tests/structure/web.yaml::file-existence:app-dir FAILED
tests/structure/web.yaml::metadata PASSED
tests/test_app.py::test_healthcheck PASSED

=================================== FAILURES ===================================
______________________ structure/web.yaml::file-existence:app-dir _____________
File Existence Test: app-dir: FAIL
error: Expected file /app to exist but it does not
```

## Test several images, configs and platforms

Use suites to run one config against several images or platforms, or to pass
other `container-structure-test test` flags. Declare them in `pyproject.toml`:

```toml
[[tool.pytest-container-structure-test.suites]]
configs   = ["tests/structure/web.yaml"]
image     = "myorg/web:${WEB_VERSION:-latest}"
platforms = ["linux/amd64", "linux/arm64"]
pull      = true

[[tool.pytest-container-structure-test.suites]]
configs    = ["tests/structure/base.yaml", "tests/structure/db.yaml"]
images     = ["${DB_IMAGE}", "myorg/db:edge"]
driver     = "docker"
extra_args = ["--save"]
```

Each suite runs every combination of its configs, images and platforms. Each
combination runs `container-structure-test` once. When a config file runs in more
than one combination, the test names end with the values that differ:

```console
tests/structure/web.yaml::command:gunicorn-installed[linux/amd64] PASSED
tests/structure/web.yaml::command:gunicorn-installed[linux/arm64] PASSED
tests/structure/db.yaml::command:psql-installed[myorg/db:edge] FAILED
```

| Field | Flag | Notes |
| --- | --- | --- |
| `config` or `configs` | `--config` | Required. Paths are relative to the root directory |
| `image` or `images` | `--image` | Required. Expands environment variables |
| `platform` or `platforms` | `--platform` | The default is the host's platform |
| `pull` | `--pull` | `true` or `false` |
| `driver` | `--driver` | Such as `docker`, `tar` or `host` |
| `metadata` | `--metadata` | Path relative to the root directory. Expands environment variables |
| `extra_args` | Any other flag | Such as `["--save", "--runtime", "runsc"]`. Expands environment variables |

An unknown field is an error. `extra_args` can't include the flags that the
plugin sets itself: `--config`, `--image`, `--platform`, `--output`,
`--test-report`, `--no-color` and `--quiet`.

> [!NOTE]
> With the classic Docker image store, a tag has one platform at a time. Pulling
> `linux/amd64` replaces a local `linux/arm64` image with the same tag. To test
> several platforms, set `pull = true` so each run gets its own image. To keep
> them all, turn on Docker's `containerd` image store.

You can use suites and `container_structure_tests` together. An entry in
`container_structure_tests` is the same as a suite with one config, one image and
the default flags.

### Change the runs from the command line

Declare every combination in the config, and use flags to change them for one
run:

```console
# arch-limited pipeline runner with a fresh image cache:
pytest --cst-platform=linux/amd64 --cst-pull

# local run right after `docker build`, without replacing the local tag:
pytest --cst-no-pull
```

- `--cst-platform PLATFORM` replaces the platforms of every run, including runs
  that don't declare one. Repeat it for more than one platform.
- `--cst-pull` and `--cst-no-pull` turn pulling on or off for every run. You
  can't use both. Without them, each suite's own setting applies.

To set defaults for a repository, add them to pytest's `addopts`. To see the
commands that the plugin runs, use `--log-cli-level=DEBUG`.

## Compute image values in Python

A `conftest.py` can compute an image that a plain `${VAR}` can't express, such as
one with a digest from a build file. Set it as an environment variable, then use
it like any other:

```python
# conftest.py  (at the pytest rootdir)
import json
import os
from pathlib import Path

_root = Path(__file__).parent
_digest = json.loads(_root.joinpath("build-meta.json").read_text())["digest"]
os.environ["APP_IMAGE"] = f"{os.environ['CI_REGISTRY'].rstrip('/')}/app@{_digest}"
```

```toml
# pyproject.toml
[[tool.pytest-container-structure-test.suites]]
config    = "tests/structure/app.yaml"
image     = "${APP_IMAGE}"
platforms = ["linux/amd64", "linux/arm64"]
```

It works the same in `container_structure_tests`, as in
`["tests/structure/app.yaml=${APP_IMAGE}"]`.

The plugin expands variables after pytest imports the `conftest.py` files and
runs every `pytest_configure` hook, so you can set them in either place.

> [!IMPORTANT]
> Use a `conftest.py` that pytest loads before it collects tests. That is one in
> the root directory, on the path to the arguments you pass, or in a `test*`
> directory next to them. pytest can import one deeper in the tree too late.
> `--noconftest` skips them all.

There are some limits:

- Environment variables are strings, so every value is too.
- You can't compute how many images there are. For two images, declare two
  variables: `images = ["${IMG_A}", "${IMG_B}"]`.
- Only `image`, `metadata` and `extra_args` expand variables. Config paths don't.

## How it works

- Collecting tests only parses the YAML, so `pytest --collect-only` doesn't use
  Docker.
- The binary runs once for each combination of config, image and platform. Each
  test finds its own result in that run's JSON report.
- If the binary itself fails, every test in that config fails with its stderr.
  This happens when the Docker daemon is down or the image is missing.

## License

[MIT](LICENSE)
