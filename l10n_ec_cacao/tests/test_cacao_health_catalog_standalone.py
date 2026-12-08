# -*- coding: utf-8 -*-
"""Standalone tests for the cacao phytosanitary cause catalog + AI seam.

Runs WITHOUT Odoo — locks the frozen cause catalog (8 enfermedades,
11 plagas, 8 deficiencias nutricionales y 1 código abierto), its
snake_case codes, the model source's Selection coverage and the
persist-only AI-diagnosis logic of ``l10n_ec.cacao.health``.

    python3 l10n_ec_cacao/tests/test_cacao_health_catalog_standalone.py
"""
import ast
import json
import os
import re
import sys
import unittest

_HERE = os.path.dirname(os.path.abspath(__file__))
_PKG = os.path.dirname(_HERE)
if _PKG not in sys.path:
    sys.path.insert(0, _PKG)

import cacao_cause_catalog as C  # noqa: E402

MODEL_PY = os.path.join(_PKG, "models", "cacao_health.py")

SNAKE_CASE = re.compile(r"^[a-z][a-z0-9_]*$")

# Frozen catalog — codes and Spanish labels, verbatim from the project design.
EXPECTED_GROUPS = {
    "disease": (
        ("witches_broom", "Escoba de Bruja (Moniliophthora perniciosa)"),
        ("moniliasis", "Moniliasis / Mazorca Helada (Moniliophthora roreri)"),
        ("black_pod", "Mazorca Negra (Phytophthora spp.)"),
        ("ceratocystis", "Mal-do-Facão (Ceratocystis spp.)"),
        ("root_rot", "Pudrición Radical (Rosellinia / Phytophthora)"),
        ("thread_blight", "Enfermedad del Hilo (Marasmius / Septobasidium)"),
        ("leaf_spot", "Ojo de Gallo (Phyllosticta / Cercospora)"),
        ("nursery_damping_off", "Muerte de Almácigo (Pythium / Rhizoctonia)"),
    ),
    "pest": (
        ("monalonion", "Monalonion spp. (Mosquito / Bicho)"),
        ("steirastoma", "Steirastoma marmoratum (Barrenador del Tallo)"),
        ("carmenta", "Carmenta spp. (Barrenador de la Mazorca)"),
        ("leaf_cutter_ant", "Hormiga Arriera (Atta / Acromyrmex)"),
        ("mealybug", "Cochinilla (Planococcus citri)"),
        ("aphid", "Pulgón (Toxoptera aurantii)"),
        ("pod_mite", "Ácaro de la Mazorca (Aceria guerreronis)"),
        ("nematode", "Nematodos (Radopholus / Pratylenchus / Meloidogyne)"),
        ("thrips", "Trips (Selenothrips rubrocinctus)"),
        ("scale_insect", "Escamas (Coccidae)"),
        ("coreid_bug", "Chinche de la Mazorca (Amblypelta spp.)"),
    ),
    "nutrient_deficiency": (
        ("def_n", "Nitrógeno (N)"),
        ("def_p", "Fósforo (P)"),
        ("def_k", "Potasio (K)"),
        ("def_ca", "Calcio (Ca)"),
        ("def_mg", "Magnesio (Mg)"),
        ("def_b", "Boro (B)"),
        ("def_fe", "Hierro (Fe)"),
        ("def_zn", "Zinc (Zn)"),
    ),
    "other": (
        ("other", "Otro"),
    ),
}

EXPECTED_TYPE_LABELS = {
    "disease": "Enfermedad",
    "pest": "Plaga",
    "nutrient_deficiency": "Deficiencia Nutricional",
    "other": "Otro",
}


def _flat(groups):
    return [(code, label) for group in groups.values() for code, label in group]


def _model_tree():
    with open(MODEL_PY, encoding="utf-8") as fh:
        return ast.parse(fh.read(), filename=MODEL_PY)


def _model_class(tree):
    for node in tree.body:
        if isinstance(node, ast.ClassDef) and node.name == "L10nEcCacaoHealth":
            return node
    raise AssertionError("class L10nEcCacaoHealth not found in %s" % MODEL_PY)


