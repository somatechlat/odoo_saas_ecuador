# -*- coding: utf-8 -*-
"""pytest collection rules for the tests/ tree.

Goal: ``python3 -m pytest tests/ -q`` from the repository root must work
without the Odoo runtime installed:

* the standalone test modules (pure stdlib) run normally;
* the Odoo ``TransactionCase`` modules are COLLECTED-AND-SKIPPED with a
  clear ``skipUnless(odoo importable)`` style reason instead of raising
  ``ModuleNotFoundError: No module named 'odoo'`` at import time and
  aborting the whole collection.

The skip is implemented per-file here (custom ``Module`` collector whose
import/``collect()`` skip), so no test module and no test logic changes are
needed and every test file stays runnable exactly as before (as a direct
script and under ``unittest``).  When the Odoo runtime IS importable, this
conftest is a no-op and everything is collected normally.

The ``TransactionCase`` suite is executed inside the odoo container with
``tests/run_odoo_tests.py`` (see its docstring).
"""
import importlib.util

import pytest

# Test modules that need the Odoo test runtime (``odoo.tests.TransactionCase``
# and friends).  Keep this list in sync when adding Odoo-runtime tests.
_ODOO_RUNTIME_MODULES = frozenset({
    "test_consumidor_final.py",
    "test_customs.py",
    "test_invoice_emission.py",
    "test_liquidacion_compra.py",
    "test_payroll.py",
    "test_pos_annulment.py",
    "test_sri_tax_codes.py",
    "test_sri_validation.py",
    "test_tax_calendar.py",
    "test_withholding.py",
    "test_sri_2026_rules.py",  # tests/regulatory/
})

_SKIP_REASON = (
    "odoo is not importable (importlib.util.find_spec('odoo') is None); "
    "this TransactionCase test requires the Odoo test runtime and is run "
    "inside the odoo container with: PYTHONPATH=/opt/odoo "
    "python3 /mnt/extra-addons/tests/run_odoo_tests.py <dbname>"
)


class _OdooRuntimeModule(pytest.Module):
    """Test module collector that skips instead of failing without odoo.

    Both ``_getobj()`` (module import, accessed via ``self.obj``) and
    ``collect()`` raise the skip: some third-party plugins (e.g.
    pytest-asyncio) access ``collector.obj`` before delegating to
    ``collect()``, so the skip must escape from either call path.  A
    ``Skipped`` escaping ``collect()`` is reported by pytest as a skipped
    collection (see ``pytest_make_collect_report``), never as an error.
    """

    def _getobj(self):
        pytest.skip(_SKIP_REASON, allow_module_level=True)

    def collect(self):
        pytest.skip(_SKIP_REASON, allow_module_level=True)


def pytest_pycollect_makemodule(module_path, parent):
    """Skip Odoo-runtime test modules when odoo cannot be imported."""
    if module_path.name in _ODOO_RUNTIME_MODULES and \
            importlib.util.find_spec("odoo") is None:
        return _OdooRuntimeModule.from_parent(parent, path=module_path)
    return None
