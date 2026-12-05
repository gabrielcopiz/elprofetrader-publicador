"""Convierte un carrusel (láminas 1080x1350) en un reel vertical 1080x1920 para publicarlo CON MÚSICA de Instagram.
05/12 (fundador): "los próximos que salgan con música". La API de Instagram no acepta música en carruseles
("audio_id no es un parámetro válido para CAROUSEL_V2") y la web tampoco tiene la opción, así que el carrusel sale
como reel de láminas con su audio_id. El archivo lleva pista de sonido muda (Instagram la exige); la música la pone IG.

Uso: python laminas_video.py CARPETA ID LAMINAS     -> crea publicaciones/CARPETA/ID.mp4 y ID-portada.jpg
"""
import os, subprocess, sys
from PIL import Image

AQUI = os.path.dirname(os.path.abspath(__file__))
SEG = 3.6       # segundos por lámina (texto para leer)
TRANS = 0.35    # empuje hacia la izquierda entre láminas
ANCHO, ALTO = 1080, 1920


def fondo(lamina):
    """Color de fondo = el del borde de la lámina, para que el marco vertical no se note."""
    im = Image.open(lamina).convert("RGB")
    w, h = im.size
    pts = [im.getpixel((x, y)) for x in (4, w // 2, w - 5) for y in (4, h - 5)]
    r, g, b = (sorted(c[i] for c in pts)[len(pts) // 2] for i in range(3))
    return f"0x{r:02X}{g:02X}{b:02X}", (r, g, b)


def armar(carpeta, ident, laminas):
    base = os.path.join(AQUI, "publicaciones", carpeta, ident)
    rutas = [f"{base}-{i:02d}.jpg" for i in range(1, laminas + 1)]
    for r in rutas:
        if not os.path.exists(r):
            raise FileNotFoundError(r)
    # En un reel no se "desliza": se tapa el "Deslizá →" de la primera lámina con el color de fondo de esa zona
    import tempfile
    im = Image.open(rutas[0]).convert("RGB")
    if im.size == (1080, 1350):
        c = im.getpixel((1070, 1250))
        Image.Image.paste(im, c, (800, 1220, 1010, 1280))
        tmp = os.path.join(tempfile.gettempdir(), f"{ident}-01-reel.jpg"); im.save(tmp, quality=95); rutas[0] = tmp
    entradas, filtros = [], []
    for i, r in enumerate(rutas):
        color, _ = fondo(r)
        dur = SEG + (TRANS if i < len(rutas) - 1 else 0)
        entradas += ["-loop", "1", "-t", f"{dur:.2f}", "-i", r]
        filtros.append(f"[{i}:v]scale={ANCHO}:-2,pad={ANCHO}:{ALTO}:0:(oh-ih)/2:color={color},fps=30,format=yuv420p,setsar=1[v{i}]")
    previo, t = "v0", SEG
    for i in range(1, len(rutas)):
        filtros.append(f"[{previo}][v{i}]xfade=transition=slideleft:duration={TRANS}:offset={t:.2f}[x{i}]")
        previo, t = f"x{i}", t + SEG
    filtros.append(f"[{previo}]scale=in_range=pc:out_range=tv,format=yuv420p[final]")
    previo = "final"
    total = SEG * len(rutas)
    cmd = ["ffmpeg", "-y", "-loglevel", "error", *entradas,
           "-f", "lavfi", "-t", f"{total:.2f}", "-i", "anullsrc=r=48000:cl=stereo",
           "-filter_complex", ";".join(filtros), "-map", f"[{previo}]", "-map", f"{len(rutas)}:a",
           "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p", "-r", "30",
           "-c:a", "aac", "-b:a", "128k", "-t", f"{total:.2f}", "-movflags", "+faststart", f"{base}.mp4"]
    subprocess.run(cmd, check=True)
    # Portada: la primera lámina en el mismo marco vertical
    _, rgb = fondo(rutas[0])
    tapa = Image.new("RGB", (ANCHO, ALTO), rgb)
    im = Image.open(rutas[0]).convert("RGB").resize((ANCHO, round(ANCHO * Image.open(rutas[0]).height / Image.open(rutas[0]).width)))
    tapa.paste(im, (0, (ALTO - im.height) // 2))
    tapa.save(f"{base}-portada.jpg", quality=92)
    return f"{base}.mp4"


if __name__ == "__main__":
    print(armar(sys.argv[1], sys.argv[2], int(sys.argv[3])))