def _field_calls(cls):
    """field name -> fields.<Type> call, from the model class body."""
    fields_map = {}
    for node in cls.body:
        if isinstance(node, ast.Assign) and isinstance(node.value, ast.Call):
            func = node.value.func
            if (isinstance(func, ast.Attribute)
                    and isinstance(func.value, ast.Name)
                    and func.value.id == "fields"):
                for target in node.targets:
                    if isinstance(target, ast.Name):
                        fields_map[target.id] = node.value
    return fields_map


def _methods(cls):
    return {node.name: node for node in cls.body if isinstance(node, ast.FunctionDef)}


def _constrains_args(cls):
    """method name -> tuple of constrained field names."""
    result = {}
    for node in cls.body:
        if not isinstance(node, ast.FunctionDef):
            continue
        for dec in node.decorator_list:
            if (isinstance(dec, ast.Call)
                    and isinstance(dec.func, ast.Attribute)
                    and dec.func.attr == "constrains"):
                args = tuple(
                    a.value for a in dec.args
                    if isinstance(a, ast.Constant) and isinstance(a.value, str)
                )
                result[node.name] = args
    return result


def _string_constants(tree):
    return {
        node.value for node in ast.walk(tree)
        if isinstance(node, ast.Constant) and isinstance(node.value, str)
    }


class TestCatalogCounts(unittest.TestCase):
    """Frozen sizes: 8 enfermedades, 11 plagas, 8 deficiencias, 1 otro."""

    def test_group_counts(self):
        self.assertEqual(len(C.CAUSE_CODE_GROUPS["disease"]), 8)
        self.assertEqual(len(C.CAUSE_CODE_GROUPS["pest"]), 11)
        self.assertEqual(len(C.CAUSE_CODE_GROUPS["nutrient_deficiency"]), 8)
        self.assertEqual(len(C.CAUSE_CODE_GROUPS["other"]), 1)

    def test_total_codes(self):
        self.assertEqual(len(C.CAUSE_CODE_LABELS), 28)

    def test_groups_match_frozen_design(self):
        self.assertEqual(C.CAUSE_CODE_GROUPS, EXPECTED_GROUPS)

    def test_cause_type_labels(self):
        self.assertEqual(C.CAUSE_TYPE_LABELS, EXPECTED_TYPE_LABELS)


class TestCodeHygiene(unittest.TestCase):
    def test_codes_snake_case_ascii(self):
        for code in C.CAUSE_CODE_LABELS:
            self.assertRegex(code, SNAKE_CASE)
            self.assertTrue(code.isascii(), code)

    def test_groups_disjoint(self):
        codes = [code for code, _label in _flat(C.CAUSE_CODE_GROUPS)]
        self.assertEqual(len(codes), len(set(codes)), "codes must be unique")

    def test_labels_non_empty(self):
        for code, label in _flat(C.CAUSE_CODE_GROUPS):
            self.assertTrue(label.strip(), code)

    def test_cause_codes_helper(self):
        for cause_type, group in EXPECTED_GROUPS.items():
            self.assertEqual(
                C.cause_codes(cause_type),
                tuple(code for code, _label in group),
            )

    def test_cause_type_for_code_roundtrip(self):
        for cause_type, group in EXPECTED_GROUPS.items():
            for code, _label in group:
                self.assertEqual(C.cause_type_for_code(code), cause_type)

    def test_unknown_code_returns_none(self):
        self.assertIsNone(C.cause_type_for_code("not_a_catalog_code"))
        self.assertIsNone(C.cause_type_for_code(""))


class TestSelectionMatchesCatalog(unittest.TestCase):
    """The Odoo Selection builders cover exactly the frozen catalog."""

    def test_cause_code_selection_flat(self):
        self.assertEqual(C.cause_code_selection(), _flat(EXPECTED_GROUPS))

    def test_cause_code_selection_covers_all_codes(self):
        codes = [code for code, _label in C.cause_code_selection()]
        self.assertEqual(set(codes), set(C.CAUSE_CODE_LABELS))

    def test_cause_type_selection_keys(self):
        values = [value for value, _label in C.cause_type_selection()]
        self.assertEqual(values, list(C.CAUSE_CODE_GROUPS))


