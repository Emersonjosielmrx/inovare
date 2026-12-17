"""Le as paginas de download (dll-*) do SuperPSX pela API WordPress publica.

Uso: python -I extrair_downloads.py <saida.json>
Cada pagina tem 1+ versoes (CUSA + regiao); cada versao tem arquivos (Jogo, Update, DLC...) com links,
idiomas de voz e de tela, senha e observacoes. Guardamos so paginas de PS4 (slug com "ps4").
1 requisicao de 100 paginas a cada ~3 s (~35 requisicoes no total).
"""
import html, json, os, re, sys, time, urllib.request

API = "https://www.superpsx.com/wp-json/wp/v2/pages?search=dll&per_page=100&page=%d&_fields=id,slug,modified,content"
UA = {"User-Agent": "Mozilla/5.0 (compatible; catalog-reader)"}


def get(url, tries=4):
    for i in range(tries):
        try:
            r = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=180)
            return r.read().decode("utf-8"), dict(r.headers)
        except Exception as e:
            print("  tentativa", i + 1, "falhou:", e, flush=True)
            time.sleep(15 * (i + 1))
    raise RuntimeError("desisti de " + url)


def txt(s):
    s = re.sub(r"<[^>]+>", " ", s or "")
    return re.sub(r"\s+", " ", html.unescape(s).replace("⇛", "")).strip()


def parse(content):
    versions, cur = [], None
    for row in re.findall(r"<tr[^>]*>(.*?)</tr>", content, re.S):
        cells = re.findall(r"<td[^>]*>(.*?)</td>", row, re.S)
        if len(cells) < 2:
            continue
        key, val = txt(cells[0]), cells[1]
        kl = key.lower()
        if kl.startswith("version"):
            cur = {"v": txt(val), "f": [], "voz": "", "tela": "", "senha": "", "obs": ""}
            versions.append(cur)
            continue
        if cur is None:
            cur = {"v": "", "f": [], "voz": "", "tela": "", "senha": "", "obs": ""}
            versions.append(cur)
        if kl.startswith("voice") or kl.startswith("audio"):
            cur["voz"] = txt(val)
        elif kl.startswith("screen") or kl.startswith("subtitle") or kl.startswith("text"):
            cur["tela"] = txt(val)
        elif kl.startswith("password"):
            cur["senha"] = txt(val)
        elif kl.startswith("note"):
            cur["obs"] = txt(val)[:400]
        else:
            links = [(txt(n), html.unescape(u)) for u, n in re.findall(r'<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', val, re.S)]
            links = [(n, u) for n, u in links if "superpsx.com/spxguide" not in u and "ibb.co" not in u]
            if links:
                cur["f"].append({"t": key, "l": links})
    return [v for v in versions if v["f"]]


def main(out):
    pages, page, res = 1, 1, {}
    while page <= pages:
        body, hdr = get(API % page)
        pages = int(hdr.get("X-WP-TotalPages") or hdr.get("x-wp-totalpages") or 1)
        n = 0
        for p in json.loads(body):
            slug = p["slug"]
            if not slug.startswith("dll-") or "ps4" not in slug:
                continue
            vers = parse(p["content"]["rendered"])
            if vers:
                res[slug] = {"mod": p["modified"][:10], "vers": vers}
                n += 1
        print("pagina %d/%d ps4=%d total=%d" % (page, pages, n, len(res)), flush=True)
        page += 1
        time.sleep(3)
    with open(out + ".tmp", "w", encoding="utf-8") as fh:
        json.dump(res, fh, ensure_ascii=False)
    os.replace(out + ".tmp", out)
    print("OK", len(res), "paginas de download PS4")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main(sys.argv[1] if len(sys.argv) > 1 else "downloads.json")
