#!/usr/bin/env python3
"""Gera uma página própria para cada imóvel de data/imoveis.json em /imovel/<codigo>/index.html
e reescreve o sitemap.xml. Roda sozinho no GitHub Actions a cada alteração no painel
(.github/workflows/gerar-paginas.yml). Também pode ser rodado à mão: python3 tools/gerar_paginas.py
"""
import json, os, re, html, unicodedata, shutil
from datetime import date

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOMINIO = "https://www.ginobolognesi.com.br"
EMPRESA = "Gino Bolognesi Participações"
WHATS_GERAL = "5519981772300"
WHATS_APTO = "5519998638055"
AW = "AW-18378332021"
GA4 = "G-XQWJRZH1X0"
CONV_WHATSAPP = "AW-18378332021/rpleCOKdp7cdEPWuvLtE"

TIPO = {"apartamento": "Apartamento", "casa": "Casa", "terreno": "Terreno / Lote", "industrial": "Área comercial / industrial"}


def slug(s):
    s = unicodedata.normalize("NFD", str(s or "")).encode("ascii", "ignore").decode()
    s = re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")
    return s or "imovel"


def brl(v):
    try:
        v = float(v)
    except (TypeError, ValueError):
        return ""
    if v <= 0:
        return ""
    return "R$ " + f"{v:,.0f}".replace(",", ".")


def finalidade(im):
    f = im.get("finalidade")
    return f if f in ("locacao", "ambos") else "venda"


def preco_txt(im):
    f = finalidade(im)
    v = brl(im.get("preco"))
    a = brl(im.get("precoLocacao"))
    a = a + "/mês" if a else ""
    if f == "locacao":
        return a or "Sob consulta"
    if f == "ambos":
        return (v + " · ou " + a) if (v and a) else (v or a or "Sob consulta")
    return v or "Sob consulta"


def esc(s):
    return html.escape(str(s or ""), quote=True)


def num(v):
    try:
        return float(v) or 0
    except (TypeError, ValueError):
        return 0


def fmt_num(v):
    v = num(v)
    return f"{v:,.0f}".replace(",", ".") if v else ""


def specs(im):
    out = []
    if im.get("tipo") in ("terreno", "industrial"):
        if num(im.get("area")): out.append((fmt_num(im["area"]), "m² de área"))
        if num(im.get("areaConstruida")): out.append((fmt_num(im["areaConstruida"]), "m² construídos"))
        if num(im.get("vagas")): out.append((fmt_num(im["vagas"]), "vagas/docas"))
    else:
        if num(im.get("quartos")): out.append((fmt_num(im["quartos"]), "dormitórios"))
        if num(im.get("suites")): out.append((fmt_num(im["suites"]), "suítes"))
        if num(im.get("banheiros")): out.append((fmt_num(im["banheiros"]), "banheiros"))
        if num(im.get("vagas")): out.append((fmt_num(im["vagas"]), "vagas"))
        if num(im.get("area")): out.append((fmt_num(im["area"]), "m² área" if im.get("tipo") == "apartamento" else "m² terreno"))
        if num(im.get("areaConstruida")): out.append((fmt_num(im["areaConstruida"]), "m² construídos"))
    return out


def abs_url(u):
    u = str(u or "")
    if u.startswith("http"):
        return u
    return DOMINIO + ("" if u.startswith("/") else "/") + u