class TestModelSource(unittest.TestCase):
    """Static checks on models/cacao_health.py (no Odoo import on host)."""

    @classmethod
    def setUpClass(cls):
        cls.tree = _model_tree()
        cls.cls = _model_class(cls.tree)
        cls.fields = _field_calls(cls.cls)
        cls.methods = _methods(cls.cls)

    def test_selections_built_from_catalog(self):
        for field_name, builder in (
            ("cause_type", "cause_type_selection"),
            ("cause_code", "cause_code_selection"),
        ):
            call = self.fields[field_name]
            self.assertTrue(call.args, field_name)
            builder_call = call.args[0]
            self.assertIsInstance(builder_call, ast.Call, field_name)
            self.assertIsInstance(builder_call.func, ast.Name, field_name)
            self.assertEqual(builder_call.func.id, builder, field_name)
            self.assertFalse(builder_call.args, field_name)

    def test_selection_covers_exactly_catalog(self):
        # The model builds its Selection via cause_code_selection(), whose
        # output is locked to the frozen catalog above — together they prove
        # the model Selection covers exactly the catalog.
        self.assertEqual(
            [code for code, _label in C.cause_code_selection()],
            [code for code, _label in _flat(EXPECTED_GROUPS)],
        )

    def test_no_hardcoded_catalog_codes_in_model(self):
        # Single source of truth: no catalog code may appear as a literal.
        literals = _string_constants(self.tree)
        for code in C.CAUSE_CODE_LABELS:
            self.assertNotIn(code, literals, "hardcoded catalog code")

    def test_required_fields_present(self):
        for name in (
            "plot_id", "crop_id", "date", "cause_type", "cause_code",
            "severity", "affected_trees", "responsible_id", "action_taken",
            "notes", "company_id", "diagnosis_source", "ai_diagnosis",
            "ai_confidence", "ai_recommendation", "ai_agent_ref", "ai_raw",
            "image", "symptoms_text",
        ):
            self.assertIn(name, self.fields, name)

    def test_legacy_disease_field_removed(self):
        self.assertNotIn("disease", self.fields)

    def test_cause_type_required_default_disease(self):
        call = self.fields["cause_type"]
        keywords = {kw.arg: kw.value for kw in call.keywords}
        self.assertIsInstance(keywords["required"], ast.Constant)
        self.assertTrue(keywords["required"].value)
        self.assertEqual(keywords["default"].value, "disease")

    def test_cause_code_required(self):
        call = self.fields["cause_code"]
        keywords = {kw.arg: kw.value for kw in call.keywords}
        self.assertTrue(keywords["required"].value)

    def test_image_stored_as_attachment(self):
        call = self.fields["image"]
        self.assertEqual(call.func.attr, "Binary")
        keywords = {kw.arg: kw.value for kw in call.keywords}
        self.assertTrue(keywords["attachment"].value)

    def test_constrains_decorators(self):
        constrains = _constrains_args(self.cls)
        self.assertIn(("cause_type", "cause_code"),
                      [tuple(a) for a in constrains.values()])
        self.assertIn(("ai_confidence",),
                      [tuple(a) for a in constrains.values()])
        self.assertIn(("affected_trees",),
                      [tuple(a) for a in constrains.values()])

    def test_action_record_ai_result_delegates_to_plan(self):
        method = self.methods["action_record_ai_result"]
        self.assertEqual(
            [a.arg for a in method.args.args], ["self", "response"])
        calls = [
            node for node in ast.walk(method)
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
        ]
        self.assertIn("plan_ai_result", [c.func.id for c in calls])

    def test_action_ai_payload_shape(self):
        method = self.methods["action_ai_payload"]
        constants = {
            node.value for node in ast.walk(method)
            if isinstance(node, ast.Constant) and isinstance(node.value, str)
        }
        for key in ("image", "symptoms_text", "crop_type", "plot_ref",
                    "tree_id", "region", "altitude_m"):
            self.assertIn(key, constants, key)
        self.assertIn("env.context", ast.unparse(method))

    def test_model_imports_catalog(self):
        modules = [
            (node.module, node.level)
            for node in self.tree.body if isinstance(node, ast.ImportFrom)
        ]
        self.assertIn(("cacao_cause_catalog", 2), modules)

    def test_no_stubs_or_placeholders(self):
        with open(MODEL_PY, encoding="utf-8") as fh:
            source = fh.read()
        for marker in ("TODO", "FIXME", "XXX", "NotImplementedError", "raise NotImplementedError"):
            self.assertNotIn(marker, source, marker)


