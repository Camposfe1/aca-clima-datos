#!/usr/bin/env python3
"""Descarga el pronóstico municipal del SMN-CONAGUA y publica un JSON pequeño por estado.

Método 1: pronóstico diario por municipio (hoy + 3 días).
Método 3: pronóstico horario por municipio (48 horas).

Salida (carpeta --salida, por defecto "sitio"):
  indice.json        -> fecha de actualización y lista de estados
  estado_NN.json     -> un archivo por estado (clave INEGI de 2 dígitos)

Si la descarga falla o los datos son sospechosos, el script termina con error
y NO escribe nada, así el sitio publicado conserva los datos anteriores.
"""
import argparse
import gzip
import json
import os
import sys
import time
import urllib.request
from datetime import datetime, timezone

BASE = "https://smn.conagua.gob.mx/tools/GUI/webservices/?method={}"
MIN_REGISTROS_DIARIO = 5000    # ~2,470 municipios x 4 días; muy por debajo = descarga rota
MIN_REGISTROS_HORARIO = 50000  # ~2,470 municipios x 48 horas


def descargar(metodo, intentos=3):
    url = BASE.format(metodo)
    ultimo = None
    for i in range(intentos):
        try:
            req = urllib.request.Request(
                url, headers={"User-Agent": "ACA-Vademecum-clima/1.0 (datos publicos SMN)"}
            )
            with urllib.request.urlopen(req, timeout=120) as r:
                return r.read()
        except Exception as e:  # noqa: BLE001
            ultimo = e
            time.sleep(5 * (i + 1))
    raise RuntimeError(f"No se pudo descargar el método {metodo}: {ultimo}")


def decodificar(raw):
    """Acepta gzip o JSON plano; JSON como arreglo o una línea por registro."""
    if raw[:2] == b"\x1f\x8b":
        raw = gzip.decompress(raw)
    try:
        texto = raw.decode("utf-8")
    except UnicodeDecodeError:
        texto = raw.decode("latin-1")
    texto = texto.strip()
    try:
        datos = json.loads(texto)
        if isinstance(datos, dict):
            for v in datos.values():
                if isinstance(v, list):
                    return v
            raise ValueError("JSON con forma inesperada")
        return datos
    except json.JSONDecodeError:
        regs = []
        for linea in texto.splitlines():
            linea = linea.strip().rstrip(",")
            if linea.startswith("{"):
                regs.append(json.loads(linea))
        return regs


def num(x, dec=1):
    """Los números llegan como texto, a veces con espacios (' 0.88')."""
    try:
        v = round(float(str(x).strip()), dec)
    except (TypeError, ValueError):
        return None
    return int(v) if v == int(v) else v


def txt(x):
    return None if x is None else str(x).strip()


def reducir_dia(r):
    return {
        "n": num(r.get("ndia"), 0),
        "f": txt(r.get("dloc")),
        "tx": num(r.get("tmax")),
        "tn": num(r.get("tmin")),
        "c": txt(r.get("desciel")),
        "pp": num(r.get("probprec"), 0),
        "p": num(r.get("prec")),
        "v": num(r.get("velvien")),
        "d": txt(r.get("dirvienc")),
        "cn": num(r.get("cc"), 0),
    }


def reducir_hora(r):
    return {
        "n": num(r.get("nhor"), 0),
        "h": txt(r.get("hloc")),
        "t": num(r.get("temp")),
        "hr": num(r.get("hr"), 0),
        "pr": num(r.get("dpt")),
        "c": txt(r.get("desciel")),
        "pp": num(r.get("probprec"), 0),
        "p": num(r.get("prec")),
        "v": num(r.get("velvien")),
        "rf": num(r.get("raf")),
        "d": txt(r.get("dirvienc")),
    }


