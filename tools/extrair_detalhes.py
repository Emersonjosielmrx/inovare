"""Le os posts de PS4 do SuperPSX (API WordPress publica) e salva detalhes por jogo.

Uso: python -I extrair_detalhes.py <saida.json>
Baixa devagar (1 pagina de 100 posts a cada ~2 s). Retoma de onde parou se a saida ja existir.
Por jogo guarda: titulo, genero, modo, trailer (id YouTube), descricao curta, data do post, link, imagens.
"""
import json, re, sys, time, html, os, urllib.request

API = "https://www.superpsx.com/wp-json/wp/v2/posts"
CATS = "46,3671,3690"  # PS4 Games, PS2 Ported PS4 Games, PS4 Ported PC
ORIGEM = {3671: "ps2", 3690: "pc"}  # o resto e PS4 nativo
UA = {"User-Agent": "Mozilla/5.0 (compatible; catalog-reader)"}


def get(url, tries=4):
    for i in range(tries):
        try:
            r = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=90)
            return r.read().decode("utf-8"), dict(r.headers)
        except Exception as e:
            print("  tentativa", i + 1, "falhou:", e)
            time.sleep(10 * (i + 1))
    raise RuntimeError("desisti de " + url)


def text(s):
    s = re.sub(r"<[^>]+>", " ", s or "")
    return re.sub(r"\s+", " ", html.unescape(s)).strip()


def field(content, name):
    m = re.search(r"<td>\s*(?:<strong>)+\s*" + name + r"\s*(?:</strong>)+\s*</td>\s*<td>(.*?)</td>", content, re.I | re.S)
    return text(m.group(1)) if m else ""


def parse(p):
    c = p["content"]["rendered"]
    title = text(p["title"]["rendered"])
    yt = re.search(r"youtube(?:-nocookie)?\.com/embed/([A-Za-z0-9_-]{11})", c)
    paras = [text(x) for x in re.findall(r"<p[^>]*>(.*?)</p>", c, re.S)]
    paras = [x for x in paras if len(x) > 60 and "Discord" not in x]
    desc = paras[0] if paras else ""
    desc = re.split(r"(?<=\.)\s+[^.]*\b(?:available for download|can be (?:seamlessly )?installed|exploited)\b", desc)[0]
    dll = re.search(r"superpsx\.com/(dll-[a-z0-9-]+)", c, re.I)
    if not dll:  # posts antigos (ex.: PS2 ports) usam link direto em vez da pagina dll
        dll = None
    imgs = re.findall(r'src="(https://www\.superpsx\.com/wp-content/uploads/[^"]+?\.(?:webp|jpe?g|png))"', c)
    imgs = [i for i in dict.fromkeys(imgs) if "Download-button" not in i and "button" not in i.lower()]
    return {
        "id": p["id"], "t": title, "link": p["link"], "data": p["date"][:10],
        "orig": next((ORIGEM[c] for c in p.get("categories", []) if c in ORIGEM), "ps4"),
        "gen": field(c, "Genre"), "modo": field(c, "Mode"),
        "ver": field(c, "Version") + " " + " ".join(dict.fromkeys(re.findall(r"CUSA\s?-?\d{5}", text(c)))),
        "dll": dll.group(1).lower().rstrip("/") if dll else "",
        "diretos": [html.unescape(u) for u in re.findall(r'href="(https?://(?!(?:www\.)?superpsx)[^"]+)"', c)
                    if not re.search(r"discord|youtube|facebook|twitter|ibb\.co|reddit|t\.me", u)][:8],
        "campos": {k: text(v) for k, v in re.findall(r"<td>\s*(?:<strong>)*\s*([A-Za-z ]{2,20}?)\s*(?:</strong>)*\s*</td>\s*<td>(.*?)</td>", c, re.S)},
        "yt": yt.group(1) if yt else "", "desc": desc[:600], "imgs": imgs[:6],
    }


def main(out):
    done = {}
    if os.path.exists(out):
        done = {str(x["id"]): x for x in json.load(open(out, encoding="utf-8"))}
        print("ja tinha", len(done))
    page, pages = 1, 1
    while page <= pages:
        url = "%s?categories=%s&per_page=100&page=%d&_fields=id,title,link,date,content,categories" % (API, CATS, page)
        body, hdr = get(url)
        pages = int(hdr.get("X-WP-TotalPages") or hdr.get("x-wp-totalpages") or 1)
        novos = 0
        for p in json.loads(body):
            if str(p["id"]) not in done:
                done[str(p["id"])] = parse(p)
                novos += 1
        print("pagina %d/%d novos=%d total=%d" % (page, pages, novos, len(done)), flush=True)
        with open(out + ".tmp", "w", encoding="utf-8") as fh:
            json.dump(list(done.values()), fh, ensure_ascii=False)
        os.replace(out + ".tmp", out)
        if novos == 0 and page > 1 and os.path.getsize(out) > 0 and "--tudo" not in sys.argv:
            print("pagina sem novidades; parei (use --tudo para varrer tudo)")
            break
        page += 1
        time.sleep(2)
    print("OK", len(done), "jogos com detalhes")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main(sys.argv[1] if len(sys.argv) > 1 else "detalhes.json")
