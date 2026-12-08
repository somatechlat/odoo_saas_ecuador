{
    "name": "Ecuador - Cacao Management (Gestión de Cacao)",
    "version": "18.0.1.0.0",
    "category": "Agro/Ecuador",
    "summary": "Cacao crop management: per-tree tracking, varieties, harvest "
               "(mazorcas) and phytosanitary monitoring (escoba de bruja, "
               "moniliasis). Extends l10n_ec_crop_base. MAGAP BPA traceability.",
    "author": "SomaTech",
    "license": "OEEL-1",
    "depends": ["base", "l10n_ec_crop_base", "l10n_ec_magap"],
    "data": [
        "security/ir.model.access.csv",
        "data/variety_data.xml",
    ],
    "installable": True,
    "application": False,
    "auto_install": False,
}
