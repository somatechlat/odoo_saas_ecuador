# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.
#
# Copyright 2026 Somatech.dev
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0).

"""
Servicio de Consulta Vehicular — Ecuador (ISO-EC-24 FLEET-07)

Consultas gratuitas contra portales oficiales para alimentar la guía de
remisión (l10n_ec_stock) y la flota (l10n_ec_fleet) SIN datos tecleados a
mano.  Cada fuente fue verificada en vivo el 2026-12-09:

* AMT Quito — rtvHistory API (la misma que usa web.amt.gob.ec):
  POST https://apis.amt.gob.ec/api-gateway/public-api/rtvHistory/vehiculo/getData
      body {"dato": placa, "tipo": "0"}   (0=placa, 1=chasis, 2=DUI)
  POST .../revision/getCabecera           body {"numVehiculo", "codRevision"}
  Contrato real: {ok, codRetorno, message, retorno:{vehiculo, revisiones}}.
* AMT — paymentOrders API (valores a pagar: rodaje, infracciones Quito):
  GET https://apis.amt.gob.ec/api-gateway/public-api/paymentOrders/
      vehicle-action/{numVehiculo}/{typeIdVehicle}
  Contrato real: {ok, codRetorno:"0011", message:"AMT001: ..."} cuando el
  vehículo no tiene valores pendientes (HTTP 203).
* ATM Guayaquil — consultarPlaca (HTML público, sin login):
  GET https://consultas.atm.gob.ec/servicio-placas/consultarPlaca?placa=X
* ANT — citaciones por placa/cédula:
  GET https://consultaweb.ant.gob.ec/PortalWEB/paginas/clientes/
      clp_grid_citaciones.jsp?ps_identificacion=X&ps_tipo_identificacion=PLA|CED
* SRI — consultaRubros de matrícula: en 2026-12 el backend exige Keycloak
  (401 sin token); se reporta honestamente como fuente autenticada.

Principio ABSOLUTO (mandato 2026-12-09): jamás inventar datos.  Cuando la
fuente no responde se devuelve {success: False, error: <motivo exacto>} y
NUNCA se rellenan campos.  Fallo ruidoso, jamás silencioso.
"""

import json
import logging
import re

import requests

from odoo import api, models

_logger = logging.getLogger(__name__)

# Endpoints oficiales (verificados en vivo 2026-12-09)
AMT_BASE = "https://apis.amt.gob.ec/api-gateway/public-api/rtvHistory"
AMT_PAYMENT_BASE = (
    "https://apis.amt.gob.ec/api-gateway/public-api/paymentOrders"
)
ATM_PLACA_URL = "https://consultas.atm.gob.ec/servicio-placas/consultarPlaca"
ANT_CITACIONES_URL = (
    "https://consultaweb.ant.gob.ec/PortalWEB/paginas/clientes/"
    "clp_grid_citaciones.jsp"
)
SRI_RUBROS_URL = (
    "https://srienlinea.sri.gob.ec/sri-en-linea/SriVehiculosWeb/"
    "ConsultaValoresPagarVehiculo/Consultas/consultaRubros"
)

REQUEST_TIMEOUT = 20
HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; SomaEC-VehicleLookup/1.0)",
    "Accept": "application/json, text/html;q=0.9,*/*;q=0.8",
}

# Mensaje real capturado de ATM cuando la placa no existe
ATM_NO_EXISTE_RE = re.compile(
    r"La placa ingresada\s+([A-Z0-9]+),\s*no ha sido emitida por la ANT",
    re.I,
)


def _normalize_placa(raw):
    """Normaliza placa ecuatoriana a 7 caracteres (ISO-EC-19 §12.1).

    Secuencias < 1000 se rellenan con ceros: ABC123 -> ABC0123.
    Otros formatos se devuelven tal cual (sin inventar).
    """
    if not raw:
        return ""
    p = re.sub(r"[\s\-]", "", str(raw)).upper()
    m = re.fullmatch(r"([A-Z]{3})(\d{1,3})", p)
    if m:
        return m.group(1) + m.group(2).zfill(4)
    return p


