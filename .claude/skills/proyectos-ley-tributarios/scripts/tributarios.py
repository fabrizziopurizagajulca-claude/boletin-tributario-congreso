#!/usr/bin/env python3
"""Boletín diario de proyectos de ley tributarios del Congreso del Perú."""
import argparse, datetime as dt, html, json, os, re, smtplib, sys, urllib.request
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(os.path.dirname(HERE), "salida")
STATE = os.path.expanduser("~/.claude/state/proyectos-ley-tributarios.json")
API = "https://api.congreso.gob.pe/spley-portal-service"
PORTAL = "https://wb2server.congreso.gob.pe/spley-portal"
# El portal rechaza (403) clientes sin User-Agent de navegador.
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36"

def keywords():
    with open(os.path.join(HERE, "keywords.txt"), encoding="utf-8") as f:
        return [l.strip().lower() for l in f if l.strip()]

def _req(path, body=None):
    r = urllib.request.Request(API + path, headers={"User-Agent": UA, "Content-Type": "application/json"},
                               data=json.dumps(body).encode() if body is not None else None)
    with urllib.request.urlopen(r, timeout=30) as f:
        return json.load(f)["data"]

def fetch_proyectos(desde, hasta):
    """Proyectos presentados entre desde y hasta (YYYY-MM-DD) en Diputados (D) y Senado (S)."""
    per = max(p["perParId"] for p in _req("/periodo-parlamentario"))
    out = []
    for cam in ("D", "S"):
        start = 0
        while True:
            d = _req("/proyecto-ley/lista-con-filtro", {"codTipoParl": cam, "perParId": per,
                     "fecPresentacionDesde": desde, "fecPresentacionHasta": hasta,
                     "pageSize": 100, "rowStart": start})
            for x in d["proyectos"]:
                out.append({"numero": x["proyectoLey"], "fecha": x["fecPresentacion"][:10],
                            "titulo": x["titulo"] or "", "autor": x.get("autores") or x.get("desProponente") or "",
                            "url": f"{PORTAL}/#/{'diputados' if cam == 'D' else 'senado'}/expediente/{x['perParId']}/{x['pleyNum']}"})
            start += 100
            if start >= d["rowsTotal"] or not d["proyectos"]:
                break
    return out

NORMAS_URL = "https://diariooficial.elperuano.pe/Normas/Filtro?dateparam="
ENTIDADES_TRIB = ("ADUANAS Y DE ADMINISTRACIÓN TRIBUTARIA", "TRIBUNAL FISCAL")

def fetch_normas(desde, hasta):
    """Normas legales publicadas en El Peruano entre desde y hasta (date). Devuelve dicts como fetch_proyectos."""
    import urllib.parse
    d = urllib.parse.quote(hasta.strftime("%m/%d/%Y 00:00:00"))
    body = urllib.parse.urlencode({"cddesde": desde.strftime("%d/%m/%Y"), "cdhasta": hasta.strftime("%d/%m/%Y")}).encode()
    r = urllib.request.Request(NORMAS_URL + d, data=body, headers={"User-Agent": UA, "X-Requested-With": "XMLHttpRequest"})
    with urllib.request.urlopen(r, timeout=60) as f:
        t = f.read().decode("utf-8", "replace")
    out = []
    for a in re.findall(r'<article class="edicionesoficiales_articulos">(.*?)</article>', t, re.S):
        ent = re.search(r"<h4>(.*?)</h4>", a, re.S); h5 = re.search(r'<h5>\s*<a href="([^"]+)"[^>]*>(.*?)</a>', a, re.S)
        fe = re.search(r"Fecha:\s*([0-9/]+)", a); ps = re.findall(r"<p>(.*?)</p>", a, re.S)
        if not h5: continue
        clean = lambda x: html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", x))).strip()
        out.append({"numero": clean(h5.group(2)), "fecha": fe.group(1) if fe else "", "titulo": clean(ps[-1]) if ps else "",
                    "autor": clean(ent.group(1)) if ent else "", "url": h5.group(1)})
    if not out and "edicionesoficiales" not in t:
        raise RuntimeError("El Peruano: respuesta sin normas (¿cambió el formato?)")
    return out

def es_norma_tributaria(n, kws):
    if any(e in n["autor"].upper() for e in ENTIDADES_TRIB):
        return True
    return es_tributario({"titulo": n["titulo"] + " " + n["numero"]}, kws)

def es_tributario(p, kws):
    t = (p["titulo"] or "").lower()
    return any(re.search(r"\b" + re.escape(k) if len(k) <= 4 else re.escape(k), t) for k in kws)

def _tabla(items, vacio):
    if not items: return f"<p>{vacio}</p>"
    rows = "".join(
        f"<tr><td><a href='{html.escape(p['url'])}'>{html.escape(str(p['numero']))}</a></td>"
        f"<td>{html.escape(str(p['fecha']))}</td><td>{html.escape(p['titulo'])}</td>"
        f"<td>{html.escape(p['autor'])}</td></tr>" for p in items)
    return f"<table border=0 cellpadding=8>{rows}</table>"