CSS = """
:root{--navy:#102A47;--blue:#1D4980;--gold:#D1BE2A;--ink:#132436;--muted:#57687C;--line:#E1E6EF;--paper:#F4F6FA}
*{box-sizing:border-box}body{margin:0;font-family:Manrope,system-ui,sans-serif;color:var(--ink);background:#fff;line-height:1.55}
a{color:var(--blue)}h1,h2{font-family:Fraunces,Georgia,serif;font-weight:500;line-height:1.15;margin:0;color:var(--navy)}
.top{display:flex;align-items:center;justify-content:space-between;gap:12px;padding:12px 16px;border-bottom:1px solid var(--line)}
.top a.logo{font-family:Fraunces,Georgia,serif;font-size:1.1rem;color:var(--navy);text-decoration:none;font-weight:600}
.wrap{max-width:1040px;margin:0 auto;padding:16px}
.gal{display:grid;grid-template-columns:repeat(auto-fill,minmax(220px,1fr));gap:8px;margin:12px 0 20px}
.gal img{width:100%;height:auto;aspect-ratio:4/3;object-fit:cover;border-radius:10px;background:var(--paper)}
.gal img:first-child{grid-column:1/-1;aspect-ratio:16/9}
.code{font-size:.8rem;letter-spacing:.06em;text-transform:uppercase;color:var(--muted)}
.price{font-size:1.6rem;font-weight:700;color:var(--blue);margin:6px 0 10px}
.specs{display:flex;flex-wrap:wrap;gap:10px;margin:16px 0}
.specs div{background:var(--paper);border-radius:10px;padding:10px 14px;min-width:96px}
.specs .v{font-weight:700;font-size:1.1rem}.specs .k{font-size:.8rem;color:var(--muted)}
.desc{font-size:1.05rem;white-space:pre-line}
ul.car{columns:2;gap:24px;padding-left:20px}@media(max-width:600px){ul.car{columns:1}}
.btn{display:inline-block;padding:14px 22px;border-radius:999px;font-weight:700;text-decoration:none;font-size:1rem}
.btn-wa{background:#25D366;color:#fff}.btn-ghost{border:1.5px solid var(--line);color:var(--navy)}
.cta{display:flex;gap:12px;flex-wrap:wrap;margin:24px 0}
.fab{position:fixed;right:16px;bottom:16px;z-index:9;box-shadow:0 10px 30px rgba(0,0,0,.2)}
footer{border-top:1px solid var(--line);padding:24px 16px;color:var(--muted);font-size:.9rem;text-align:center;margin-top:40px}
"""


def pagina(im, todos):
    s = slug(im.get("codigo"))
    url = f"{DOMINIO}/imovel/{s}/"
    tipo = TIPO.get(im.get("tipo"), "Imóvel")
    fin = finalidade(im)
    fin_txt = {"venda": "à venda", "locacao": "para alugar", "ambos": "à venda ou para alugar"}[fin]
    titulo = f"{esc(im.get('titulo'))} — {tipo} {fin_txt} em {esc(im.get('bairro'))}, Araras-SP"
    desc_meta = esc((im.get("descricao") or "")[:155])
    fotos = [abs_url(f) for f in (im.get("fotos") or []) if f]
    whats = WHATS_APTO if im.get("tipo") == "apartamento" else WHATS_GERAL
    msg = f"Olá! Tenho interesse no imóvel {im.get('codigo')} — {im.get('titulo')} ({preco_txt(im)}). Podemos agendar uma visita?"
    from urllib.parse import quote
    wa = f"https://wa.me/{whats}?text={quote(msg)}"
    gal = "".join(
        f'<img src="{esc(f)}" alt="{esc(im.get("titulo"))} — foto {i+1}" {"fetchpriority=high" if i == 0 else "loading=lazy"} width="800" height="600">'
        for i, f in enumerate(fotos)
    )
    sp = "".join(f'<div><div class="v">{esc(v)}</div><div class="k">{esc(k)}</div></div>' for v, k in specs(im))
    car = im.get("caracteristicas") or []
    car_html = ("<h2 style='font-size:1.3rem;margin-top:20px'>Características</h2><ul class='car'>" + "".join(f"<li>{esc(c)}</li>" for c in car) + "</ul>") if car else ""
    pr = im.get("precoLocacao") if fin == "locacao" else im.get("preco")
    ld = {
        "@context": "https://schema.org",
        "@type": "RealEstateListing",
        "name": im.get("titulo"),
        "identifier": im.get("codigo"),
        "url": url,
        "description": im.get("descricao"),
        "datePosted": date.today().isoformat(),
        "image": fotos[:10],
        "contentLocation": {"@type": "Place", "name": f"{im.get('bairro')}, Araras-SP",
                            "address": {"@type": "PostalAddress", "addressLocality": "Araras", "addressRegion": "SP", "addressCountry": "BR"}},
        "provider": {"@type": "RealEstateAgent", "name": EMPRESA, "url": DOMINIO, "telephone": "+" + WHATS_GERAL},
    }
    if num(pr):
        ld["offers"] = {"@type": "Offer", "price": num(pr), "priceCurrency": "BRL", "availability": "https://schema.org/InStock",
                        "businessFunction": "http://purl.org/goodrelations/v1#LeaseOut" if fin == "locacao" else "http://purl.org/goodrelations/v1#Sell"}
    outros = [o for o in todos if o is not im][:4]
    outros_html = "".join(
        f'<li><a href="/imovel/{slug(o.get("codigo"))}/">{esc(o.get("titulo"))}</a> <span class="code">· {esc(o.get("bairro"))}</span></li>' for o in outros)
    return f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{titulo}</title>
