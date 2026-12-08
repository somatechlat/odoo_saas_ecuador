{
    "name": "Ecuador - Crop Compliance (ARCSA + MAGAP + MAATE)",
    "version": "18.0.1.0.0",
    "category": "Agro/Ecuador",
    "summary": "Cumplimiento normativo transversal por cultivo/lote: "
               "expedientes ARCSA/MAGAP/MAATE, certificaciones "
               "(GlobalG.A.P./Rainforest/Orgánico/FairTrade/4C) y reporte "
               "de residuos de envases MAATE Acuerdo 367. Alertas de "
               "vencimiento con cron diario y mail.activity.",
    "author": "SomaTech",
    "license": "OEEL-1",
    "depends": ["base", "mail", "l10n_ec_crop_base"],
    "data": [
        "security/ir.model.access.csv",
        "data/compliance_data.xml",
        "data/compliance_cron.xml",
    ],
    "installable": True,
    "application": False,
    "auto_install": False,
}
