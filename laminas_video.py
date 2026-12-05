"""Convierte un carrusel (láminas 1080x1350) en un reel vertical 1080x1920 para publicarlo CON MÚSICA de Instagram.
05/12 (fundador): "los próximos que salgan con música". La API de Instagram no acepta música en carruseles
("audio_id no es un parámetro válido para CAROUSEL_V2") y la web tampoco tiene la opción, así que el carrusel sale
como reel de láminas con su audio_id. El archivo lleva pista de sonido muda (Instagram la exige); la música la pone IG.

Ronda 2 del contralor (05/12): cada lámina entra por partes (los bloques de texto aparecen de a uno), el tiempo de
lectura depende de cuántas líneas tiene, y se tapan el "Deslizá →" y los contadores "0X / 07" (en un reel nadie desliza).

Uso: python laminas_video.py CARPETA ID LAMINAS     -> crea publicaciones/CARPETA/ID.mp4 y ID-portada.jpg
"""
import os, subprocess, sys, tempfile
import numpy as np
from PIL import Image

AQUI = os.path.dirname(os.path.abspath(__file__))
ANCHO, ALTO = 1080, 1920
TRANS = 0.35       # empuje hacia la izquierda entre láminas
PASO = 0.55        # cada bloque de texto entra a este ritmo
CABEZA, PIE = 200, 1220   # arriba (sección + logo) y abajo (usuario) quedan siempre a la vista


def bloques(arr):
    """Renglones con contenido entre CABEZA y PIE, agrupados en bloques (separación <= 40 px)."""
    diff = (np.abs(arr - arr[:, 4:5]).sum(2) > 60)[:, 40:-40].sum(1) > 3
    lineas, s = [], None
    for y, v in enumerate(diff):
        if v and s is None: s = y
        if not v and s is not None:
            if y - s > 4 and CABEZA <= s and y <= PIE: lineas.append((s, y))
            s = None
    grupos = []
    for l in lineas:
        if grupos and l[0] - grupos[-1][1] <= 40: grupos[-1] = (grupos[-1][0], l[1])
        else: grupos.append(l)
    return lineas, grupos


def limpiar(im):
    """Tapa el 'Deslizá →' y el contador 'NN / NN' (zona derecha del pie) con el color de fondo."""
    c = im.getpixel((1070, 1246))
    im.paste(c, (760, 1222, 1080, 1275))
    return im


def estados(ruta, carpeta_tmp, n):
    im = limpiar(Image.open(ruta).convert("RGB"))
    arr = np.asarray(im).astype(int)
    lineas, grupos = bloques(arr)
    fondo_fila = arr[:, 4]
    salida = []
    for k in range(len(grupos) + 1):
        a = np.asarray(im).copy()
        for (y0, y1) in grupos[k:]:
            a[y0 - 6:y1 + 6, :] = fondo_fila[y0 - 6:y1 + 6][:, None, :]
        lienzo = Image.new("RGB", (ANCHO, ALTO), tuple(int(v) for v in fondo_fila[8]))
        lienzo.paste(Image.fromarray(a.astype("uint8")), (0, (ALTO - 1350) // 2))
        p = os.path.join(carpeta_tmp, f"l{n:02d}-{k:02d}.png"); lienzo.save(p); salida.append(p)
    lectura = min(5.0, max(2.0, 0.9 + 0.4 * len(lineas)))
    if n == 1:
        lectura = min(lectura, 2.6)
    return salida, lectura


def armar(carpeta, ident, laminas):
    base = os.path.join(AQUI, "publicaciones", carpeta, ident)
    rutas = [f"{base}-{i:02d}.jpg" for i in range(1, laminas + 1)]
    for r in rutas:
        if not os.path.exists(r): raise FileNotFoundError(r)
    tmp = tempfile.mkdtemp(prefix=f"{ident}-")
    segmentos, duraciones, portada = [], [], None
    for n, r in enumerate(rutas, 1):
        imgs, lectura = estados(r, tmp, n)
        if n == 1:
            portada = imgs[-1]
        # contralor 05/12: cada lámina llega con su título ya puesto (nunca una pantalla vacía en el empuje)
        imgs = imgs[1:] if len(imgs) > 1 else imgs
        lista = os.path.join(tmp, f"seg{n:02d}.txt")
        dur = 0.0
        with open(lista, "w") as f:
            for i, p in enumerate(imgs):
                d = lectura if i == len(imgs) - 1 else PASO
                if i == len(imgs) - 1 and n < len(rutas): d += TRANS
                dur += d
                f.write(f"file '{p.replace(os.sep, '/')}'\nduration {d:.3f}\n")
            f.write(f"file '{imgs[-1].replace(os.sep, '/')}'\n")
        seg = os.path.join(tmp, f"seg{n:02d}.mp4")
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lista,
                        "-vf", "fps=30,format=yuv420p", "-c:v", "libx264", "-crf", "16", "-preset", "fast", seg], check=True)
        segmentos.append(seg)
        duraciones.append(dur - (TRANS if n < len(rutas) else 0))
    entradas, filtros = [], []
    for s in segmentos:
        entradas += ["-i", s]
    previo, t = "0:v", duraciones[0]
    for i in range(1, len(segmentos)):
        filtros.append(f"[{previo}][{i}:v]xfade=transition=slideleft:duration={TRANS}:offset={t:.3f}[x{i}]")
        previo, t = f"x{i}", t + duraciones[i]
    filtros.append(f"[{previo}]scale=in_range=pc:out_range=tv,format=yuv420p[final]")
    total = sum(duraciones)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *entradas,
                    "-f", "lavfi", "-t", f"{total:.2f}", "-i", "anullsrc=r=48000:cl=stereo",
                    "-filter_complex", ";".join(filtros), "-map", "[final]", "-map", f"{len(segmentos)}:a",
                    "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p", "-r", "30",
                    "-c:a", "aac", "-b:a", "128k", "-t", f"{total:.2f}", "-movflags", "+faststart", f"{base}.mp4"], check=True)
    Image.open(portada).convert("RGB").save(f"{base}-portada.jpg", quality=92)
    return f"{base}.mp4", round(total, 1)


if __name__ == "__main__":
    print(armar(sys.argv[1], sys.argv[2], int(sys.argv[3])))