<meta name="description" content="{desc_meta}">
<link rel="canonical" href="{url}">
<meta property="og:type" content="website"><meta property="og:title" content="{titulo}"><meta property="og:description" content="{desc_meta}">
{f'<meta property="og:image" content="{esc(fotos[0])}">' if fotos else ''}
<meta property="og:url" content="{url}"><meta property="og:locale" content="pt_BR">
<link rel="icon" href="/favicon.ico">
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Fraunces:wght@500;600&family=Manrope:wght@400;600;700&display=swap" rel="stylesheet">
<script async src="https://www.googletagmanager.com/gtag/js?id={AW}"></script>
<script>window.dataLayer=window.dataLayer||[];function gtag(){{dataLayer.push(arguments);}}gtag('js',new Date());gtag('config','{AW}');gtag('config','{GA4}');</script>
<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>
<style>{CSS}</style>
</head>
<body>
<header class="top"><a class="logo" href="/">{EMPRESA}</a><a class="btn btn-ghost" href="/#imoveis" style="padding:10px 16px;font-size:.9rem;white-space:nowrap">Todos os imóveis</a></header>
<main class="wrap">
<span class="code">Cód. {esc(im.get('codigo'))} · {tipo} {fin_txt} · {esc(im.get('bairro'))}, Araras-SP</span>
<h1 style="font-size:clamp(1.6rem,4vw,2.4rem);margin-top:6px">{esc(im.get('titulo'))}</h1>
<div class="price">{esc(preco_txt(im))}</div>
<div class="gal">{gal}</div>
<div class="specs">{sp}</div>
<p class="desc">{esc(im.get('descricao'))}</p>
{car_html}
<div class="cta">
  <a class="btn btn-wa" href="{esc(wa)}" target="_blank" rel="noopener">Tenho interesse · WhatsApp</a>
  <a class="btn btn-ghost" href="/#imoveis">Ver outros imóveis</a>
</div>
<h2 style="font-size:1.2rem;margin-top:28px">Outros imóveis em Araras</h2>
<ul>{outros_html}</ul>
</main>
<a class="btn btn-wa fab" href="{esc(wa)}" target="_blank" rel="noopener">WhatsApp</a>
<footer>{EMPRESA} · Araras-SP · desde 1994 · <a href="/">www.ginobolognesi.com.br</a></footer>
<script>
document.addEventListener('click',function(e){{var a=e.target.closest&&e.target.closest('a[href*="wa.me"]');if(!a||window.__wa)return;window.__wa=1;
try{{gtag('event','conversion',{{'send_to':'{CONV_WHATSAPP}'}});gtag('event','contato_whatsapp',{{pagina:'imovel',codigo:'{esc(im.get("codigo"))}'}});}}catch(x){{}}}},true);
</script>
</body>
</html>
"""


def main():
    with open(os.path.join(RAIZ, "data", "imoveis.json"), encoding="utf-8") as f:
        d = json.load(f)
    lista = d if isinstance(d, list) else next((v for v in d.values() if isinstance(v, list)), [])
    lista = [im for im in lista if im.get("codigo") and im.get("titulo")]
    pasta = os.path.join(RAIZ, "imovel")
    if os.path.isdir(pasta):
        shutil.rmtree(pasta)
    urls = []
    for im in lista:
        s = slug(im.get("codigo"))
        dest = os.path.join(pasta, s)
        os.makedirs(dest, exist_ok=True)
        with open(os.path.join(dest, "index.html"), "w", encoding="utf-8") as f:
            f.write(pagina(im, lista))
        urls.append(f"{DOMINIO}/imovel/{s}/")
    hoje = date.today().isoformat()
    sm = ['<?xml version="1.0" encoding="UTF-8"?>',
          '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">',
          f'  <url><loc>{DOMINIO}/</loc><lastmod>{hoje}</lastmod><changefreq>daily</changefreq><priority>1.0</priority></url>']
    for u in urls:
        sm.append(f'  <url><loc>{u}</loc><lastmod>{hoje}</lastmod><changefreq>weekly</changefreq><priority>0.8</priority></url>')
    sm.append("</urlset>")
    with open(os.path.join(RAIZ, "sitemap.xml"), "w", encoding="utf-8") as f:
        f.write("\n".join(sm) + "\n")
    print(f"{len(urls)} páginas geradas em /imovel/ e sitemap.xml atualizado")


if __name__ == "__main__":
    main()