class L10nEcVehicleRegistryService(models.AbstractModel):
    """Servicio de consultas vehiculares (AMT/ATM/ANT/SRI)."""

    _name = "l10n_ec.vehicle.registry.service"
    _description = "Servicio de Consulta Vehicular Ecuador"

    # ------------------------------------------------------------------
    # HTTP honesto: sin disfrazar errores, sin datos inventados
    # ------------------------------------------------------------------
    @api.model
    def _http(self, method, url, body=None):
        """Devuelve (status:int, text:str).  status 0 = error de conexión."""
        try:
            resp = requests.request(
                method,
                url,
                json=body,
                headers=HEADERS,
                timeout=REQUEST_TIMEOUT,
            )
            return resp.status_code, resp.text
        except requests.RequestException as exc:
            _logger.warning("vehicle registry HTTP error %s: %s", url, exc)
            return 0, str(exc)

    # ------------------------------------------------------------------
    # 1) consultar_placa — AMT rtvHistory + ATM (ficha complementaria)
    # ------------------------------------------------------------------
    @api.model
    def consultar_placa(self, placa):
        """Datos del vehículo por PLACA vía AMT (rtvHistory/vehiculo/getData).

        Returns dict {success, source:'amt', http_status, data:{placa,
        marca, modelo, anio, tipo, subtipo, num_vehiculo, chasis_enmascarado,
        revisiones:[...]}, error?} — nunca inventa campos.
        """
        norm = _normalize_placa(placa)
        if not re.fullmatch(r"[A-Z0-9]{6,7}", norm):
            return {
                "success": False,
                "source": "amt",
                "error": "placa inválida: %r" % (placa,),
            }
        status, text = self._http(
            "POST", "%s/vehiculo/getData" % AMT_BASE,
            {"dato": norm, "tipo": "0"},
        )
        return self._parse_amt_data(status, text)

    @api.model
    def _parse_amt_data(self, status, text):
        """Parsea el JSON real de AMT (contrato verificado en vivo)."""
        out = {"success": False, "source": "amt", "http_status": status}
        if status != 200:
            out["error"] = "AMT HTTP %s: %s" % (status, (text or "")[:200])
            return out
        try:
            data = json.loads(text)
        except ValueError as exc:
            out["error"] = "AMT JSON inválido: %s" % exc
            return out
        if data.get("codRetorno") != "0001":
            out["error"] = data.get("message") or (
                "codRetorno=%s" % data.get("codRetorno")
            )
            out["sin_datos"] = True
            return out
        ret = data.get("retorno") or {}
        veh = ret.get("vehiculo") or {}
        out["success"] = True
        out["data"] = {
            "placa": veh.get("placa"),
            "marca": veh.get("marca"),
            "modelo": veh.get("modelo"),
            "anio": veh.get("anio"),
            "tipo": veh.get("tipo"),
            "subtipo": veh.get("subTipo"),
            "num_vehiculo": veh.get("numVehiculo"),
            "chasis_enmascarado": veh.get("chasis"),
            "dui_enmascarado": veh.get("dui"),
            "motor_enmascarado": veh.get("motor"),
            "revisiones": [
                {
                    "cod_revision": r.get("codRevision"),
                    "estado": r.get("estadoRevision"),
                    "fecha_presentacion": r.get("fechaPresentacion"),
                    "fecha_vencimiento": r.get("fechaVencimiento"),
                }
                for r in (ret.get("revisiones") or [])
            ],
        }
        return out

    @api.model
    def consultar_atm_placa(self, placa):
        """Ficha ATM Guayaquil por placa.  'No emitida por la ANT' se
        reporta como sin_datos=True — jamás como éxito."""
        norm = _normalize_placa(placa)
        status, text = self._http("GET", "%s?placa=%s" % (ATM_PLACA_URL, norm))
        out = {"success": False, "source": "atm", "http_status": status}
        if status != 200:
            out["error"] = "ATM HTTP %s: %s" % (status, (text or "")[:200])
            return out
        m = ATM_NO_EXISTE_RE.search(text or "")
        if m:
            out["sin_datos"] = True
            out["error"] = m.group(0)
            return out
        visible = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", text)).strip()
        out["success"] = True
        out["data"] = {"placa": norm, "texto_ficha": visible[:2000]}
        return out

    # ------------------------------------------------------------------
    # 2) consultar_citaciones — ANT clp_grid_citaciones
    # ------------------------------------------------------------------
    @api.model
    def consultar_citaciones(self, identificacion, tipo="PLA"):
        """Citaciones ANT por placa (PLA) o cédula (CED).

        Fuente deep-linkable (ISO-EC-19 §12.1).  Si la fuente está caída
        (502/timeout) se reporta fuente_caida=True con el error exacto.
        ISO-EC-19 exige además fuentes GAD: el llamador debe agregarlas.
        """
        tipo = (tipo or "PLA").upper()
        if tipo not in ("PLA", "CED"):
            return {
                "success": False,
                "source": "ant",
                "error": "tipo inválido: %r (use PLA o CED)" % (tipo,),
            }
        idn = re.sub(r"[\s\-]", "", str(identificacion or "")).upper()
        if not idn:
            return {"success": False, "source": "ant",
                    "error": "identificación vacía"}
        status, text = self._http(
            "GET",
            "%s?ps_identificacion=%s&ps_tipo_identificacion=%s"
            % (ANT_CITACIONES_URL, idn, tipo),
        )
        out = {"success": False, "source": "ant", "http_status": status}
        if status != 200:
            out["error"] = "ANT HTTP %s (fuente caída o bloqueada): %s" % (
                status, (text or "")[:150])
            out["fuente_caida"] = True
            return out
        visible = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", text)).strip()
        if not visible:
            out["sin_datos"] = True
            out["error"] = "ANT respondió vacío"
            return out
        out["success"] = True
        out["data"] = {"identificacion": idn, "tipo": tipo,
                       "texto_resultado": visible[:4000]}
        return out

    # ------------------------------------------------------------------
    # 3) consultar_rubros_matricula — SRI consultaRubros + AMT paymentOrders
    # ------------------------------------------------------------------
    @api.model
    def consultar_rubros_matricula(self, placa):
        """Valores pendientes por matrícula.

        * SRI consultaRubros (IPVM, tasas ANT, SPPAT, JB): backend Keycloak
          → si responde datos se devuelven; si exige auth se reporta
          requiere_auth=True (limitación documentada, sin inventar).
        * AMT paymentOrders (rodaje/infracciones AMT Quito): GET real
          vehicle-action/{numVehiculo}/0; "sin valores" (codRetorno 0011)
          se reporta como lista vacía honesta.
        """
        norm = _normalize_placa(placa)
        out = {"success": False, "source": "sri+amt", "placa": norm,
               "sri": None, "amt": None}

        # Fuente 1: SRI
        status, text = self._http("GET", "%s?placa=%s" % (SRI_RUBROS_URL, norm))
        sri = {"http_status": status}
        if status == 401:
            sri.update({
                "requiere_auth": True,
                "error": "SRI consultaRubros requiere autenticación "
                         "(Keycloak/SPA): no automatizable públicamente",
            })
        elif status != 200:
            sri["error"] = "SRI HTTP %s: %s" % (status, (text or "")[:200])
        elif re.search(r"main\.[0-9a-f]+\.js", text or "") or \
                "Validación de navegadores" in (text or ""):
            sri.update({
                "requiere_auth": True,
                "error": "SRI devolvió el shell del SPA sin datos "
                         "(requiere navegador/autenticación)",
            })
        else:
            sri["data"] = re.sub(
                r"\s+", " ", re.sub(r"<[^>]+>", " ", text)).strip()[:4000]
        out["sri"] = sri

        # Fuente 2: AMT (requiere numVehiculo del lookup por placa)
        amt = {}
        lookup = self.consultar_placa(norm)
        num_veh = (lookup.get("data") or {}).get("num_vehiculo")
        if not num_veh:
            amt["error"] = ("AMT: sin numVehiculo para %s (%s)"
                            % (norm, lookup.get("error") or "sin datos"))
        else:
            status, text = self._http(
                "GET",
                "%s/vehicle-action/%s/0" % (AMT_PAYMENT_BASE, num_veh),
            )
            amt["http_status"] = status
            try:
                data = json.loads(text)
            except ValueError as exc:
                amt["error"] = "AMT JSON inválido: %s" % exc
                data = None
            if data is not None:
                if data.get("codRetorno") == "0011":
                    # Contrato real: sin valores pendientes (HTTP 203)
                    amt["valores"] = []
                    amt["message"] = data.get("message")
                elif data.get("ok"):
                    ret = data.get("retorno")
                    amt["valores"] = ret if isinstance(ret, list) else (
                        ret.get("valores") if isinstance(ret, dict) else [])
                    amt["message"] = data.get("message")
                else:
                    amt["error"] = data.get("message") or (
                        "codRetorno=%s" % data.get("codRetorno"))
        out["amt"] = amt

        ok = bool(sri.get("data")) or "valores" in amt
        out["success"] = ok
        if not ok:
            errors = [e for e in (sri.get("error"), amt.get("error")) if e]
            out["error"] = " | ".join(errors) or "sin datos de rubros"
        return out

    # ------------------------------------------------------------------
    # 4) validar_certificado — RTV vía AMT revision/getCabecera
    # ------------------------------------------------------------------
    @api.model
    def validar_certificado(self, placa):
        """Valida el certificado de revisión vehicular (RTV) vigente.

        Fuente primaria AMT (la misma que emite el certificado): último
        codRevision del vehículo + getCabecera (numCertificado, estado,
        defectos).  Devuelve {success, data:{certificado, estado,
        fecha_vencimiento, defectos...}} o error honesto.
        """
        norm = _normalize_placa(placa)
        lookup = self.consultar_placa(norm)
        if not lookup.get("success"):
            return {
                "success": False,
                "source": "amt",
                "error": "sin datos del vehículo %s: %s"
                         % (norm, lookup.get("error") or "sin datos"),
            }
        revisiones = (lookup.get("data") or {}).get("revisiones") or []
        if not revisiones:
            return {
                "success": False,
                "source": "amt",
                "sin_datos": True,
                "error": "vehículo %s sin revisiones RTV registradas" % norm,
            }
        # Última convocatoria = primera de la lista (contrato AMT)
        ultima = revisiones[0]
        status, text = self._http(
            "POST", "%s/revision/getCabecera" % AMT_BASE,
            {"numVehiculo": lookup["data"]["num_vehiculo"],
             "codRevision": ultima["cod_revision"]},
        )
        out = {"success": False, "source": "amt", "http_status": status}
        if status != 200:
            out["error"] = "AMT HTTP %s: %s" % (status, (text or "")[:200])
            return out
        try:
            data = json.loads(text)
        except ValueError as exc:
            out["error"] = "AMT JSON inválido: %s" % exc
            return out
        if data.get("codRetorno") != "0001":
            out["error"] = data.get("message") or (
                "codRetorno=%s" % data.get("codRetorno"))
            return out
        ret = data.get("retorno") or {}
        rev = ret.get("revision") or {}
        out["success"] = True
        out["data"] = {
            "placa": norm,
            "num_certificado": rev.get("numCertificado"),
            "estado": rev.get("estadoRevision"),
            "fecha_vencimiento": rev.get("fechaVencimientoRt"),
            "fecha_presentacion": rev.get("fechaPrimeraRevision"),
            "institucion": rev.get("institucion"),
            "kilometraje": rev.get("kilometraje"),
            "defectos_mecatronicos": ret.get("defectosMecatronicos") or [],
            "defectos_visuales": ret.get("defectosVisuales") or [],
            "defectos_medibles": ret.get("defectosMedibles") or [],
            "total_defectos": ret.get("total") or {},
        }
        return out

    # ------------------------------------------------------------------
    # Enriquecimiento de guía de remisión (mandato: cero datos tecleados)
    # ------------------------------------------------------------------
    @api.model
    def enrich_vehicle_from_registry(self, vehicle):
        """Rellena l10n_ec.vehicle desde AMT según su license_plate.

        Solo escribe campos que la fuente devolvió.  Si la fuente falla
        lanza UserError con el error EXACTO — jamás rellena a ciegas.
        """
        placa = _normalize_placa(vehicle.license_plate)
        res = self.consultar_placa(placa)
        if not res.get("success"):
            from odoo.exceptions import UserError
            from odoo import _
            raise UserError(_(
                "No se pudo consultar el registro vehicular para la placa "
                "%s: %s"
            ) % (placa, res.get("error") or "sin datos"))
        data = res["data"]
        vals = {}
        if data.get("marca"):
            vals["brand"] = data["marca"]
        if data.get("anio"):
            vals["model_year"] = str(data["anio"])
        if data.get("modelo") and not vehicle.name:
            vals["name"] = "%s %s" % (data["marca"], data["modelo"])
        if vals:
            vehicle.write(vals)
        return {"success": True, "updated": vals, "data": data}
