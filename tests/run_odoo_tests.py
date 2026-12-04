#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Committed runner for the Odoo TransactionCase test suite.

Runs every test module under ``tests/unit/`` and ``tests/regulatory/`` (the
Odoo ``TransactionCase`` suite AND the standalone unittest modules) against a
database, using ``unittest.TextTestRunner``.  Exits 0 only when every test
passed and every test module imported; exits 1 on test failures/import errors
and 2 when the environment cannot run the suite at all (no odoo runtime, no
database name).

Usage (inside the odoo container, where ``import odoo`` resolves from
/opt/odoo -- plain ``python3`` there only sees odoo if ``PYTHONPATH=/opt/odoo``
is set or the cwd is /opt/odoo):

    PYTHONPATH=/opt/odoo python3 /mnt/extra-addons/tests/run_odoo_tests.py <dbname>

The database name may also be provided through the ODOO_TEST_DB environment
variable.  Odoo configuration is read from /var/lib/odoo/odoo.conf (override
with ``--config``).

What it does:
1. parses the odoo configuration with ``odoo.tools.config.parse_config()`` so
   the test registry targets the requested database,
2. imports every ``tests.unit.*`` / ``tests.regulatory.*`` test module,
3. runs all their unittest test cases with ``unittest.TextTestRunner``,
4. exits nonzero on any failure.
"""
import argparse
import importlib
import os
import sys
import unittest

_DEFAULT_CONFIG = "/var/lib/odoo/odoo.conf"
_TEST_PACKAGES = ("tests.unit", "tests.regulatory")

# <repo root>/tests/run_odoo_tests.py -> <repo root> must be on sys.path so
# `import tests.unit....` resolves (inside the container the repo lives at
# /mnt/extra-addons, but computing it from __file__ keeps this location free).
_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _test_module_names():
    """Names of every test_*.py module under tests/unit and tests/regulatory."""
    names = []
    for package in _TEST_PACKAGES:
        package_dir = os.path.join(_REPO_ROOT, *package.split("."))
        for entry in sorted(os.listdir(package_dir)):
            if entry.startswith("test_") and entry.endswith(".py"):
                names.append("{}.{}".format(package, entry[:-3]))
    return names


def _load_suite(module_names):
    """Import the test modules and build the unittest suite.

    Returns (suite, import_errors) where import_errors is a list of
    (module_name, exception) for modules that could not be imported.
    """
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()
    import_errors = []
    for name in module_names:
        try:
            module = importlib.import_module(name)
        except Exception as exc:  # noqa: BLE001 - report and keep going
            import_errors.append((name, exc))
            print("LOAD_FAIL {} {!r}".format(name, exc))
            continue
        suite.addTests(loader.loadTestsFromModule(module))
        print("LOADED {}".format(name))
    return suite, import_errors


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Run the tests/unit + tests/regulatory unittest suite "
                    "against an Odoo database.",
    )
    parser.add_argument(
        "db",
        nargs="?",
        default=os.environ.get("ODOO_TEST_DB"),
        help="database to run the tests against (default: $ODOO_TEST_DB)",
    )
    parser.add_argument(
        "-c", "--config",
        default=_DEFAULT_CONFIG,
        help="odoo configuration file (default: %(default)s)",
    )
    parser.add_argument(
        "-v", "--verbosity",
        type=int,
        default=2,
        help="unittest verbosity (default: %(default)s)",
    )
    args = parser.parse_args(argv)

    if not args.db:
        parser.error("database name missing: pass it as an argument "
                     "or set the ODOO_TEST_DB environment variable")

    try:
        import odoo
    except ImportError as exc:
        sys.stderr.write(
            "ERROR: the odoo runtime is not importable ({}).\n"
            "Run this inside the odoo container as:\n"
            "    PYTHONPATH=/opt/odoo python3 "
            "/mnt/extra-addons/tests/run_odoo_tests.py <dbname>\n".format(exc)
        )
        return 2

    # (a) parse the odoo configuration so the test registry targets args.db
    odoo.tools.config.parse_config(["-c", args.config, "-d", args.db])

    if _REPO_ROOT not in sys.path:
        sys.path.insert(0, _REPO_ROOT)

    # (b)+(c) import the test modules and run them with unittest
    suite, import_errors = _load_suite(_test_module_names())
    result = unittest.TextTestRunner(verbosity=args.verbosity).run(suite)
    print("RESULT ran={} failures={} errors={} skipped={} load_failures={}".format(
        result.testsRun,
        len(result.failures),
        len(result.errors),
        len(result.skipped),
        len(import_errors),
    ))

    # (d) nonzero exit on failure
    return 0 if result.wasSuccessful() and not import_errors else 1


if __name__ == "__main__":
    sys.exit(main())
