# -*- coding: utf-8 -*-
"""
╔══════════════════════════════════════════════════════════════════════════════╗
║                    ODOO ECUADOR LOCALIZATION TEST SUITE                       ║
║                            Somatech.dev 2026                                  ║
╠══════════════════════════════════════════════════════════════════════════════╣
║                                                                               ║
║  tests/                                                                       ║
║  ├── __init__.py               # This file                                   ║
║  ├── conftest.py               # pytest rules: without the Odoo runtime the   ║
║  │                             # TransactionCase modules are skipped          ║
║  ├── run_odoo_tests.py         # Committed runner for the Odoo TransactionCase║
║  │                             # suite (runs inside the odoo container)       ║
║  ├── unit/                     # 17 test modules                             ║
║  │   ├── 7 standalone (pure stdlib, no Odoo runtime):                        ║
║  │   │   test_access_key.py, test_bank_transfer.py, test_manifest_data.py,    ║
║  │   │   test_nec_chart_static.py, test_payroll_calc_standalone.py,           ║
║  │   │   test_reports_ats.py, test_sri_endpoints.py                          ║
║  │   └── 10 Odoo TransactionCase (need the Odoo test runtime):               ║
║  │       test_consumidor_final.py, test_customs.py, test_invoice_emission.py, ║
║  │       test_liquidacion_compra.py, test_payroll.py, test_pos_annulment.py,  ║
║  │       test_sri_tax_codes.py, test_sri_validation.py, test_tax_calendar.py, ║
║  │       test_withholding.py                                                 ║
║  └── regulatory/               # 1 test module (Odoo TransactionCase):       ║
║      └── test_sri_2026_rules.py                                              ║
║                                                                               ║
╠══════════════════════════════════════════════════════════════════════════════╣
║                                                                               ║
║  How to run                                                                   ║
║  * Full suite without Odoo installed (7 standalone files run, the 11         ║
║    TransactionCase files are collected and skipped):                          ║
║        python3 -m pytest tests/ -q                                           ║
║  * One standalone module directly:                                            ║
║        python3 tests/unit/test_access_key.py                                 ║
║  * The Odoo TransactionCase suite, inside the odoo container:                ║
║        PYTHONPATH=/opt/odoo python3 /mnt/extra-addons/tests/run_odoo_tests.py ║
║        <dbname>                                                               ║
║      (db name may also come from the ODOO_TEST_DB env var; the Odoo config    ║
║       is read from /var/lib/odoo/odoo.conf, override with --config)          ║
║                                                                               ║
╚══════════════════════════════════════════════════════════════════════════════╝

Test modules are imported explicitly by pytest and by run_odoo_tests.py, so
this package intentionally does NOT import them: importing ``tests`` (or
``tests.unit`` / ``tests.regulatory``) must stay side-effect free so that
collection works without the Odoo runtime installed.
"""
