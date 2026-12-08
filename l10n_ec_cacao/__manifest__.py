{
    "name": "Ecuador - Cacao Management (Gestión de Cacao)",
    "version": "18.0.1.0.0",
    "category": "Agro/Ecuador",
    "summary": "Cacao crop management: per-tree tracking, varieties, harvest "
               "(mazorcas), phytosanitary monitoring (escoba de bruja, "
               "moniliasis) and post-harvest processing (fermentación, "
               "secado, cut test ISO 2451). Extends l10n_ec_crop_base. "
               "MAGAP BPA traceability.",
    "author": "SomaTech",
    "license": "OEEL-1",
    "depends": ["base", "l10n_ec_crop_base", "l10n_ec_magap"],
    "data": [
        "security/ir.model.access.csv",
        "data/variety_data.xml",
    ],
    "demo": [
        "demo/cacao_processing_demo_data.xml",
    ],
    "installable": True,
    "application": False,
    "auto_install": False,
}
