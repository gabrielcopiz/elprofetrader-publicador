"""Cuentas que respaldan los números de threads/posteos-2026-12-10-al-31.json (borradores del 10 al 31/12/2026).
Son cálculos exactos o conteos del diario, no opiniones. Se corre con: python calculos-posteos-2026-12-10-al-31.py
Opcional: DIARIO_JSON=ruta/al/diario.json para recontar los datos del diario (sin llave, sin red).
No publica ni modifica nada."""
import calendar
import datetime
import json
import os
from functools import lru_cache


def racha(n, q, k):
    """Probabilidad exacta de ver al menos una racha de k pérdidas seguidas en n trades independientes (pérdida q)."""
    @lru_cache(None)
    def f(i, r):
        if r >= k:
            return 1.0
        if i == n:
            return 0.0
        return q * f(i + 1, r + 1) + (1 - q) * f(i + 1, 0)
    return f(0, 0)


print("== t5-02 · Pérdida máxima calculada en el momento (ejemplo didáctico) ==")
cuenta, perdida_max, flotante = 25000, 1000, 400
piso = cuenta - perdida_max
print(f"Piso inicial {piso}; ganancia sin cerrar +{flotante}, salida en cero")
print(f"En el momento: piso {piso + flotante}, margen {cuenta - (piso + flotante)} · al cierre del día: piso {piso}, margen {cuenta - piso}")

print("\n== t5-14 · Regla de consistencia (ejemplo didáctico) ==")
total, mejor, limite = 1500, 900, 0.50
necesario = mejor / limite
print(f"Peso del mejor día: {mejor/total*100:.0f} % · total necesario con límite {limite*100:.0f} %: {necesario:.0f} · faltan {necesario-total:.0f}")

print("\n== t5-20 · Cuántos stops entran y racha de 4 ==")
print(f"1000 / 250 = {1000//250} stops")
print(f"Al menos 4 stops seguidos en 20 trades con 40 % de acierto: {racha(20, 0.6, 4)*100:.1f} %")
print(f"(control con lo ya publicado en t04: 5 seguidos en 100 trades = {racha(100, 0.6, 5)*100:.1f} %)")

print("\n== t5-21 · Tres stops seguidos ==")
print(f"0,6 x 0,6 x 0,6 = {0.6**3*100:.1f} %")

print("\n== t5-35 · Cerrar los ganadores antes (esperanza por trade, sin comisiones) ==")
print(f"Plan 1 a 2: 0,4 x 2 - 0,6 x 1 = {0.4*2 - 0.6*1:+.1f}R · cerrando en 1 a 1: 0,4 x 1 - 0,6 x 1 = {0.4*1 - 0.6*1:+.1f}R")

print("\n== t5-37 · Valor de un contrato con precio de ejemplo 7.000 (multiplicadores CME) ==")
print(f"ES: 7000 x 50 = {7000*50} · MES: 7000 x 5 = {7000*5}")

print("\n== Fechas ==")
dic = [d for d in calendar.Calendar().itermonthdates(2026, 12) if d.month == 12 and d.weekday() == 4]
tercer_viernes = dic[2]
print(f"Tercer viernes de diciembre 2026 (vencimiento): {tercer_viernes} · lunes anterior (cambio de contrato, regla CME): {tercer_viernes - datetime.timedelta(days=4)}")
mar = [d for d in calendar.Calendar().itermonthdates(2027, 3) if d.month == 3 and d.weekday() == 6]
print(f"Horario de verano de EE. UU. 2027 (segundo domingo de marzo): {mar[1]} -> desde el lunes {mar[1] + datetime.timedelta(days=1)} la apertura de Nueva York es 10:30 de Argentina")

print("\n== Horarios (EE. UU. en horario de invierno: Nueva York = Argentina - 2 h) ==")
print("Inflación 8:30 de Nueva York = 10:30 de Argentina (t5-01)")
print("Apertura de la Bolsa de Nueva York 9:30 = 11:30 de Argentina")
print("Cierre anticipado del 24/12, 13:00 de Nueva York = 15:00 de Argentina (t5-40, t5-43)")
print("Horario de CME del 24, 25 y 31/12 y del 1/1: SIN VERIFICAR, no se usa")

ruta = os.environ.get("DIARIO_JSON")
print("\n== Datos del diario ==")
if not ruta:
    print("Sin DIARIO_JSON: se omite el recuento (datos leídos por la API el 29/11/2026, anotados en cada posteo).")
else:
    d = json.load(open(ruta, encoding="utf-8"))
    ts = sorted(d["trades"].values(), key=lambda t: (t["date"], t.get("time") or ""))
    def pts(t):
        return (float(t["exit"]) - float(t["entry"])) * (1 if t.get("side") == "long" else -1)
    print(f"Trades: {len(ts)} ({ts[0]['date']} a {ts[-1]['date']})")
    for t in ts:
        print(f"  {t['date']} {t.get('inst')} {t.get('side')} {pts(t):+.2f} pts · después: {(t.get('psy') or {}).get('after')} · ejecución: {(t.get('psy') or {}).get('exec')}")
    despues = {}
    for t in ts:
        a = (t.get("psy") or {}).get("after")
        despues[a] = despues.get(a, 0) + 1
    print("t5-32 · palabra de después:", despues)
    sat_stop = [t["date"] for t in ts if (t.get("psy") or {}).get("after") == "Satisfecho" and pts(t) < 0]
    print("t5-32 · 'Satisfecho' con stop:", sat_stop)
    print("t5-15 · últimos 4 trades hasta el 27/11:", [f"{t['date']} {pts(t):+.2f}" for t in ts if t["date"] <= "2026-11-27"][-4:])
    skips = {k: v["skip"]["reason"] for k, v in d["days"].items() if v.get("skip") and "2026-10-21" <= k <= "2026-11-27"}
    print(f"t5-31 · días sin operar con motivo: {len(skips)} · señal {sum(1 for r in skips.values() if r == 'senal')} · ausente {sum(1 for r in skips.values() if r == 'ausente')}")
    print("t5-19 · contratos por trade: MES", sorted({t['qty'] for t in ts if t.get('inst') == 'MES'}), "ES", sorted({t['qty'] for t in ts if t.get('inst') == 'ES'}))