def armar(diarios, horarios):
    estados = {}

    def municipio(r):
        ides = str(int(str(r["ides"]).strip())).zfill(2)
        idmun = str(int(str(r["idmun"]).strip())).zfill(3)
        est = estados.setdefault(ides, {"nombre": txt(r.get("nes")), "municipios": {}})
        return est["municipios"].setdefault(
            idmun,
            {
                "nombre": txt(r.get("nmun")),
                "lat": num(r.get("lat"), 4),
                "lon": num(r.get("lon"), 4),
                "dh": num(r.get("dh"), 0),
                "dias": [],
                "horas": [],
            },
        )

    for r in diarios:
        municipio(r)["dias"].append(reducir_dia(r))
    for r in horarios:
        municipio(r)["horas"].append(reducir_hora(r))

    for est in estados.values():
        for m in est["municipios"].values():
            m["dias"].sort(key=lambda x: (x["n"] is None, x["n"]))
            m["horas"].sort(key=lambda x: (x["n"] is None, x["n"]))
    return estados


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--salida", default="sitio")
    ap.add_argument("--entrada1", help="archivo local del método 1 (pruebas)")
    ap.add_argument("--entrada3", help="archivo local del método 3 (pruebas)")
    ap.add_argument("--sin-minimos", action="store_true", help="solo para pruebas")
    a = ap.parse_args()

    def obtener(metodo, ruta):
        if ruta:
            with open(ruta, "rb") as f:
                return f.read()
        return descargar(metodo)

    diarios = decodificar(obtener(1, a.entrada1))
    horarios = decodificar(obtener(3, a.entrada3))
    print(f"Registros diarios: {len(diarios)}, horarios: {len(horarios)}")

    if not a.sin_minimos:
        if len(diarios) < MIN_REGISTROS_DIARIO or len(horarios) < MIN_REGISTROS_HORARIO:
            sys.exit("Datos incompletos o formato cambiado; no se publica nada.")

    estados = armar(diarios, horarios)
    if not estados:
        sys.exit("No se obtuvo ningún estado; no se publica nada.")

    os.makedirs(a.salida, exist_ok=True)
    ahora = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    indice = {"actualizado": ahora, "fuente": "SMN-CONAGUA", "estados": []}

    carpeta_mun = os.path.join(a.salida, "mun")
    os.makedirs(carpeta_mun, exist_ok=True)

    for ides, est in sorted(estados.items()):
        nombre_archivo = f"estado_{ides}.json"
        ligero = {}
        for idmun, m in est["municipios"].items():
            ligero[idmun] = {"nombre": m["nombre"], "lat": m["lat"], "lon": m["lon"]}
            m_horas = [h for h in m["horas"] if h["n"] is None or h["n"] >= 0]
            completo = {
                "actualizado": ahora,
                "cve": ides + idmun,
                "nombre": m["nombre"],
                "estado": est["nombre"],
                "lat": m["lat"],
                "lon": m["lon"],
                "dh": m["dh"],
                "dias": m["dias"],
                "horas": m_horas,
            }
            with open(os.path.join(carpeta_mun, f"{ides}{idmun}.json"), "w", encoding="utf-8") as f:
                json.dump(completo, f, ensure_ascii=False, separators=(",", ":"))
        cuerpo = {"actualizado": ahora, "ides": ides, "estado": est["nombre"], "municipios": ligero}
        with open(os.path.join(a.salida, nombre_archivo), "w", encoding="utf-8") as f:
            json.dump(cuerpo, f, ensure_ascii=False, separators=(",", ":"))
        indice["estados"].append(
            {"ides": ides, "nombre": est["nombre"], "archivo": nombre_archivo, "municipios": len(est["municipios"])}
        )

    with open(os.path.join(a.salida, "indice.json"), "w", encoding="utf-8") as f:
        json.dump(indice, f, ensure_ascii=False, separators=(",", ":"))
    print(f"Listo: {len(estados)} estados en '{a.salida}'.")


if __name__ == "__main__":
    main()
