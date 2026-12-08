# -*- coding: utf-8 -*-
"""
Unit Tests: agro/environmental audit findings F-01, F-02, F-03 (pure python)
============================================================================

Run directly:
    python3 tests/unit/test_agro_audit_findings.py

Background (agro/environmental audit):

* F-01 — Expiry states froze in time: ``state`` / ``is_expiring_soon`` /
  ``days_until_expiry`` were stored computes driven only by date fields
  (``date.today()`` is never a dependency), so values froze at the last
  write and an expired registry kept showing "active".  No ``ir.cron``
  existed in any of the five modules.  Fix: a daily ``ir.cron`` per
  module calling ``model._l10n_ec_check_expirations()`` which marks
  lapsed records and posts ``mail.activity`` alerts to the responsible
  user, and non-stored (never frozen) date-derived fields.

* F-02 — Manual workflow states silently lost: ``state`` was
  ``compute=_compute_state, store=True`` without inverse, so writes like
  ``state="renewing"`` were wiped by the next recompute.  Fix: ``state``
  is a regular ``fields.Selection(default="draft")`` driven by explicit
  workflow methods; the date-derived status lives in a separate
  non-stored compute.

* F-03 — Seeded config parameters never read (dead config): the modules
  seeded ``ir.config_parameter`` records but hardcoded the same values
  in constraints.  Fix: every seeded parameter is read with
  ``get_param`` using the seeded value as fallback, and the fallback
  must match the seeded value.

These tests are static (AST + XML) so they run without the Odoo runtime,
in the same spirit as test_manifest_data.py.
"""
import ast
import os
import unittest
import xml.dom.minidom

_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# module -> cron data file (relative to the module)
CRON_FILES = {
    "l10n_ec_arcsa": "data/arcsa_cron.xml",
    "l10n_ec_magap": "data/magap_cron.xml",
    "l10n_ec_environmental": "data/environmental_cron.xml",
    "l10n_ec_employee_loans": "data/employee_loans_cron.xml",
    "l10n_ec_banking_formats": "data/banking_formats_cron.xml",
}

# module -> model files that must implement the daily expiration check
CHECK_EXPIRATIONS_MODELS = {
    "l10n_ec_arcsa": [
        "models/sanitary_registry.py",
        "models/establishment_license.py",
    ],
    "l10n_ec_magap": [
        "models/good_agricultural_practices.py",
        "models/phytosanitary_certificate.py",
    ],
    "l10n_ec_environmental": [
        "models/environmental_registration.py",
        "models/water_usage.py",  # report-deadline check (same cron pattern)
    ],
    "l10n_ec_employee_loans": ["models/employee_loan.py"],
    "l10n_ec_banking_formats": ["models/payment_batch.py"],
}

# Files where F-02 applies: `state` must be a regular workflow field and
# the date-derived status must live in a separate non-stored compute.
F02_FILES = {
    "l10n_ec_arcsa": ["models/sanitary_registry.py", "models/establishment_license.py"],
    "l10n_ec_magap": [
        "models/good_agricultural_practices.py",
        "models/phytosanitary_certificate.py",
    ],
    "l10n_ec_environmental": ["models/environmental_registration.py"],
}

# (module, parameter key, fallback literal) — every seeded parameter must
# be read with get_param(key, fallback) and the fallback must match the
# value seeded in the module's data XML.
SEEDED_PARAMS = [
    ("l10n_ec_arcsa", "l10n_ec.arcsa_alert_months", "3"),
    ("l10n_ec_arcsa", "l10n_ec.arcsa_renewal_months", "6"),
    ("l10n_ec_magap", "l10n_ec.bpa_min_score", "80.0"),
    ("l10n_ec_magap", "l10n_ec.magap_certificate_validity_months", "12"),
    ("l10n_ec_environmental", "l10n_ec.carbon_reduction_target_percent", "5.0"),
    ("l10n_ec_environmental", "l10n_ec.water_report_frequency", "monthly"),
    ("l10n_ec_employee_loans", "l10n_ec.biess_quirografario_min_rate", "6.50"),
    ("l10n_ec_employee_loans", "l10n_ec.biess_quirografario_max_rate", "12.99"),
    ("l10n_ec_employee_loans", "l10n_ec.biess_hipotecario_min_rate", "2.99"),
    ("l10n_ec_employee_loans", "l10n_ec.biess_hipotecario_max_rate", "8.74"),
    ("l10n_ec_employee_loans", "l10n_ec.biess_max_quota_percent", "30.0"),
]

