"""Cuentas de los posteos t6-01 a t6-21 (Threads, 4 al 10/12/2026). Conteos del diario, no opiniones.
Se corre con: DIARIO_JSON=ruta/al/diario.json python calculos-posteos-t6-2026-12-04-al-10.py
(el diario se baja con publicador/planilla.py bajar(); la clave nunca se escribe en un archivo).
Rango: 21/10/2026 al 25/11/2026 (16 trades). No entran el 1/12 ni el 2/12 (trades ya contados en sus videos)."""
import json, os, sys

d = json.load(open(os.environ["DIARIO_JSON"], encoding="utf-8"))
ts = sorted((t for t in d["trades"].values() if "2026-10-21" <= t["date"] <= "2026-11-25"),
            key=lambda t: (t["date"], t.get("time") or ""))
print("Trades en el rango:", len(ts))

# t6-05 comisiones
com = sum(float(t.get("comm") or 0) for t in ts)
cero = [t for t in ts if float(t["exit"]) == float(t["entry"])]
print("t6-05 · comisiones totales USD:", com)
print("t6-05 · trades que salieron exactamente al precio de entrada:", [(t["date"], t["inst"], t.get("comm")) for t in cero],
      "-> comisión:", sum(float(t.get("comm") or 0) for t in cero))

# t6-08 stops y contratos en el micro (MES, 5 USD por punto, CME)
mes = [t for t in ts if t["inst"] == "MES"]
print("t6-08 · MES:", len(mes), "trades; stop en puntos de", min(float(t["risk"]) for t in mes), "a", max(float(t["risk"]) for t in mes),
      "; contratos de", min(int(t["qty"]) for t in mes), "a", max(int(t["qty"]) for t in mes))
for t in mes:
    print(f"   {t['date']} stop {t['risk']} pts x {t['qty']} contratos = USD {float(t['risk']) * 5 * int(t['qty']):.2f}")

# t6-12 intención del 21/10 y el trade de ese día
dia = d["days"].get("2026-10-21", {})
t21 = [t for t in ts if t["date"] == "2026-10-21"]
print("t6-12 · intención 21/10:", dia.get("intent"))
for t in t21:
    s = 1 if t["side"] == "long" else -1
    print("   trade:", t["inst"], t["side"], t["entry"], "->", t["exit"], "puntos", (float(t["exit"]) - float(t["entry"])) * s,
          "· stop", t["risk"], "· después:", t["psy"].get("after"), "· frase:", t["psy"].get("selftalk"))

# t6-18 compras y ventas
print("t6-18 · compras (long):", sum(t["side"] == "long" for t in ts), "· ventas (short):", sum(t["side"] == "short" for t in ts))

# t6-04 el diario guarda estado antes, después y días sin operar
print("t6-04 · trades con estado antes y después:", sum(bool(t["psy"].get("before")) for t in ts), "/",
      sum(bool(t["psy"].get("after")) for t in ts), "· días sin operar anotados (21/10-25/11):",
      sum(1 for k, v in d["days"].items() if "2026-10-21" <= k <= "2026-11-25" and v.get("skip")))
