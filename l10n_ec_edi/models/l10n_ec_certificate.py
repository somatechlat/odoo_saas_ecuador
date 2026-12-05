# -*- coding: utf-8 -*-
"""
Ecuadorian Digital Signature (P12 Certificate) Management
=========================================================
Handles P12 certificate storage, validation, and lifecycle for SRI electronic invoicing.

Regulatory References:
- SRI Ficha Técnica v2.32
- Authorized providers: Security Data, ANF AC Ecuador, Banco Central

ISO/IEC 29148:2018 Compliant
"""
from odoo import models, fields, api, _
from odoo.exceptions import ValidationError
import base64
import hashlib
import logging
import os

# External cryptography library (verified in manifest)
try:
    from cryptography.hazmat.primitives.serialization import pkcs12
    from cryptography import x509
    from cryptography.fernet import Fernet, InvalidToken

    CRYPTO_AVAILABLE = True
except ImportError:
    CRYPTO_AVAILABLE = False

_logger = logging.getLogger(__name__)


def _get_fernet():
    """Return a Fernet cipher for password encryption at rest (P0-3 / C-01).

    Key sources (in priority order):
    1. ``ODOO_L10N_EC_SECRET_KEY`` env var (32-byte urlsafe-base64 Fernet key).
    2. Derived from Odoo's ``database.secret`` (config file, NOT the DB).

    The key is NEVER stored in the database — a ``pg_dump`` alone cannot
    recover the plaintext password.
    """
    if not CRYPTO_AVAILABLE:
        raise ValidationError(
            _("The 'cryptography' library is required for password encryption.")
        )
    key = os.environ.get("ODOO_L10N_EC_SECRET_KEY", "")
    if not key:
        try:
            import odoo.tools.config as _cfg
            secret = _cfg.get("database.secret") or ""
        except Exception:
            secret = ""
        if not secret:
            raise ValidationError(
                _(
                    "Set the ODOO_L10N_EC_SECRET_KEY environment variable "
                    "to enable certificate password encryption at rest."
                )
            )
        key = base64.urlsafe_b64encode(
            hashlib.sha256(secret.encode()).digest()
        ).decode()
    return Fernet(key.encode() if isinstance(key, str) else key)


