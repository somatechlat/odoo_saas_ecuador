{
    "name": "Ecuador - Transactional Outbox (Outbox Transaccional)",
    "version": "18.0.1.0.0",
    "category": "Agro/Ecuador",
    "summary": "Scale layer: every high-volume write becomes a fast, "
               "idempotent, append-only enqueue (l10n_ec.txn.outbox) that a "
               "cron worker executes asynchronously with retries, backoff "
               "and a frozen payload contract shared with the MCP tools.",
    "author": "SomaTech",
    "license": "OEEL-1",
    "depends": ["base", "l10n_ec_agro"],
    "data": [
        "security/ir.model.access.csv",
        "data/ir_cron.xml",
    ],
    "installable": True,
    "application": False,
    "auto_install": False,
}