# Where each seeded parameter is seeded (data XML), for seed/fallback parity.
PARAM_DATA_FILES = {
    "l10n_ec_arcsa": "data/arcsa_data.xml",
    "l10n_ec_magap": "data/magap_data.xml",
    "l10n_ec_environmental": "data/environmental_data.xml",
    "l10n_ec_employee_loans": "data/employee_loans_data.xml",
}


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------
def _module_path(module, *parts):
    return os.path.join(_REPO_ROOT, module, *parts)


def _read(module, *parts):
    with open(_module_path(module, *parts), encoding="utf-8") as handle:
        return handle.read()


def _parse_python(module, *parts):
    return ast.parse(_read(module, *parts))


def _manifest_data(module):
    manifest_path = _module_path(module, "__manifest__.py")
    with open(manifest_path, encoding="utf-8") as handle:
        return ast.literal_eval(handle.read())["data"]


def _class_defs(tree):
    return [node for node in tree.body if isinstance(node, ast.ClassDef)]


def _field_assignment(tree, field_name):
    """Return the fields.* call assigned to ``field_name`` at class level."""
    for cls in _class_defs(tree):
        for node in cls.body:
            if not isinstance(node, ast.Assign):
                continue
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id == field_name:
                    return node.value
    return None


def _call_keywords(call):
    return {kw.arg: kw.value for kw in call.keywords if kw.arg}


def _method_node(tree, method_name):
    for cls in _class_defs(tree):
        for node in cls.body:
            if isinstance(node, ast.FunctionDef) and node.name == method_name:
                return node
    return None


def _get_param_calls(tree):
    """Yield (key, fallback) for every ir.config_parameter get_param call."""
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        if isinstance(func, ast.Attribute) and func.attr == "get_param":
            args = [a for a in node.args if isinstance(a, ast.Constant)]
            if args and isinstance(args[0].value, str):
                fallback = args[1].value if len(args) > 1 else None
                yield args[0].value, fallback


def _seeded_param_values(module):
    """key -> value seeded by the module's ir.config_parameter data records."""
    path = _module_path(module, PARAM_DATA_FILES[module])
    dom = xml.dom.minidom.parse(path)
    seeded = {}
    for record in dom.getElementsByTagName("record"):
        if record.getAttribute("model") != "ir.config_parameter":
            continue
        values = {}
        for field in record.getElementsByTagName("field"):
            text = "".join(
                n.data for n in field.childNodes
                if n.nodeType in (n.TEXT_NODE, n.CDATA_SECTION_NODE)
            ).strip()
            values[field.getAttribute("name")] = text
        if values.get("key"):
            seeded[values["key"]] = values.get("value")
    return seeded


def _cron_records(dom):
    return [
        record for record in dom.getElementsByTagName("record")
        if record.getAttribute("model") == "ir.cron"
    ]


def _record_field_text(record, name):
    for field in record.getElementsByTagName("field"):
        if field.getAttribute("name") == name:
            return "".join(
                n.data for n in field.childNodes
                if n.nodeType in (n.TEXT_NODE, n.CDATA_SECTION_NODE)
            ).strip()
    return None


# ---------------------------------------------------------------------------
# F-01: daily ir.cron + _l10n_ec_check_expirations
# ---------------------------------------------------------------------------
class TestF01CronRecords(unittest.TestCase):
    def test_cron_file_exists_and_is_listed_in_manifest(self):
        for module, relpath in CRON_FILES.items():
            path = _module_path(module, relpath)
            self.assertTrue(
                os.path.isfile(path), "%s: missing %s" % (module, relpath)
            )
            self.assertIn(
                relpath,
                _manifest_data(module),
                "%s: %s not listed in __manifest__.py data" % (module, relpath),
            )

    def test_cron_file_is_well_formed(self):
        for module, relpath in CRON_FILES.items():
            try:
                xml.dom.minidom.parse(_module_path(module, relpath))
            except Exception as exc:  # pragma: no cover - failure path
                self.fail("%s/%s is not well-formed XML: %s" % (module, relpath, exc))

    def test_each_module_has_daily_check_expirations_cron(self):
        for module, relpath in CRON_FILES.items():
            dom = xml.dom.minidom.parse(_module_path(module, relpath))
            records = _cron_records(dom)
            self.assertTrue(records, "%s: no ir.cron record in %s" % (module, relpath))
            matching = [
                r for r in records
                if "model._l10n_ec_check_expirations()" in (_record_field_text(r, "code") or "")
            ]
            self.assertTrue(
                matching,
                "%s: no ir.cron calling model._l10n_ec_check_expirations()" % module,
            )
            for record in matching:
                self.assertEqual(
                    _record_field_text(record, "state"), "code", module
                )
                self.assertEqual(
                    _record_field_text(record, "interval_number"), "1", module
                )
                self.assertEqual(
                    _record_field_text(record, "interval_type"), "days", module
                )
                self.assertTrue(
                    _record_field_text(record, "model_id")
                    or any(
                        f.getAttribute("ref")
                        for f in record.getElementsByTagName("field")
                        if f.getAttribute("name") == "model_id"
                    ),
                    "%s: cron without model_id ref" % module,
                )

    def test_all_cron_records_are_daily_code(self):
        for module, relpath in CRON_FILES.items():
            dom = xml.dom.minidom.parse(_module_path(module, relpath))
            for record in _cron_records(dom):
                self.assertEqual(_record_field_text(record, "state"), "code", module)
                self.assertEqual(_record_field_text(record, "interval_type"), "days", module)


