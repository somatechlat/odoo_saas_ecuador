{
    "name": "Ecuador - Banana Management (Gestión de Banano)",
    "version": "18.0.1.0.0",
    "category": "Agro/Ecuador",
    "summary": "Banana crop management: phenological stages, ARCSA-registered "
               "treatments with safety intervals, harvest (racimos) and pest "
               "monitoring. Extends l10n_ec_crop_base. MAGAP BPA traceability.",
    "author": "SomaTech",
    "license": "OEEL-1",
    "depends": ["base", "l10n_ec_crop_base", "l10n_ec_magap"],
    "data": [
        "security/ir.model.access.csv",
        "data/growth_stage_data.xml",
    ],
    "installable": True,
    "application": False,
    "auto_install": False,
}
