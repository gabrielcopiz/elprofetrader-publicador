"""Solo lee: vistas, alcance, me gusta, guardados, compartidos y seguidores por publicación de Instagram."""
import os, json, urllib.request, urllib.parse
IG_USER = "17841433283485002"; API = "https://graph.facebook.com/v23.0"
def get(ruta, **p):
    p["access_token"] = os.environ["IG_TOKEN"]
    try:
        with urllib.request.urlopen(f"{API}/{ruta}?{urllib.parse.urlencode(p)}", timeout=30) as r: return json.load(r)
    except urllib.error.HTTPError as e: return {"error": e.read().decode()[:200]}
cuenta = get(IG_USER, fields="followers_count,media_count")
print("CUENTA", json.dumps(cuenta))
medios = get(f"{IG_USER}/media", fields="id,timestamp,media_type,media_product_type,permalink,caption,like_count,comments_count", limit="40").get("data", [])
for m in medios:
    ins = get(f"{m['id']}/insights", metric="views,reach,saved,shares,follows,total_interactions")
    if "error" in ins:
        ins = get(f"{m['id']}/insights", metric="views,reach,saved,shares,total_interactions")
    v = {d["name"]: d["values"][0]["value"] for d in ins.get("data", [])}
    cap = (m.get("caption") or "").split("\n")[0][:60]
    print("FILA", json.dumps({"fecha": m["timestamp"], "tipo": m.get("media_product_type"), "link": m["permalink"], "texto": cap, "likes": m.get("like_count"), **v, "err": ins.get("error", "")[:80]}, ensure_ascii=False))
