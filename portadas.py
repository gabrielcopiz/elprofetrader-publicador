"""Portadas de reels con UNA familia visual (pedido del fundador 03/12: portada estética, elegida, nunca la del algoritmo).
Uso: python portadas.py            -> genera todas las de PIEZAS en publicaciones/reels/<id>-portada.jpg
     python portadas.py p1 s3      -> solo esas (busca por prefijo de id)
Zona segura: todo el texto entre y=300 y y=1620 (recorte 3:4 de la grilla de Instagram y TikTok)."""
import sys, os, pathlib
from playwright.sync_api import sync_playwright

AQUI = os.path.dirname(os.path.abspath(__file__))
REELS = os.path.join(AQUI, "publicaciones", "reels")

# fondo, acento, nombre de troncal
TRONCAL = {
    "cabeza":  ("#221A3D", "#B9A2FF", "Cabeza"),
    "tactica": ("#0E3B33", "#F3E6A6", "Táctica"),
    "pasos":   ("#12324F", "#8ECDF3", "Primeros pasos"),
    "entreno": ("#3A1E10", "#FF9A5C", "Entrenamiento"),
    "real":    ("#1C2230", "#E0A23E", "Trading real"),
}

# id, troncal, título (las *palabras* van en color de acento), bajada corta
PIEZAS = [
    ("p1-mismo-trade-dos-traders", "cabeza", "Mismo trade.\n*Dos traders.*", "Uno perdió un trade. El otro, la cuenta."),
    ("p5-copio-el-trade", "entreno", "Copió el trade.\n*No copió el tamaño.*", "Mismo stop: −1R contra −4R."),
    ("p4-pov-ganaste-3-seguidas", "cabeza", "Ganaste 3 seguidas.\n*Ahí empieza el peligro.*", "La racha no es el plan."),
    ("p2-barras-de-contratos", "tactica", "Mi gráfico\n*no tiene reloj.*", "Barras de contratos, no de minutos."),
    ("p6-recuperar-una-perdida", "pasos", "Perdés la mitad.\n*Volver cuesta el doble.*", "La matemática de recuperar una pérdida."),
    ("s2-reserva-federal-16-y-1630", "tactica", "Habla la\n*Reserva Federal.*", "16:00 y 16:30, hora argentina."),
    ("v03-despues-de-un-stop", "cabeza", "Después de un stop\n*me levanto.*", "Lo único que hago antes de volver."),
    ("s3-perdida-maxima-que-te-sigue", "pasos", "Ganaste 600.\n*Tu margen sigue igual.*", "La pérdida máxima que te persigue."),
    ("s4-sumar-en-contra", "entreno", "Sumar en contra:\n*15 puntos, no 10.*", "Lo que de verdad arriesgás."),
    ("s5-tres-ordenes", "pasos", "Tres órdenes.\n*Confundirlas cuesta.*", "Límite, stop y a mercado."),
    ("v02-semana-real", "real", "Una semana real.\n*Sin filtro.*", "Ganados, perdidos y en cero."),
    ("s6-fondeo-o-plata-propia", "pasos", "Fondeo o\n*plata propia.*", "¿Qué estás arriesgando de verdad?"),
    ("s7-el-miedo-son-tres", "cabeza", "El miedo\n*son tres.*", "Y cada uno te hace hacer algo distinto."),
    ("v04-dias-sin-operar", "cabeza", "No tenés que\n*operar todos los días.*", "Los días que no opero también cuentan."),
    ("s9-sp500-son-500", "pasos", "El S&P 500\n*son 500.*", "No es una empresa."),
    ("v05-dos-trades-en-cero", "real", "Dos trades en cero.\n*Uno perfecto, otro mal.*", "El resultado no dice si lo hiciste bien."),
]

def html(troncal, titulo, bajada):
    fondo, ac, nombre = TRONCAL[troncal]
    t = "<br>".join(
        "".join(f"<em>{p}</em>" if i % 2 else p for i, p in enumerate(linea.split("*")))
        for linea in titulo.split("\n"))
    largo = max(len(l.replace("*", "")) for l in titulo.split("\n"))
    tam = 150 if largo <= 12 else 128 if largo <= 16 else 108 if largo <= 21 else 92
    return f"""<!doctype html><meta charset="utf-8">
<link href="https://fonts.googleapis.com/css2?family=Archivo:wght@800&family=Inter:wght@500&family=IBM+Plex+Mono:wght@500&display=block" rel="stylesheet">
<style>
*{{margin:0;padding:0;box-sizing:border-box}}
body{{width:1080px;height:1920px;background:{fondo};color:#F4F1EA;position:relative;overflow:hidden;font-family:Inter}}
.grid{{position:absolute;inset:0;background-image:linear-gradient(rgba(255,255,255,.045) 2px,transparent 2px),linear-gradient(90deg,rgba(255,255,255,.045) 2px,transparent 2px);background-size:72px 72px}}
.luz{{position:absolute;inset:0;background:radial-gradient(900px 700px at 30% 42%,rgba(255,255,255,.08),transparent 70%)}}
.caja{{position:absolute;left:96px;right:96px;top:300px;bottom:300px;display:flex;flex-direction:column}}
.top{{display:flex;align-items:center;gap:22px;font:500 30px 'IBM Plex Mono';letter-spacing:.14em;text-transform:uppercase;color:{ac}}}
.top i{{display:block;width:56px;height:5px;background:{ac}}}
.mid{{flex:1;display:flex;flex-direction:column;justify-content:center;gap:48px}}
h1{{text-wrap:balance;font:800 {tam}px/1.0 Archivo;letter-spacing:-.025em}}
h1 em{{font-style:normal;color:{ac}}}
.baj{{text-wrap:balance;font:500 46px/1.3 Inter;opacity:.82;max-width:820px;border-left:6px solid {ac};padding-left:30px}}
.bot{{display:flex;justify-content:space-between;align-items:center;font:500 32px 'IBM Plex Mono';opacity:.9}}
.logo .lc{{fill:{ac}}} .logo .lb{{fill:#F4F1EA}}
</style>
<div class="grid"></div><div class="luz"></div>
<div class="caja">
 <div class="top"><i></i>{nombre}</div>
 <div class="mid"><h1>{t}</h1><div class="baj">{bajada}</div></div>
 <div class="bot"><span>@elprofetrader</span>
 <svg class="logo" width="78" height="78" viewBox="0 0 100 100"><rect class="lc" x="31" y="6" width="3" height="16"/><rect class="lc" x="25" y="22" width="15" height="58" rx="1.5"/><rect class="lc" x="31" y="80" width="3" height="16"/><path class="lb" d="M44 22 H58 A18 18 0 0 1 58 58 H44 V47 H58 A7 7 0 0 0 58 33 H44 Z"/></svg></div>
</div>"""

def main(filtro):
    tmp = os.path.join(AQUI, "_portada_tmp.html")
    with sync_playwright() as pw:
        b = pw.chromium.launch(); pg = b.new_page(viewport={"width": 1080, "height": 1920})
        for pid, tr, ti, ba in PIEZAS:
            if filtro and not any(pid.startswith(f) for f in filtro): continue
            open(tmp, "w", encoding="utf-8").write(html(tr, ti, ba))
            pg.goto(pathlib.Path(tmp).as_uri()); pg.wait_for_load_state("networkidle"); pg.wait_for_timeout(400)
            pg.screenshot(path=os.path.join(REELS, pid + "-portada.jpg"), type="jpeg", quality=94); print("OK", pid)
        b.close()
    os.remove(tmp)

if __name__ == "__main__":
    main(sys.argv[1:])