class TestPlanAiResult(unittest.TestCase):
    """The AI-seam decision logic — pure, no inference, no fake mapping."""

    KNOWN = {
        "cause_code": "moniliasis",
        "cause_label": "Moniliasis / Mazorca Helada (Moniliophthora roreri)",
        "confidence": 0.91,
        "recommendation": "Eliminar mazorcas enfermas.",
        "agent_ref": "sft-plant-diag-0001",
        "raw": '{"cause_code": "moniliasis"}',
    }

    def test_known_code_fills_cause_fields(self):
        updates = C.plan_ai_result(dict(self.KNOWN), current_cause_code="other")
        self.assertEqual(updates["cause_code"], "moniliasis")
        self.assertEqual(updates["cause_type"], "disease")

    def test_known_code_source_mixed_when_manual_set(self):
        updates = C.plan_ai_result(dict(self.KNOWN), current_cause_code="other")
        self.assertEqual(updates["diagnosis_source"], "mixed")

    def test_known_code_source_ai_when_cause_empty(self):
        for empty in (None, ""):
            updates = C.plan_ai_result(dict(self.KNOWN), current_cause_code=empty)
            self.assertEqual(updates["diagnosis_source"], "ai", empty)

    def test_unknown_code_never_guessed(self):
        response = dict(self.KNOWN, cause_code="not_a_catalog_code")
        updates = C.plan_ai_result(response, current_cause_code="monalonion")
        self.assertNotIn("cause_code", updates)
        self.assertNotIn("cause_type", updates)
        self.assertEqual(updates["ai_raw"], self.KNOWN["raw"])

    def test_every_frozen_code_maps_coherently(self):
        for cause_type, group in EXPECTED_GROUPS.items():
            for code, _label in group:
                updates = C.plan_ai_result(
                    {"cause_code": code, "cause_label": "x", "confidence": 0.5},
                )
                self.assertEqual(updates["cause_code"], code)
                self.assertEqual(updates["cause_type"], cause_type)

    def test_raw_preserved_verbatim(self):
        updates = C.plan_ai_result(dict(self.KNOWN))
        self.assertEqual(updates["ai_raw"], self.KNOWN["raw"])

    def test_raw_fallback_serializes_response(self):
        response = {"cause_label": "X", "confidence": 0.5}
        updates = C.plan_ai_result(response)
        self.assertEqual(
            updates["ai_raw"],
            json.dumps(response, ensure_ascii=False, sort_keys=True, default=str),
        )

    def test_confidence_coercion(self):
        updates = C.plan_ai_result({"confidence": "0.5"})
        self.assertEqual(updates["ai_confidence"], 0.5)
        updates = C.plan_ai_result({})
        self.assertEqual(updates["ai_confidence"], 0.0)
        updates = C.plan_ai_result({"confidence": 0})
        self.assertEqual(updates["ai_confidence"], 0.0)
        updates = C.plan_ai_result({"confidence": 1})
        self.assertEqual(updates["ai_confidence"], 1.0)

    def test_confidence_out_of_range_rejected(self):
        for bad in (1.5, -0.1, "2"):
            with self.assertRaises(ValueError):
                C.plan_ai_result({"confidence": bad})

    def test_missing_labels_are_false(self):
        updates = C.plan_ai_result({})
        self.assertFalse(updates["ai_diagnosis"])
        self.assertFalse(updates["ai_recommendation"])
        self.assertFalse(updates["ai_agent_ref"])

    def test_non_dict_response_rejected(self):
        for bad in (None, "x", 42, []):
            with self.assertRaises(ValueError):
                C.plan_ai_result(bad)


if __name__ == "__main__":
    unittest.main(verbosity=2)
