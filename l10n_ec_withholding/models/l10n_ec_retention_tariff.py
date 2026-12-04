# -*- coding: utf-8 -*-
from odoo import models, fields, api

# ============================================================================
# SRI IVA RETENTION BUCKETS (Res. NAC-DGERCGC20-00000061, RO 473, 29-sep-2020;
# reformas NAC-DGERCGC21-00000037 y NAC-DGERCGC23-00000026)
# ----------------------------------------------------------------------------
# La retención del IVA se determina por la CLASE DE AGENTE DE RETENCIÓN y la
# naturaleza de la operación (tipo de documento / objeto), NO por ningún
# dígito del RUC. La tabla de códigos (retention_codes_2026.xml) es la fuente
# única de porcentajes:
#
#   * Retención absoluta del 100% (F104 casillero 731):
#     - Honorarios profesionales y servicios donde predomina el intelecto
#       relacionados con título profesional (liquidación de compra de estos).
#     - Liquidaciones de compra (nivel cultural o rusticidad).
#     - Importación de servicios.
#     - Combustibles.
#     - Arrendamiento cuando el prestador NO está obligado a llevar
#       contabilidad.
#     - Exportador habitual de bienes (100% a su favor, se usa el casillero
#       731 por convención del sistema).
#   * Entre contribuyentes especiales (agente C.E. que compra a un proveedor
#     C.E.): 10% bienes (casillero 721) / 20% servicios y consultoría
#     (casillero 723).
#   * Contratos de construcción: 30% (casillero 725).
#   * Escala general: 30% bienes (725) / 70% servicios y consultoría (729);
#     50% (727) solo para los casos expresamente previstos por norma.
#
# Documentación de referencia: Formulario 104 casilleros 721/723/725/727/729/731.
# ============================================================================

IVA_BUCKET_100_KEYS = {
    "honorarios",
    "liquidacion_compra",
    "importacion_servicios",
    "combustibles",
}
IVA_CASILLERO = {10: "721", 20: "723", 30: "725", 50: "727", 70: "729", 100: "731"}


def iva_retention_bucket(partner, invoice, doc_type, seller):
    """
    Pure function mirroring mcp_server/rules.py:iva_retention_bucket
    (single source of legal truth; the MCP server keeps its own copy and
    both MUST produce identical percentages).

    Returns (percent, casillero). NO RUC-digit rules.
    """
    # Exportador habitual de bienes: Art. 11 de la norma de retención del IVA
    # (100% a favor del exportador).
    if getattr(partner, "l10n_ec_taxpayer_type", None) == "exporter":
        return 100, IVA_CASILLERO[100]
    # Retención absoluta (100%) por tipo de operación.
    if doc_type in IVA_BUCKET_100_KEYS:
        return 100, IVA_CASILLERO[100]
    # Arrendamiento: 100% si el arrendador no está obligado a llevar
    # contabilidad; 70% si lo está (servicios).
    if doc_type == "arrendamiento":
        obligated = getattr(invoice, "l10n_ec_seller_obligated_accounting", None)
        if obligated is None and seller is not None:
            obligated = getattr(seller, "l10n_ec_obligated_accounting", False)
        return (70, IVA_CASILLERO[70]) if obligated else (100, IVA_CASILLERO[100])
    # Contribuyente especial (agente) comprando a contribuyente especial.
    if (
        getattr(partner, "l10n_ec_taxpayer_type", None) == "special"
        and getattr(seller, "l10n_ec_taxpayer_type", None) == "special"
    ):
        return (10, IVA_CASILLERO[10]) if doc_type == "bienes" else (
            20,
            IVA_CASILLERO[20],
        )
    # Construcción: 30% siempre.
    if doc_type == "construccion":
        return 30, IVA_CASILLERO[30]
    # Escala general: 30% bienes / 70% servicios.
    return (30, IVA_CASILLERO[30]) if doc_type == "bienes" else (
        70,
        IVA_CASILLERO[70],
    )


class L10nEcRetentionTariff(models.Model):
    _name = "l10n_ec.retention.tariff"
    _description = "SRI Withholding Tariff (per document type / agent class)"
    _order = "sequence, id"

    sequence = fields.Integer(default=10)
    doc_type = fields.Selection(
        [
            ("bienes", "Bienes (transferencia de bienes muebles)"),
            ("servicios", "Servicios / consultoría"),
            ("honorarios", "Honorarios profesionales"),
            ("arrendamiento", "Arrendamiento de bienes inmuebles"),
            ("liquidacion_compra", "Liquidación de compra"),
            ("importacion_servicios", "Importación de servicios"),
            ("construccion", "Contratos de construcción"),
            ("combustibles", "Combustibles"),
            ("financieros", "Rendimientos financieros"),
            ("seguros", "Seguros y reaseguros"),
            ("transporte", "Transporte"),
            ("dividendos", "Dividendos (LRTI art. 39.2)"),
            ("no_residente", "Pagos al exterior (no residentes)"),
            ("isd", "Salida de divisas (ISD)"),
        ],
        required=True,
    )
    # Campo informativo: el agente de retención es el SUJETO OBLIGADO a retener
    # (Res. NAC-DGERCGC20-00000013, art. 4). La retención aplica cuando el
    # agente paga/emite el comprobante; el proveedor es el sujeto pasivo.
    # NO se usa ningún dígito del RUC para determinar la retención: el SRI
    # clasifica a los contribuyentes por condición registral (RIMPE,
    # contribuyente especial, exportador habitual, régimen general, RISE),
    # no por el cuarto dígito del RUC.
    partner_class = fields.Selection(
        [
            ("general", "Régimen general / RIMPE Emprendedor"),
            ("special", "Contribuyente especial"),
            ("exporter", "Exportador habitual de bienes"),
            ("nonprofit", "Entidades sin fines de lucro / sector público"),
            ("small", "RIMPE Negocio Popular (exento, código 332)"),
        ],
        default="general",
        required=True,
    )

    # ------------------------------------------------------------------
    # Determinación de la retención (art. 4, Res. NAC-DGERCGC20-00000013
    # para renta; Res. NAC-DGERCGC20-00000061 para IVA)
    # ------------------------------------------------------------------
    def _get_iva_retention_pct(self, doc_type, taxpayer_type, obligated):
        """
        Devuelve (porcentaje, casillero F104) de retención de IVA según la
        clase de agente/documento. Idéntico a mcp_server/rules.py:
        iva_retention_bucket (espejo verificado por tests).
        """
        if taxpayer_type == "exporter":
            return 100, IVA_CASILLERO[100]
        if doc_type in IVA_BUCKET_100_KEYS:
            return 100, IVA_CASILLERO[100]
        if doc_type == "arrendamiento":
            return (70, IVA_CASILLERO[70]) if obligated else (100, IVA_CASILLERO[100])
        if taxpayer_type == "special":
            # Agente contribuyente especial: 10% bienes / 20% servicios
            # (casilleros 721/723).
            return (10, IVA_CASILLERO[10]) if doc_type == "bienes" else (
                20,
                IVA_CASILLERO[20],
            )
        if doc_type == "construccion":
            return 30, IVA_CASILLERO[30]
        return (30, IVA_CASILLERO[30]) if doc_type == "bienes" else (
            70,
            IVA_CASILLERO[70],
        )

    def get_ruc_4th_digit(self):
        """DEPRECADO: el SRI no usa el cuarto dígito del RUC para la retención."""
        return None

    def get_iva_retention_pct(self, doc_type, taxpayer_type, obligated):
        return self._get_iva_retention_pct(doc_type, taxpayer_type, obligated)
