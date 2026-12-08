{
    "name": "Ecuador - Coffee Management (Gestión de Café)",
    "version": "18.0.1.0.0",
    "category": "Agro/Ecuador",
    "summary": "Coffee crop management: green-coffee lots, quality (SCA), "
               "roasting shrinkage and full traceability (finca → tostado → "
               "cliente). Extends l10n_ec_crop_base. MAGAP BPA + EUDR-style "
               "source-plot traceability.",
    "author": "SomaTech",
    "license": "OEEL-1",
    "depends": ["base", "l10n_ec_crop_base", "l10n_ec_magap"],
    "data": [
        "security/ir.model.access.csv",
    ],
    "installable": True,
    "application": False,
    "auto_install": False,
}
