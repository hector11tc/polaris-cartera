"""Actualiza cartera.json a partir de una foto de IBKR.

Uso:
    python scripts/actualizar.py --posiciones posiciones.json --efectivo 317.44 [--fecha 2026-12-29T12:30]

- posiciones.json: la salida tal cual de get_account_positions de IBKR ({"positions": [...]}).
- Formato v2. Recalcula cantidad, coste_eur (cantidad x precio medio, con comisiones),
  valor_eur (valor de mercado de IBKR), pnl_eur (valor_eur - coste_eur), efectivo_eur y actualizado.
- actualizado lleva fecha y hora de Madrid. Si --fecha trae solo el día, se le añade la hora actual.
- Mantiene isin, rol, nombre, tipo y el orden de las filas.
- Posición nueva en IBKR: se añade al final con rol GMB e isin vacío (hay que completarla).
- Posición que ya no está en IBKR: se elimina.
- Nunca toca capital_aportado_eur: solo informa del descuadre.

Salida: JSON con {cambios, nuevas, eliminadas, descuadre_eur, avisos} en stdout.
Código de salida: 0 = sin cambios, 10 = fichero modificado, 1 = error.
"""
import argparse, datetime as dt, json, sys
from pathlib import Path
from zoneinfo import ZoneInfo

RUTA = Path(__file__).resolve().parent.parent / "cartera.json"
ROLES = {"CORE", "S1", "S2", "S3", "GMB", "LIQ"}
TIPOS = {"Índice", "Materia prima", "Sector", "Acción", "Monetario", "Cripto"}
CAMPOS = ["id", "isin", "rol", "nombre", "tipo", "cantidad", "coste_eur", "valor_eur", "pnl_eur"]


def num(x):
    """22.0 -> 22, 10.3 -> 10.3 (como en el fichero escrito a mano)."""
    return int(x) if float(x).is_integer() else round(float(x), 6)


def importes(p):
    """Coste, valor y PnL de una posición de IBKR, en euros con 2 decimales."""
    coste = round(p["position"] * p["average_price"], 2)
    valor = round(p["market_value"], 2)
    return {"coste_eur": coste, "valor_eur": valor, "pnl_eur": round(valor - coste, 2)}


def serializar(d):
    """Mismo formato que el fichero original: una línea por posición, columnas alineadas."""
    filas = [[json.dumps(k, ensure_ascii=False) + ": " + json.dumps(p[k], ensure_ascii=False) for k in CAMPOS]
             for p in d["posiciones"]]
    anchos = [max(len(f[i]) for f in filas) + 1 for i in range(len(CAMPOS))]
    lineas = []
    for f in filas:
        partes = [(c + ",").ljust(anchos[i] + 1) if i < len(CAMPOS) - 1 else c for i, c in enumerate(f)]
        lineas.append("    { " + " ".join(partes).rstrip() + " }")
    cab = {k: d[k] for k in ("version", "actualizado", "capital_aportado_eur", "efectivo_eur")}
    return ("{\n" + "".join(f"  {json.dumps(k)}: {json.dumps(v, ensure_ascii=False)},\n" for k, v in cab.items())
            + '  "posiciones": [\n' + ",\n".join(lineas) + "\n  ]\n}\n")


def validar(d):
    errores = []
    ids = [p["id"] for p in d["posiciones"]]
    if len(ids) != len(set(ids)):
        errores.append("ids repetidos")
    for p in d["posiciones"]:
        if list(p) != CAMPOS:
            errores.append(f"{p.get('id')}: campos incorrectos")
        if p["rol"] not in ROLES:
            errores.append(f"{p['id']}: rol no válido ({p['rol']})")
        if p["tipo"] not in TIPOS:
            errores.append(f"{p['id']}: tipo no válido ({p['tipo']})")
    return errores


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--posiciones", required=True)
    ap.add_argument("--efectivo", type=float, required=True)
    ap.add_argument("--fecha", default=None)
    a = ap.parse_args()
    ahora = dt.datetime.now(ZoneInfo("Europe/Madrid"))
    fecha = a.fecha or ahora.strftime("%Y-%m-%d")
    if "T" not in fecha:
        fecha += ahora.strftime("T%H:%M")

    actual = json.loads(RUTA.read_text(encoding="utf-8"))
    ibkr = {}
    for p in json.loads(Path(a.posiciones).read_text(encoding="utf-8"))["positions"]:
        if p.get("currency") != "EUR":
            print(json.dumps({"error": f"{p['contract_description']} no está en EUR"}), file=sys.stderr)
            return 1
        if p["position"] == 0:
            continue
        if not p.get("market_value"):
            print(json.dumps({"error": f"{p['contract_description']} sin valor de mercado"}), file=sys.stderr)
            return 1
        ibkr[p["contract_description"].split(" @")[0]] = p

    nuevo = dict(actual)
    nuevo["version"] = 2
    nuevo["efectivo_eur"] = round(a.efectivo, 2)
    filas, avisos = [], []
    for fila in actual["posiciones"]:
        p = ibkr.get(fila["id"])
        if p is None:
            continue  # vendida del todo
        fila = dict(fila)
        fila["cantidad"] = num(p["position"])
        fila.update(importes(p))
        filas.append(fila)
    conocidos = {f["id"] for f in actual["posiciones"]}
    nuevas = [t for t in ibkr if t not in conocidos]
    for t in nuevas:
        p = ibkr[t]
        filas.append({"id": t, "isin": "", "rol": "GMB", "nombre": t[:16], "tipo": "Acción",
                      "cantidad": num(p["position"]), **importes(p)})
        avisos.append(f"{t}: posición nueva, completar isin, rol, nombre y tipo")
    eliminadas = [f["id"] for f in actual["posiciones"] if f["id"] not in ibkr]
    nuevo["posiciones"] = filas

    errores = validar(nuevo)
    if errores:
        print(json.dumps({"error": errores}, ensure_ascii=False), file=sys.stderr)
        return 1

    sin_fecha = lambda d: {k: v for k, v in d.items() if k != "actualizado"}
    cambia_datos = sin_fecha(nuevo) != sin_fecha(actual)
    nuevo["actualizado"] = fecha
    cambios = nuevo != actual
    descuadre = round(sum(f["coste_eur"] for f in filas) + nuevo["efectivo_eur"] - nuevo["capital_aportado_eur"], 2)
    if abs(descuadre) > 1:
        avisos.append(f"coste + efectivo − capital aportado = {descuadre} €: posible aportación, retirada, venta o dividendo")

    if cambios:
        RUTA.write_text(serializar(nuevo), encoding="utf-8")
    print(json.dumps({"cambios": cambios, "cambian_datos": cambia_datos, "nuevas": nuevas, "eliminadas": eliminadas,
                      "descuadre_eur": descuadre, "avisos": avisos}, ensure_ascii=False))
    return 10 if cambios else 0


if __name__ == "__main__":
    sys.exit(main())
