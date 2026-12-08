{
    "name": "Ecuador - Crop Management Base (Base de Gestión de Cultivos)",
    "version": "18.0.1.0.0",
    "category": "Agro/Ecuador",
    "summary": "Shared crop catalog + base models (plot, treatment, harvest) "
               "for banana, cacao, coffee and extensible crops. Foundation "
               "for l10n_ec_banana, l10n_ec_cacao, l10n_ec_coffee. Integrates "
               "with MAGAP (BPA/producer) and ARCSA (phytosanitary).",
    "author": "SomaTech",
    "license": "OEEL-1",
    "depends": ["base", "product", "l10n_ec_magap"],
    "data": [
        "security/ir.model.access.csv",
        "data/crop_catalog_data.xml",
        "data/crop_stage_data.xml",
    ],
    "demo": [
        "demo/crop_demo_data.xml",
    ],
    "installable": True,
    "application": False,
    "auto_install": False,
}