class L10nEcCertificate(models.Model):
    """
    Ecuadorian Digital Signature Certificate Model.

    Stores P12/PFX certificates for XAdES-BES signing of electronic documents.
    Validates certificate authenticity, expiration, and password correctness.
    """

    _name = "l10n_ec.certificate"
    _description = "Ecuadorian Digital Signature (SRI)"
    _check_company_auto = True
    _order = "state desc, expiration_date"

    name = fields.Char(
        string="Name", required=True, help='Friendly name, e.g. "Firma 2026"'
    )
    company_id = fields.Many2one(
        "res.company", required=True, default=lambda self: self.env.company
    )

    # P12 Certificate Storage
    content = fields.Binary(
        string="Certificate File (.p12)",
        required=True,
        attachment=True,
        help="Upload the .p12 or .pfx file from your authorized provider",
    )
    password = fields.Char(
        string="Password",
        required=True,
        groups="base.group_system",
        help="Password for the .p12 file. Stored securely.",
    )

    # Certificate Metadata (extracted on validation)
    subject_cn = fields.Char(
        string="Subject (CN)", readonly=True, help="Common Name from certificate"
    )
    issuer_cn = fields.Char(
        string="Issuer",
        readonly=True,
        help="Certificate Authority that issued this certificate",
    )
    serial_number = fields.Char(string="Serial Number", readonly=True)
    expiration_date = fields.Date(string="Expiration Date", readonly=True)
    issue_date = fields.Date(string="Issue Date", readonly=True)

    state = fields.Selection(
        [
            ("draft", "Draft"),
            ("active", "Active"),
            ("expired", "Expired"),
            ("invalid", "Invalid Password"),
        ],
        default="draft",
        string="Status",
        readonly=True,
    )

    days_until_expiry = fields.Integer(
        string="Days Until Expiry", compute="_compute_days_until_expiry", store=False
    )

    # ------------------------------------------------------------------
    # Password encryption at rest (P0-3 / C-01)
    # ------------------------------------------------------------------
    password_encrypted = fields.Boolean(
        string="Password Encrypted", default=False, readonly=True,
        help="Whether the stored password is Fernet-encrypted (not plaintext)",
    )

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get("password") and not vals.get("password_encrypted"):
                fernet = _get_fernet()
                vals["password"] = fernet.encrypt(
                    vals["password"].encode("utf-8")
                ).decode("ascii")
                vals["password_encrypted"] = True
        return super().create(vals_list)

    def write(self, vals):
        if vals.get("password") and not vals.get("password_encrypted"):
            fernet = _get_fernet()
            vals["password"] = fernet.encrypt(
                vals["password"].encode("utf-8")
            ).decode("ascii")
            vals["password_encrypted"] = True
        return super().write(vals)

    def get_decrypted_password(self):
        """Return the plaintext P12 password for signing/validation.

        Handles both encrypted and legacy-plaintext records.  Legacy
        plaintext is re-encrypted on the next ``write()``.
        """
        self.ensure_one()
        if not self.password:
            return ""
        if not self.password_encrypted:
            # Legacy plaintext record — encrypt it now to stop the bleeding.
            _logger.warning(
                "Certificate '%s' has a PLAINTEXT password in the database. "
                "Re-saving the record will encrypt it. (P0-3 / C-01)",
                self.name,
            )
            try:
                fernet = _get_fernet()
                self.write({
                    "password": fernet.encrypt(
                        self.password.encode("utf-8")
                    ).decode("ascii"),
                    "password_encrypted": True,
                })
            except Exception:
                pass
            return self.password if not self.password_encrypted else \
                self.get_decrypted_password()
        fernet = _get_fernet()
        try:
            return fernet.decrypt(
                self.password.encode("ascii")
            ).decode("utf-8")
        except InvalidToken:
            raise ValidationError(
                _(
                    "Cannot decrypt the password for certificate '%s'. "
                    "Verify that ODOO_L10N_EC_SECRET_KEY has not changed."
                )
                % self.name
            )

    @api.depends("expiration_date")
    def _compute_days_until_expiry(self):
        """Compute days remaining until certificate expires."""
        today = fields.Date.today()
        for record in self:
            if record.expiration_date:
                delta = record.expiration_date - today
                record.days_until_expiry = delta.days
            else:
                record.days_until_expiry = 0

    def action_validate(self):
        """
        Validate the P12 certificate using cryptography library.

        Performs:
        1. Password verification
        2. Certificate extraction
        3. Expiration date check
        4. Metadata extraction (Subject, Issuer, Serial)

        Raises:
            ValidationError: If password is incorrect or certificate is invalid
        """
        if not CRYPTO_AVAILABLE:
            raise ValidationError(
                _(
                    "The 'cryptography' Python library is not installed. "
                    "Please run: pip install cryptography"
                )
            )

        for record in self:
            if not record.content:
                raise ValidationError(_("Please upload a .p12 file"))

            # Decode P12 content
            try:
                p12_data = base64.b64decode(record.content)
            except Exception:
                record.state = "invalid"
                raise ValidationError(_("Invalid certificate file format"))

            # Load P12 with password
            try:
                private_key, certificate, additional_certs = (
                    pkcs12.load_key_and_certificates(
                        p12_data, record.get_decrypted_password().encode("utf-8")
                    )
                )
            except ValueError as e:
                # Cualquier fallo de carga invalida el certificado: el
                # texto del error varía según la versión de 'cryptography'
                # ("Invalid MAC", "invalid password", error de OpenSSL...),
                # pero en todos los casos el P12 no es utilizable.
                record.state = "invalid"
                if "password" in str(e).lower() or "mac" in str(e).lower():
                    raise ValidationError(
                        _(
                            "Invalid password for P12 certificate. "
                            "Please verify the password is correct."
                        )
                    )
                raise ValidationError(_("Invalid P12 file: %s") % str(e))
            except Exception as e:
                record.state = "invalid"
                raise ValidationError(_("Could not load P12 file: %s") % str(e))

            if not certificate:
                record.state = "invalid"
                raise ValidationError(_("No certificate found in P12 file"))

            # Extract certificate metadata
            try:
                # Subject Common Name
                subject_cn = certificate.subject.get_attributes_for_oid(
                    x509.oid.NameOID.COMMON_NAME
                )
                record.subject_cn = subject_cn[0].value if subject_cn else "Unknown"

                # Issuer Common Name
                issuer_cn = certificate.issuer.get_attributes_for_oid(
                    x509.oid.NameOID.COMMON_NAME
                )
                record.issuer_cn = issuer_cn[0].value if issuer_cn else "Unknown"

                # Serial Number
                record.serial_number = str(certificate.serial_number)

                # Dates.  cryptography < 42 no expone not_valid_*_utc: sin
                # el fallback la extracción falla EN SILENCIO (el warning de
                # abajo) y el certificado queda sin vigencia validada.
                not_before = getattr(certificate, "not_valid_before_utc", None)
                not_after = getattr(certificate, "not_valid_after_utc", None)
                if not_before is None or not_after is None:
                    not_before = certificate.not_valid_before
                    not_after = certificate.not_valid_after
                record.issue_date = not_before.date()
                record.expiration_date = not_after.date()

            except Exception as e:
                _logger.warning("Could not extract certificate metadata: %s", e)
                record.state = "invalid"
                raise ValidationError(
                    _(
                        "Could not extract certificate validity dates: %s. "
                        "The certificate cannot be activated without verified "
                        "validity dates (P1-7)."
                    )
                    % str(e)
                )

            # Check expiration — vigencia es REQUISITO, no fallback (P1-7)
            today = fields.Date.today()
            if not record.expiration_date:
                record.state = "invalid"
                raise ValidationError(
                    _("Certificate has no expiration date. Cannot activate.")
                )
            if record.expiration_date < today:
                record.state = "expired"
                raise ValidationError(
                    _("Certificate expired on %s. Please upload a valid certificate.")
                    % record.expiration_date
                )

            # All checks passed
            record.state = "active"
            _logger.info(
                "Certificate '%s' validated successfully. Expires: %s",
                record.name,
                record.expiration_date,
            )

    def action_check_expiry(self):
        """
        Cron job to check certificate expiration.
        Marks certificates as expired and sends warnings.
        """
        today = fields.Date.today()

        # Find certificates expiring soon or already expired
        expiring_soon = self.search(
            [
                ("state", "=", "active"),
                ("expiration_date", "!=", False),
            ]
        )

        for cert in expiring_soon:
            if cert.expiration_date < today:
                cert.state = "expired"
                _logger.warning(
                    "Certificate '%s' for company '%s' has EXPIRED.",
                    cert.name,
                    cert.company_id.name,
                )
            elif cert.days_until_expiry <= 30:
                _logger.warning(
                    "Certificate '%s' expires in %d days.",
                    cert.name,
                    cert.days_until_expiry,
                )

    _sql_constraints = [
        (
            "uniq_name_company",
            "unique(name, company_id)",
            "Certificate name must be unique per company",
        ),
    ]
