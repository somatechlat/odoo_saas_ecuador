# -*- coding: utf-8 -*-
from odoo import models, _
from odoo.exceptions import UserError
from .sri_endpoints import (
    sri_config_key,
    sri_environment_key,
    sri_fallback_url,
)
import logging

# Trusted External Libs
try:
    from zeep import Client, Settings
    from zeep.transports import Transport
    from zeep.exceptions import Fault
    import requests

    _ZEEP_IMPORT_ERROR = None
except ImportError as _zeep_exc:
    # Fallo ruidoso (NFR-07): _get_client() reporta el error real; aquí NO se
    # silencia nada con un stub.
    Client = Settings = Transport = Fault = None
    requests = None
    _ZEEP_IMPORT_ERROR = _zeep_exc

_logger = logging.getLogger(__name__)

# Dureza XML exigida contra billion-laughs / entity expansion (P3-5). Cada
# versión de zeep expone parámetros distintos (p.ej. 4.2.1 tiene
# ``forbid_entities``/``forbid_external`` y NO ``resolve_entities``); se
# construye Settings con la firma EXACTA de la zeep instalada.
_ZEEP_HARDENING = {
    "strict": False,
    "xml_huge_tree": False,
    "resolve_entities": False,
    "forbid_entities": True,
    "forbid_external": True,
    "forbid_dtd": True,
}
# Sin al menos uno de estos controles la instalación NO es segura: se
# rechaza en vez de conectar con expansion de entidades habilitada.
_ZEEP_ENTITY_CONTROL = ("resolve_entities", "forbid_entities")


def normalize_sri_datetime(value):
    """Normaliza fechas del SRI a ``datetime`` naive UTC.

    zeep devuelve ``fechaAutorizacion`` como datetime CON zona horaria
    (p.ej. 2026-12-09 12:23:46-05:00); asignarla a un ``fields.Datetime``
    de Odoo lanza ``ValueError: Datetime field expects a naive datetime``
    (defecto real detectado en la campaña V-1 contra celcer, 2026-12-09).
    Conversión: a UTC y sin tzinfo (convención Odoo). Los valores que no
    son ``datetime`` pasan sin tocar: aquí no se inventa nada.
    """
    if value is None:
        return None
    import datetime as _dt

    if not isinstance(value, _dt.datetime):
        return value
    if value.tzinfo is not None:
        return value.astimezone(_dt.timezone.utc).replace(tzinfo=None)
    return value


def zeep_settings():
    """``zeep.Settings`` con la dureza XML completa soportada por la versión
    instalada de zeep.

    Las versiones de zeep cambian su API de ``Settings``; pasar un kwarg
    desconocido lanza ``TypeError`` (defecto real detectado en la campaña
    V-1 contra celcer, 2026-12-09). Se filtra por firma y se exige control
    de entidades: si la zeep instalada no lo ofrece, error ruidoso.
    """
    if Settings is None:
        raise UserError(
            _(
                "La librería 'zeep' no está instalada en el servidor Odoo. "
                "No se puede hablar SOAP con el SRI. Error de importación: %s"
            )
            % (_ZEEP_IMPORT_ERROR or "desconocido")
        )
    import inspect

    params = inspect.signature(Settings.__init__).parameters
    applied = {k: v for k, v in _ZEEP_HARDENING.items() if k in params}
    if not any(k in applied for k in _ZEEP_ENTITY_CONTROL):
        raise UserError(
            _(
                "La versión instalada de 'zeep' no permite desactivar la "
                "expansión de entidades XML (Settings sin %s). Riesgo de "
                "billion-laughs: no se conecta al SRI."
            )
            % "/".join(_ZEEP_ENTITY_CONTROL)
        )
    return Settings(**applied)