class TestF01CheckExpirationsMethod(unittest.TestCase):
    def test_models_define_check_expirations(self):
        for module, relpaths in CHECK_EXPIRATIONS_MODELS.items():
            for relpath in relpaths:
                tree = _parse_python(module, relpath)
                self.assertIsNotNone(
                    _method_node(tree, "_l10n_ec_check_expirations"),
                    "%s/%s: missing _l10n_ec_check_expirations()" % (module, relpath),
                )

    def test_check_expirations_searches_dates_and_alerts(self):
        for module, relpaths in CHECK_EXPIRATIONS_MODELS.items():
            for relpath in relpaths:
                tree = _parse_python(module, relpath)
                node = _method_node(tree, "_l10n_ec_check_expirations")
                dump = ast.dump(node)
                calls = [n.func for n in ast.walk(node) if isinstance(n, ast.Call)]
                attr_names = {
                    f.attr for f in calls if isinstance(f, ast.Attribute)
                } | {f.id for f in calls if isinstance(f, ast.Name)}
                self.assertIn(
                    "search", attr_names,
                    "%s/%s: _l10n_ec_check_expirations() must search records"
                    % (module, relpath),
                )
                self.assertIn(
                    "today", dump,
                    "%s/%s: _l10n_ec_check_expirations() must compare against today"
                    % (module, relpath),
                )
                self.assertTrue(
                    "mail.activity" in dump or "activity_schedule" in dump
                    or "_l10n_ec_notify" in dump,
                    "%s/%s: _l10n_ec_check_expirations() must post mail.activity alerts"
                    % (module, relpath),
                )

    def test_models_notify_responsible_user_via_mail_activity(self):
        for module, relpaths in CHECK_EXPIRATIONS_MODELS.items():
            for relpath in relpaths:
                content = _read(module, relpath)
                self.assertIn(
                    "mail.activity", content,
                    "%s/%s: must create mail.activity for the responsible user"
                    % (module, relpath),
                )
                self.assertTrue(
                    '"user_id"' in content or "'user_id'" in content,
                    "%s/%s: activity must carry a responsible user_id"
                    % (module, relpath),
                )


class TestF01FrozenComputedFields(unittest.TestCase):
    def test_alert_fields_are_not_stored(self):
        # is_expiring_soon / days_until_expiry must be non-stored so they
        # never freeze in time (date.today() is not a dependency).
        tree = _parse_python("l10n_ec_arcsa", "models/sanitary_registry.py")
        for field_name in ("is_expiring_soon", "days_until_expiry"):
            call = _field_assignment(tree, field_name)
            self.assertIsNotNone(call, "missing field %s" % field_name)
            keywords = _call_keywords(call)
            self.assertNotIn(
                "store", keywords,
                "%s must be non-stored (frozen values were finding F-01)" % field_name,
            )

    def test_expiry_status_compute_is_not_stored(self):
        for module, relpaths in F02_FILES.items():
            for relpath in relpaths:
                tree = _parse_python(module, relpath)
                call = _field_assignment(tree, "expiry_status")
                self.assertIsNotNone(
                    call,
                    "%s/%s: date-derived status must live in expiry_status"
                    % (module, relpath),
                )
                self.assertNotIn(
                    "store", _call_keywords(call),
                    "%s/%s: expiry_status must be non-stored" % (module, relpath),
                )
                self.assertIn(
                    "compute", _call_keywords(call),
                    "%s/%s: expiry_status must be computed" % (module, relpath),
                )


