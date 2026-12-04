# -*- coding: utf-8 -*-
"""Unit test package: 7 standalone modules + 10 Odoo TransactionCase modules.

Test modules are imported explicitly by pytest (see tests/conftest.py) and by
tests/run_odoo_tests.py.  This package intentionally does NOT import them:
``import tests.unit`` must work without the Odoo runtime so pytest can collect
the standalone modules without odoo installed.
"""
