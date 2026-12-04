# -*- coding: utf-8 -*-
from . import test_sri_signer
# test_sri_service.py (TestSRIService) ELIMINADO por decisión del dueño
# (2026-12-04): sus 4 pruebas hacían llamadas de red REALES a
# celcer.sri.gob.ec en cada corrida --test-enable. La cobertura del loop
# real emisión→recepción→autorización es la certificación viva del SRI
# (PHASE D, D2), no pruebas de unidad con red.
from . import test_xml_generator
