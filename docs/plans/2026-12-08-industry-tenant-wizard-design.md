# Industry-Based Tenant Creation Wizard — Design

**Date:** 2026-12-08
**Status:** DECIDED — tenant isolation = Option 1 (DB-per-tenant from industry
template DBs). Awaiting implementation (registry first).
**Decision owner:** user (2026-12-08, "1").
**Scope:** how a new tenant is created with an INDUSTRY selection
(`agricultural`, `hotels`, `restaurants`, `services`, …), what the wizard
shows, what gets provisioned, and where the decisions live — connected to
Odoo and to the SFT side.

---

## 1. Problem

A tenant (a farm, a hotel chain, a restaurant group, a service company) is
created through a wizard. The wizard must:

1. let the operator select the **industry**,
2. show that industry's **details and features** — exactly what the system
   will include (agricultural: crop traceability, farm POS, lab panels,
   MAGAP/BPA registries, …),
3. **provision** the tenant accordingly (company, legal data, chart of
   accounts, industry modules, first user),
4. grow to new industries (HOTELS, RESTAURANTS, …) **without rewriting the
   wizard**.

"Already started on Odoo" = Odoo's company-setup + fiscal-localization
loading primitives and web tours. Odoo 18 **removed** the onboarding-banner
framework from core (the `onboarding.onboarding` panels), and Odoo's own
industry-signup (Odoo Online) is closed-source. So the wizard is ours, built
on Odoo's real provisioning primitives.

## 2. Decision — tenant isolation model

**CHOSEN: Option 1 — DB-per-tenant from industry template DBs.**

| Option | Verdict | Why |
|---|---|---|
| 1. DB-per-tenant, seeded from per-industry **template DBs** | **CHOSEN** | Strongest isolation; industry = module *set*, so each tenant's DB carries exactly its industry's modules; provisioning is `CREATE DATABASE … TEMPLATE …` (seconds); pgbouncer `*`-wildcard multi-tenant routing is already built and live-verified; a broken tenant cannot hurt others. |
| 2. Company-per-tenant in one shared DB | REJECTED | Industry modules are DB-wide: installing hotel modules for one tenant exposes them to all; shared crash/failure domain; module upgrades hit every industry at once. Industry-as-module-set barely works. |
| 3. Hybrid (shared core + industry DBs) | REJECTED | Complexity of both, guarantees of neither; cross-DB joins for shared masters (partners, products) create drift the crop-catalog contract already taught us to avoid. |

Consequences accepted with Option 1:

- **Control plane vs tenant plane.** Tenant creation is a control-plane
  operation (you cannot create a DB from inside a tenant DB). The wizard
  lives in a management database; tenants never run it.
- **Template maintenance.** Each industry has a maintained template DB
  (`tpl_agricultural`, `tpl_hotels`, …) built by a **repeatable, versioned
  script** — never hand-built. Each tenant records its `template_version`.
- **Upgrades** are per-tenant (new template + migration txn per tenant) —
  a roadmap item, not v1.

## 3. Architecture — three layers

### 3.1 Industry registry (code is source of truth) — the SRS made real

**Registry = the existing `l10n_ec.vertical.template` / `l10n_ec.vertical.param`
layer (module `l10n_ec_vertical`), extended — NOT a new parallel model.**
This directly answers SFT **DEC-1** (mapping to Odoo `l10n_ec_vertical`) and
keeps the project's DES-06 principle: *"agregar un vertical = agregar una
entrada de catálogo, cero código nuevo"*. The approved SRS
(`docs/srs/SRS_WIZARD_PARAMETERS.md`, INDUSTRIA × TAMAÑO × CAPACIDADES) is
the governing design; this document implements its tenant/industry layer.

- **Frozen cross-system codes = the SRS vertical taxonomy** (17 codes):
  `agro`, `hotel`, `restaurant`, `services`, `retail`, `bakery`,
  `pharmacy`, `cafe`, `fastfood`, `workshop`, `clinic`, `transport`,
  `construction`, `import`, `school`, `ngo`, … — same freeze pattern as
  `l10n_ec.crop.catalog` (seed data `noupdate` + byte-exact mirror tests +
  SFT-side mirror). Name mapping to SFT's display names is trivial and
  test-locked (`agriculture`→`agro`, `hotels`→`hotel`, …). This resolves
  **DEC-8** (catalog governance): ONE code set, SRS wins, everyone mirrors.
- Registry rows gain the capability layer the SRS matrix (L82–116) already
  specifies as design: **module set** per `vertical_size` (simple/medium/
  enterprise — SRS size tiers), **feature list** for the preview screen,
  **fiscal setup** (CoA pack, default taxes, fiscal positions, retention
  regime), **legal checklist refs** (MAGAP/BPA, ARCSA, MAATE, municipal
  patent, …), and `status` (`available` | `planned`).