def render(items, fecha, normas=None, aviso=""):
    sec = f"<h2>Proyectos de ley ({len(items)})</h2>" + _tabla(items, "Sin proyectos de ley tributarios nuevos.")
    if normas is not None:
        muni = [n for n in normas if n["autor"].upper().startswith("MUNICIPALIDAD")]
        nac = [n for n in normas if n not in muni]
        sec += (f"<h2>Normas nacionales en El Peruano ({len(nac)})</h2>"
                + _tabla(nac, "Sin normas tributarias nacionales publicadas.")
                + f"<h2>Ordenanzas municipales tributarias ({len(muni)})</h2>"
                + _tabla(muni, "Sin ordenanzas municipales tributarias."))
    if aviso: sec += f"<p><i>{html.escape(aviso)}</i></p>"
    return (f"<!DOCTYPE html><html lang='es'><meta charset='utf-8'><title>Boletín tributario {fecha}</title>"
            f"<body style='font-family:system-ui;max-width:900px;margin:2rem auto'>"
            f"<h1>Boletín tributario — {fecha}</h1>{sec}</body></html>")

def send_email(to, subject, body_html):
    m = MIMEMultipart("alternative"); m["Subject"] = subject; m["To"] = to
    m["From"] = os.environ["SMTP_USER"]; m.attach(MIMEText(body_html, "html", "utf-8"))
    with smtplib.SMTP(os.environ["SMTP_HOST"], int(os.environ.get("SMTP_PORT", 587))) as s:
        s.starttls(); s.login(os.environ["SMTP_USER"], os.environ["SMTP_PASS"])
        s.sendmail(m["From"], [to], m.as_string())

def send_resend(to, subject, body_html):
    """Envía por la API de Resend. La clave real la inyecta el proxy del entorno (RESEND_API_KEY puede ser ficticia)."""
    payload = {"from": os.environ.get("RESEND_FROM", "Boletin Tributario <onboarding@resend.dev>"),
               "to": [to], "subject": subject, "html": body_html}
    r = urllib.request.Request("https://api.resend.com/emails", data=json.dumps(payload).encode(),
        headers={"Authorization": "Bearer " + os.environ.get("RESEND_API_KEY", "dummy"),
                 "Content-Type": "application/json", "User-Agent": "boletin-tributario/1.0"})
    with urllib.request.urlopen(r, timeout=30) as f:
        print("Resend:", f.status, f.read().decode()[:200])

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fecha", default="hoy"); ap.add_argument("--dias", type=int, default=2)
    ap.add_argument("--email"); ap.add_argument("--dias-normas", type=int, default=1); ap.add_argument("--sin-normas", action="store_true"); ap.add_argument("--resend-to"); a = ap.parse_args()
    if a.fecha == "hoy": hoy = dt.date.today()
    elif a.fecha == "ayer": hoy = dt.date.today() - dt.timedelta(days=1)
    else: hoy = dt.date.fromisoformat(a.fecha)
    desde = (hoy - dt.timedelta(days=a.dias - 1)).isoformat()
    kws = keywords()
    seen = set(json.load(open(STATE))) if os.path.exists(STATE) else set()
    nuevos = [p for p in fetch_proyectos(desde, hoy.isoformat())
              if es_tributario(p, kws) and p["numero"] not in seen]
    os.makedirs(OUT, exist_ok=True); os.makedirs(os.path.dirname(STATE), exist_ok=True)
    normas, aviso = None, ""
    if not a.sin_normas:
        try:
            kn = [l.strip().lower() for l in open(os.path.join(HERE, "keywords_normas.txt"), encoding="utf-8") if l.strip()]
            h = dt.date.today()
            normas = [n for n in fetch_normas(h - dt.timedelta(days=a.dias_normas - 1), h) if es_norma_tributaria(n, kn)]
        except Exception as e:
            aviso = f"No se pudo consultar El Peruano: {e}"
    page = render(nuevos, hoy.isoformat(), normas, aviso)
    open(os.path.join(OUT, f"boletin-{hoy}.html"), "w", encoding="utf-8").write(page)
    json.dump({"proyectos": nuevos, "normas": normas or []}, open(os.path.join(OUT, "boletin.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    asunto = f"Boletín tributario {dt.date.today()}: {len(nuevos)} proyectos, {len(normas) if normas is not None else '?'} normas"
    if a.resend_to: send_resend(a.resend_to, asunto, page)
    if a.email: send_email(a.email, asunto, page)
    json.dump(sorted(seen | {p["numero"] for p in nuevos}), open(STATE, "w"))
    print(f"{len(nuevos)} proyectos, {len(normas) if normas is not None else 0} normas -> {OUT}"); aviso and print(aviso)

if __name__ == "__main__":
    main()
