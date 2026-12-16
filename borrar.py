"""Borra UNA publicación de Instagram por su id (solo por pedido explícito del fundador en el chat)."""
import os, sys, json, urllib.request, urllib.parse
API = "https://graph.facebook.com/v23.0"; mid = sys.argv[1]; tok = os.environ["IG_TOKEN"]
def req(m, url):
    r = urllib.request.Request(url, method=m)
    try:
        with urllib.request.urlopen(r, timeout=30) as x: return x.status, x.read().decode()
    except urllib.error.HTTPError as e: return e.code, e.read().decode()[:300]
print("ANTES", req("GET", f"{API}/{mid}?fields=id,permalink,caption&access_token={tok}")[1][:200])
print("BORRAR", req("DELETE", f"{API}/{mid}?access_token={tok}"))
print("DESPUES", req("GET", f"{API}/{mid}?fields=id,permalink&access_token={tok}"))