class SriService(models.AbstractModel):
    _name = "l10n_ec.sri.service"
    _description = "SRI SOAP Web Service Client"

    def _get_client(self, url):
        """
        Factory method to create a Zeep Client with proper timeouts and settings.
        """
        if Client is None or Transport is None:
            raise UserError(
                _(
                    "La librería 'zeep' no está instalada en el servidor Odoo. "
                    "No se puede hablar SOAP con el SRI. Error de importación: %s"
                )
                % (_ZEEP_IMPORT_ERROR or "desconocido")
            )
        try:
            # P3-5: xml_huge_tree=False + entidades desactivadas — harden
            # against billion-laughs / entity-expansion bombs in XML.
            # SRI responses are small documents; no huge-tree need. La firma
            # exacta de la zeep instalada la resuelve zeep_settings().
            transport = Transport(timeout=30, operation_timeout=30)
            return Client(
                wsdl=url, settings=zeep_settings(), transport=transport
            )
        except UserError:
            raise
        except Exception as e:
            raise UserError(
                _("Could not connect to SRI WSDL at %s. Error: %s") % (url, str(e))
            )

    def _get_service_url(self, service, environment=None):
        """
        Resolve the WSDL URL for a service in the requested environment.

        Priority: ir.config_parameter (per ambiente, seeded by l10n_ec_base)
        > official SRI fallback URL. The environment ALWAYS drives the host
        (celcer = test, cel = production); the company URL fields are
        environment-agnostic and previously forced production traffic to the
        test host (celcer), so they are no longer used here.
        """
        ambiente = sri_environment_key(environment)
        url = (
            self.env["ir.config_parameter"]
            .sudo()
            .get_param(sri_config_key(service, ambiente))
        )
        return url or sri_fallback_url(service, ambiente)

    def send_document(self, signed_xml_bytes, environment="1"):
        """
        Send signed XML to SRI 'Recepcion' service.
        :param signed_xml_bytes: The XAdES-BES signed XML (bytes)
        :param environment: '1'/'test' or '2'/'production'
        :return: Dict {status, message, details}
        """
        url = self._get_service_url("reception", environment)

        client = self._get_client(url)

        try:
            # SRI expects the XML content as a byte array (base64 encoded automatically by Zeep usually,
            # but SRI WSDL defines it as base64Binary).
            response = client.service.validarComprobante(xml=signed_xml_bytes)

            # Parse Response
            state = response.estado  # 'RECIBIDA' or 'DEVUELTA'

            result = {"status": state, "messages": []}

            # Extract the SRI messages (DEVUELTA carries the rejection
            # reasons).  Guarded: an absent/empty <mensajes> is NOT an
            # error condition and must not be masked as a connection
            # failure.
            comprobantes = getattr(response, "comprobantes", None)
            for comp in getattr(comprobantes, "comprobante", None) or []:
                mensajes = getattr(comp, "mensajes", None)
                for msg in getattr(mensajes, "mensaje", None) or []:
                    result["messages"].append(
                        f"{getattr(msg, 'identificador', '') or ''}: "
                        f"{getattr(msg, 'mensaje', '') or ''} - "
                        f"{getattr(msg, 'informacionAdicional', '') or ''}"
                    )

            return result

        except Fault as e:
            return {"status": "ERROR", "messages": [f"SOAP Fault: {str(e)}"]}
        except Exception as e:
            _logger.exception("SRI Connection Error")
            return {"status": "ERROR", "messages": [f"Connection Fail: {str(e)}"]}

    def check_authorization(self, access_key, environment=None):
        """
        Check authorization status in SRI 'Autorizacion' service.
        :param access_key: 49-digit key
        :param environment: '1'/'test' or '2'/'production' (defaults to the
                            company's configured environment)
        :return: Dict {status, date, xml, authorization_number, messages}.
                 status is one of 'AUTORIZADO', 'NO AUTORIZADO',
                 'EN PROCESO', 'PENDING' (no authorization recorded yet) or
                 'ERROR'.

        'EN PROCESO' and 'PENDING' are retryable states: they are returned
        as such and NEVER masked as connection failures.  Parsing issues
        are reported explicitly instead of being swallowed.
        """
        if environment is None:
            environment = self.env.company.l10n_ec_sri_environment
        url = self._get_service_url("authorization", environment)

        client = self._get_client(url)

        try:
            # NOTE: Parameter is 'claveAccesoComprobante' NOT 'claveAcceso'
            # Discovered via E2E testing against real SRI WSDL
            response = client.service.autorizacionComprobante(
                claveAccesoComprobante=access_key
            )
        except Fault as e:
            return {"status": "ERROR", "messages": [f"SOAP Fault: {str(e)}"]}
        except Exception as e:
            _logger.exception("SRI Connection Error")
            return {"status": "ERROR", "messages": [f"Connection Fail: {str(e)}"]}

        # Parse the response OUTSIDE the connection error handling so
        # structural problems are not mislabeled as network failures.
        autorizaciones = getattr(response, "autorizaciones", None)
        autorizacion = getattr(autorizaciones, "autorizacion", None) if autorizaciones else None

        # SRI returns a list of authorizations (usually 1)
        if not autorizacion:
            return {
                "status": "PENDING",
                "messages": ["No matching authorization found yet."],
            }

        auth = autorizacion[0]
        state = auth.estado  # 'AUTORIZADO', 'NO AUTORIZADO', 'EN PROCESO'

        result = {
            "status": state,
            # Naive UTC: los fields.Datetime de Odoo rechazan tz-aware.
            "date": normalize_sri_datetime(
                getattr(auth, "fechaAutorizacion", None)
            ),
            "xml": getattr(auth, "comprobante", None),
            # Número de autorización del SRI: requisito legal del RIDE
            # (Anexo 3 RDE) y de la trazabilidad del comprobante.
            "authorization_number": getattr(auth, "numeroAutorizacion", None),
            "messages": [],
        }

        # 'EN PROCESO' typically has NO <mensajes> node: guard it instead
        # of crashing into the generic exception handler.
        mensajes = getattr(auth, "mensajes", None)
        lista_mensajes = getattr(mensajes, "mensaje", None) if mensajes else None
        for msg in lista_mensajes or []:
            result["messages"].append(
                f"{getattr(msg, 'mensaje', '') or ''} - "
                f"{getattr(msg, 'informacionAdicional', '') or ''}"
            )

        return result
