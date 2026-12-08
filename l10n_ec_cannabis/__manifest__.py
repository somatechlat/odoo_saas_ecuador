{
    "name": "Ecuador - Cannabis / Cáñamo Compliance (Cumplimiento Cannabis)",
    "version": "18.0.1.0.0",
    "category": "Agro/Ecuador",
    "summary": "Controlled-substance / industrial-hemp compliance for Ecuador: "
               "MAG licenses (Acuerdo Ministerial 003-2025), THC <1% verification "
               "and harvest certificates (Anexo 4), seed-to-sale traceability, "
               "shapefile plot demarcation (UTM WGS84 17S), ARCSA finished-product "
               "registration. Extends l10n_ec_crop_base. Ecuadorian law only.",
    "author": "SomaTech",
    "license": "OEEL-1",
    "depends": ["base", "mail", "l10n_ec_crop_base", "l10n_ec_magap"],
    "data": [
        "security/ir.model.access.csv",
        "data/cannabis_data.xml",
    ],
    "demo": [
        "demo/cannabis_demo_data.xml",
    ],
    "installable": True,
    "application": False,
    "auto_install": False,
}
