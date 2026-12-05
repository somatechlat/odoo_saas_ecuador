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
except ImportError:
    logging.getLogger(__name__).warning("Zeep library not installed")

_logger = logging.getLogger(__name__)


class SriService(models.AbstractModel):
    _name = "l10n_ec.sri.service"
    _description = "SRI SOAP Web Service Client"

    def _get_client(self, url):
        """
        Factory method to create a Zeep Client with proper timeouts and settings.
        """
        try:
            # P3-5: xml_huge_tree=False + resolve_entities=False — harden
            # against billion-laughs / entity-expansion bombs in XML.
            # SRI responses are small documents; no huge-tree need.
            settings = Settings(strict=False, xml_huge_tree=False,
                                resolve_entities=False)
            transport = Transport(timeout=30, operation_timeout=30)
            return Client(wsdl=url, settings=settings, transport=transport)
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
            "date": getattr(auth, "fechaAutorizacion", None),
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