- **Honesty rule:** a template ships only features that exist. `planned`
  verticals appear in the wizard as disabled + "en preparación", with **no**
  feature list promised. Only `agro` (spec `agro_medium.json` already
  shipped) is `available` at first.
- **Multi-vertical tenants (DEC-4 CLOSED by user, 2026-12-08):** one tenant
  can operate N verticals (the real case: a full farm `agro` **and** a
  `restaurant` under the same operator). Registry rows allow 1..N verticals
  per tenant and per `res.company` (RUC) inside it; `derive_modules` = union
  of the selected verticals' module sets. See `docs/ISO/
  11_MERCADO_SOMA_MULTI_VERTICAL.md` §1 (agreement A).

### 3.2 The wizard (user experience)

TransientModel `l10n_ec.tenant.wizard` in the control-plane DB. It is the
**tenant-level composition** of pieces that already exist — not a
from-scratch wizard:

- the multi-step flow and legal-data handling of
  **`l10n_ec.company.setup.wizard`** (`l10n_ec/wizard/l10n_ec_company_setup_wizard.py`):
  SRI RUC autofill via `l10n_ec.sri.ruc.service.consultar_ruc`, company
  type, obligado contabilidad, `.p12` PKCS#12 validation, payroll
  region/period/fondos, chart-of-accounts load via
  `account.chart.template.try_loading("ec", company)`. Its
  `action_configure_company` logic runs INSIDE the new tenant DB as the
  **company sync** provisioning step (step 2 of SFT DEC-6) — invoked,
  never duplicated.
- the **`wizard_preview` / `wizard_apply` bridge API**
  (`mcp_server/bridge.py` → `l10n_ec.vertical.template`) for the
  "details and features" screen — the existing data-not-code vertical
  layer (DES-06: *agregar un vertical = agregar una entrada de catálogo,
  cero código nuevo*).

Steps (aligned with SFT **DEC-6** provisioning order):

1. **Select industry (vertical, MULTI-SELECT) + size tier** — the registry's
   verticals (available first; planned shown disabled) × `simple / medium /
   enterprise` (SRS size tiers; `size.multi_ruc` decides tenant topology).
   N verticals per tenant allowed (DEC-4): a farm and its restaurant are one
   tenant with `agro` + `restaurant`; module sets are unioned.
2. **Details & features** — rendered FROM `wizard_preview` of the chosen
   `vertical_size` (never hardcoded in the view): included modules,
   features, legal requirements, fiscal setup summary. This is the
   "show me my agricultural system" screen.
3. **Tenant legal data** — RUC (validated live against the SRI via
   `mcp_server/sri_client.py`), razón social, company type (SAS / persona
   natural / …), obligado contabilidad, taxpayer regime (general /
   especial / RIMPE…), ambiente SRI (**test / production**), admin user
   email. Nothing invented: unknown RUC = honest error, never a guessed
   record.
4. **Provision & watch** — the wizard enqueues the provisioning job and
   returns; a progress view polls job status (the `get_txn_status`
   pattern). Retrying is safe (idempotency keys); the load/SLO harness
   already proves zero duplicates under retry storm.

### 3.3 Provisioning engine (control plane, deploy-side)

Company + module provisioning is slow and crash-prone → it rides the
**transactional outbox** (`l10n_ec_outbox`, built and load-tested this
round), split in two tiers:

- **Queue (control-plane DB):** the wizard writes a provisioning txn
  (`idem_key = tenant:<tenant_id>`, append-only). Steps follow SFT
  **DEC-6** order and are explicit and idempotent: `verify_ruc` →
  `create_db` (`CREATE DATABASE <tenant> TEMPLATE tpl_<vertical_size>`) →
  `company_sync` (the `l10n_ec.company.setup.wizard` config path inside
  the new DB) → `derive_modules` → `create_admin` → `smoke_test` → `done`.
- **Provisioner (deploy-side CLI/worker, e.g. `scripts/provision_tenant.py`)**
  executes the steps with real privileges Odoo doesn't have:
  - `create_db` = `CREATE DATABASE <tenant> TEMPLATE tpl_<industry>`
    (Odoo's JSON-RPC `db` service `duplicate_database` is the API-shaped
    alternative; direct SQL is what ops already uses and verifies).
  - config/admin steps = gateway calls (`mcp_server`) into the new DB —
    the same tools the SFT side uses, so there is ONE write path.
  - `verify` = independent checks (login works, industry modules
    installed, crop seed present for `agricultural`, zero errors) — the
    harness philosophy: **verify in the system, never trust the tool's
    own response**.

The provisioner is idempotent and crash-resumable (every step re-checkable
by `client_ref`), and all writes carry idempotency keys — the exact
guarantees measured this round (p95, sustained rate, 0 duplicates under
retry storm, 0 errors).

## 4. Connection to Odoo and to SFT

- **Odoo:** registry + wizard + control-plane views are a normal Odoo
  module; tenant DBs install `l10n_ec_industry` too (read-only registry)
  so any tenant can show its own industry's features (in-app help, first
  login tours via `web_tour.tour` — the v18-safe mechanism).
- **SFT side:** mirrors the frozen industry codes (same contract pattern as
  `banana/plantain/cacao/coffee`); the SFT signup/agent UI lists industries
  and features from the mirror — zero drift by test-locked contract.
  `create_tenant` MCP tool = the same provisioning engine entry point the
  wizard uses. Integration contract goes through `docs/integration/`
  (MiMo-SFT owns that tree — coordinated via `docs/plans/a2a/`).

## 5. Finance matrix — what "industry" decides under Ecuadorian law

The registry's **fiscal setup block** + per-industry law packs make these
differences real. All amounts/rates ship in per-industry law modules with
citations at build time (never invented here):

| Decision | All | Agricultural | Hotels | Restaurants | Services |
|---|---|---|---|---|---|
| CoA pack (NIIF) + accounts map | ✓ | crop/biological assets | occupancy revenue | POS/ICE accounts | project/services |
| IVA mapping | 15/0/exempt per law | primary-product rules | tourism treatment | food & beverage | standard + retentions |
| ICE | per regulated goods | — | per law | regulated consumptions | — |
| Retention regime | renta/IVA agents | agro rules | common | common | services retentions |
| Payroll (IESS, décimos, fondos) | ✓ | seasonal rules | tips/service charge | tips/service charge | standard |
| Sector registries | — | MAGAP/BPA, ARCSA, MAATE | municipal patent | health/operating | professional |
| Electronic docs | invoice + retention | + export docs | invoice | POS tickets + invoice | invoice + withholdings |

Boundary rule (legal layer): exact figures live in law packs with
sources, reviewed per industry before that industry goes `available`.
Foreign legal concepts: none, ever.

## 6. Testing & SLO

- Registry: standalone mirror tests (byte-exact codes) + Odoo
  TransactionCase (seed present, wizard renders from registry).
- Wizard: form-flow tests; SRI validation errors surface honestly.
- Provisioning: idempotency under retry storm + independent verification
  (the `tests/perf/load_ingest.py` harness extends with
  `--tool create_tenant`); template build script is re-runnable and
  diff-verifiable (a rebuilt template must pass the same health checks).
- SLO targets stay the ones already measured: p95 enqueue ≤ 100 ms,
  ≥ 500 writes/s on batch paths, **0 duplicates under retry storm, 0
  errors**.

## 7. Non-goals (v1)

- Per-tenant module marketplace / arbitrary module choice (industry set
  only).
- Cross-tenant shared masters (partners/products shared across tenants).
- Automatic template upgrades of existing tenants (documented roadmap).
- Billing/subscription management (separate concern).

## 8. Open questions

1. Control-plane DB: one management DB (`tenant_admin`) on the same Odoo
   cluster? (assumed yes in v1).
2. SFT-side customer-facing signup vs operator-only wizard for v1 (user's
   description reads like an operator/customer flow; registry + MCP tool
   support both — the UI decision is reversible).
3. `tree_id` for `cacao.health` — **answered** by MiMo-SFT (2026-12-08):
   SFT has no per-tree registry yet (plots/facilities only); when it lands
   the identifier is a **label string (QR on the tree)**, not an int —
   `cacao.health.tree_id` stays a free-form **Char (QR string) +
   `plot_ref`** for grouping. Exact code format confirmed when the SFT
   tree registry ships.
4. Multi-vertical (DEC-4) — **CLOSED by user 2026-12-08:** allowed (farm +
   restaurant, same tenant). Documented in `docs/ISO/11_MERCADO_SOMA_MULTI_VERTICAL.md`.
5. **Mercado Soma** (restaurants buy inventory from working farms — catalog,
   proximity/quality/price sourcing) — **agreed by user 2026-12-08**;
   requirements + fiscal layer documented in `docs/ISO/
   11_MERCADO_SOMA_MULTI_VERTICAL.md` §2. Open commercial decisions (pricing
   ownership, marketplace fees, logistics scope, credit terms, quality
   thresholds, POS scope) listed there §5 — decided before that marketplace
   goes `available`.