# ---------------------------------------------------------------------------
# F-02: manual workflow state, no stored compute without inverse
# ---------------------------------------------------------------------------
class TestF02WorkflowState(unittest.TestCase):
    def test_state_is_regular_field_with_draft_default(self):
        for module, relpaths in F02_FILES.items():
            for relpath in relpaths:
                tree = _parse_python(module, relpath)
                call = _field_assignment(tree, "state")
                self.assertIsNotNone(call, "%s/%s: missing state field" % (module, relpath))
                keywords = _call_keywords(call)
                self.assertNotIn(
                    "compute", keywords,
                    "%s/%s: state must not be computed (writes were silently lost)"
                    % (module, relpath),
                )
                self.assertNotIn(
                    "store", keywords,
                    "%s/%s: state must be a regular field" % (module, relpath),
                )
                default = keywords.get("default")
                self.assertIsNotNone(default, "%s/%s: state needs default" % (module, relpath))
                self.assertEqual(
                    ast.literal_eval(default), "draft",
                    "%s/%s: state default must be draft" % (module, relpath),
                )

    def test_no_compute_state_method_remains(self):
        for module, relpaths in F02_FILES.items():
            for relpath in relpaths:
                tree = _parse_python(module, relpath)
                self.assertIsNone(
                    _method_node(tree, "_compute_state"),
                    "%s/%s: _compute_state must be gone (F-02)" % (module, relpath),
                )

    def test_workflow_methods_write_state(self):
        # The explicit workflow methods must actually drive `state`.
        expectations = {
            ("l10n_ec_arcsa", "models/sanitary_registry.py"): [
                "_l10n_ec_activate", "_l10n_ec_start_renewal", "_l10n_ec_renew", "_l10n_ec_revoke",
            ],
            ("l10n_ec_arcsa", "models/establishment_license.py"): [
                "_l10n_ec_activate", "_l10n_ec_revoke",
            ],
            ("l10n_ec_magap", "models/good_agricultural_practices.py"): [
                "_l10n_ec_start_implementation", "_l10n_ec_register_audit",
            ],
            ("l10n_ec_magap", "models/phytosanitary_certificate.py"): [
                "_l10n_ec_request", "_l10n_ec_register_inspection", "_l10n_ec_issue",
            ],
            ("l10n_ec_environmental", "models/environmental_registration.py"): [
                "_l10n_ec_submit", "_l10n_ec_approve",
            ],
        }
        for (module, relpath), methods in expectations.items():
            tree = _parse_python(module, relpath)
            for method_name in methods:
                node = _method_node(tree, method_name)
                self.assertIsNotNone(
                    node,
                    "%s/%s: missing workflow method %s()" % (module, relpath, method_name),
                )
                self.assertIn(
                    "state", ast.dump(node),
                    "%s/%s: %s() must drive state" % (module, relpath, method_name),
                )


# ---------------------------------------------------------------------------
# F-03: seeded config parameters actually read, fallback == seeded value
# ---------------------------------------------------------------------------
class TestF03ConfigParametersRead(unittest.TestCase):
    def test_every_seeded_param_is_read_with_matching_fallback(self):
        for module, key, fallback in SEEDED_PARAMS:
            found = None
            for relpath in os.listdir(_module_path(module, "models")):
                if not relpath.endswith(".py"):
                    continue
                tree = _parse_python(module, "models", relpath)
                for read_key, read_fallback in _get_param_calls(tree):
                    if read_key == key:
                        found = (relpath, read_fallback)
            self.assertIsNotNone(
                found,
                "%s: parameter %s is seeded but never read with get_param"
                % (module, key),
            )
            self.assertEqual(
                found[1], fallback,
                "%s: get_param(%s) fallback %r must match seeded value %r"
                % (module, key, found[1], fallback),
            )

    def test_fallback_matches_seeded_data_value(self):
        # The data XML seed and the code fallback must agree (math must
        # match docs): if they diverge, the "default" silently changes.
        for module, key, fallback in SEEDED_PARAMS:
            seeded = _seeded_param_values(module)
            self.assertIn(key, seeded, "%s: %s not seeded in data XML" % (module, key))
            self.assertEqual(
                seeded[key], fallback,
                "%s: seeded %s=%r but code fallback is %r"
                % (module, key, seeded[key], fallback),
            )

    def test_hardcoded_thresholds_are_gone(self):
        # The constraint values must no longer be hardcoded literals.
        content = _read("l10n_ec_magap", "models/good_agricultural_practices.py")
        self.assertIn("l10n_ec.bpa_min_score", content)
        self.assertNotIn(
            "audit_score < 80.0", content,
            "BPA min score must come from l10n_ec.bpa_min_score",
        )
        loan_content = _read("l10n_ec_employee_loans", "models/employee_loan.py")
        self.assertNotIn(
            "< 6.50", loan_content,
            "BIESS quirografario bounds must come from config parameters",
        )
        self.assertNotIn(
            "> 12.99", loan_content,
            "BIESS quirografario bounds must come from config parameters",
        )


if __name__ == "__main__":
    unittest.main()
