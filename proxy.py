#!/usr/bin/env python3
"""Proxy minimo entre el reloj Garmin y claude.ai.

El reloj NUNCA habla con claude.ai directo: pega a ESTE proxy, que devuelve
solo {"percent": N}. Las credenciales viven aqui, leidas desde un archivo .env,
nunca en el reloj ni en el repo.

Configuracion (archivo .env en este directorio; ver .env.example):
    CLAUDE_COOKIE  Cookie de sesion completa del navegador (incluye sessionKey
                   y, normalmente, cf_clearance). Es el unico secreto real.
    ORG_ID         UUID de tu organizacion (el de la URL .../organizations/ID).
    STUB_PERCENT   Opcional. Si esta, /usage devuelve ese valor fijo sin tocar
                   claude.ai (util para probar el reloj sin cookie).
    DEBUG          Opcional. Si esta, habilita la ruta /raw de diagnostico.

Endpoints:
    GET /usage    -> {"percent": N}   (lo que consume el reloj)
    GET /raw      -> respuesta cruda de claude.ai (solo con DEBUG)
    GET /health   -> {"ok": true}

Ejecutar local:
    pip install -r requirements.txt
    cp .env.example .env   # y rellena CLAUDE_COOKIE
    python3 proxy.py
    # luego: curl http://localhost:8080/usage  -> {"percent": 11}
"""
import os
import sys

import requests
from flask import Flask, jsonify

# Carga variables desde un archivo .env (mismo directorio) si existe. Asi la
# cookie y el ORG_ID viven en .env (ignorado por git), no en el entorno ni en
# el repo. Si python-dotenv no esta instalado, seguimos leyendo del entorno.
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

app = Flask(__name__)

# Leidas una sola vez al arrancar. Si faltan, fallamos ruidosamente: mejor no
# arrancar que correr en un estado inseguro/silenciosamente roto.
CLAUDE_COOKIE = os.environ.get("CLAUDE_COOKIE")
ORG_ID = os.environ.get("ORG_ID")

UPSTREAM_URL = "https://claude.ai/api/organizations/{org}/usage"

# Headers de navegador: claude.ai/Cloudflare rechazan clientes "no-browser".
BROWSER_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json",
    "Referer": "https://claude.ai/",
}


def map_usage_to_percent(payload):
    """Convierte el JSON de /usage en un entero 0..100 para el reloj.

    Forma real del payload (campos relevantes):
        {
          "five_hour": {"utilization": 11.0, "resets_at": "..."},
          "seven_day": {"utilization":  9.0, "resets_at": "..."},
          ...
        }
    claude.ai limita por dos ventanas simultaneas: la sesion rodante de ~5h
    (five_hour) y la semanal (seven_day), cada una con su propio "utilization".

    Parametros:
        payload (dict): JSON ya parseado de claude.ai/api/.../usage

    Devuelve:
        int en [0, 100]: el porcentaje que se dibuja en la cara del reloj.
        0 si el payload no trae ninguna utilizacion valida (en vez de fallar).

    POLITICA actual: mostramos solo la ventana de 5h (la que sube rapido en
    sesiones intensas). Para cambiarla, edita la lista `windows`:
        - solo 5h (actual):  [payload.get("five_hour")]
        - solo semanal:      [payload.get("seven_day")]
        - la mas cercana:    [payload.get("five_hour"), payload.get("seven_day")]
    Con dos o mas ventanas se toma el max(), es decir el limite que primero
    te frenaria.
    """
    windows = [payload.get("five_hour")]

    utils = []
    for w in windows:
        if isinstance(w, dict) and w.get("utilization") is not None:
            utils.append(w["utilization"])

    if not utils:
        # Forma inesperada o campos nulos: 0 en vez de reventar.
        return 0
    return round(max(utils))


@app.route("/usage", methods=["GET"])
def usage():
    """Endpoint que consume el reloj. Devuelve {"percent": N} y nada mas."""
    # MODO STUB para desarrollo: si STUB_PERCENT esta definido, devolvemos ese
    # valor fijo sin tocar claude.ai (no necesita cookie ni mapeo). Quita la
    # variable de entorno cuando quieras probar contra el upstream real.
    stub = os.environ.get("STUB_PERCENT")
    if stub is not None:
        return jsonify({"percent": int(max(0, min(100, int(stub))))})

    try:
        resp = requests.get(
            UPSTREAM_URL.format(org=ORG_ID),
            headers={**BROWSER_HEADERS, "Cookie": CLAUDE_COOKIE},
            timeout=10,
        )
    except requests.RequestException as e:
        # Sin red / timeout hacia claude.ai.
        return jsonify({"error": "upstream_unreachable", "detail": str(e)}), 502

    if resp.status_code != 200:
        # 401/403 normalmente = cookie expirada o bloqueo de Cloudflare.
        return (
            jsonify({"error": "upstream_status", "status": resp.status_code}),
            502,
        )

    try:
        payload = resp.json()
    except ValueError:
        # Cloudflare suele devolver un HTML de challenge en vez de JSON.
        return jsonify({"error": "non_json_response"}), 502

    percent = map_usage_to_percent(payload)
    return jsonify({"percent": int(max(0, min(100, percent)))})


@app.route("/raw", methods=["GET"])
def raw():
    """DEBUG: devuelve la respuesta CRUDA de claude.ai sin mapear nada.

    Sirve para inspeccionar la forma del JSON de /usage o detectar un challenge
    HTML de Cloudflare. Expone el payload completo, asi que solo se habilita
    cuando DEBUG esta definido en el entorno; en produccion responde 404.
    """
    if os.environ.get("DEBUG") is None:
        return jsonify({"error": "not_found"}), 404

    try:
        resp = requests.get(
            UPSTREAM_URL.format(org=ORG_ID),
            headers={**BROWSER_HEADERS, "Cookie": CLAUDE_COOKIE},
            timeout=10,
        )
    except requests.RequestException as e:
        return jsonify({"error": "upstream_unreachable", "detail": str(e)}), 502

    return jsonify({
        "status": resp.status_code,
        "content_type": resp.headers.get("Content-Type", ""),
        "body_preview": resp.text[:4000],  # recortado por si es enorme
    })


@app.route("/health", methods=["GET"])
def health():
    return jsonify({"ok": True})


if __name__ == "__main__":
    # En modo stub no hacen falta credenciales.
    if os.environ.get("STUB_PERCENT") is None:
        missing = [n for n in ("CLAUDE_COOKIE", "ORG_ID") if not os.environ.get(n)]
        if missing:
            sys.exit("Faltan variables de entorno: " + ", ".join(missing))
    # host 0.0.0.0 para poder pegarle desde el reloj/simulador en tu LAN.
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", "8080")))
