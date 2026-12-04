# -*- coding: utf-8 -*-
# Pure-python suites for this module (no Odoo runtime required to run them
# directly):
#   python3 tests/test_audit_fixes.py
#   python3 tests/unit/test_reports_ats.py   (repository root suite)
#
# They are ALSO imported here so Odoo's own runner collects them: each test
# class carries the test_tags / test_module / test_class / test_sequence
# attributes odoo.tests.common.MetaCase assigns to BaseCase subclasses
# (odoo/tests/tag_selector.py silently skips untagged TestCase classes), so
# `--test-enable` EXECUTES them instead of skipping.
#
# The Odoo-side render smoke tests (TransactionCase) are collected here too.
from . import test_audit_fixes
from . import test_report_render
