"""Gera store/catalogo.json para a Inovare Store a partir das bases publicas do SuperPSX.

Uso: python -I gerar_catalogo.py <arquivo_saida.json>
Agrupa jogo + updates + DLCs pelo nome, um item por jogo, com links rotulados.
"""
import json, re, sys, urllib.request, datetime, unicodedata

SRC = "https://raw.githubusercontent.com/tutw/SuperPSX-PS4/main/"
FILES = ["games.json", "akirabox.json", "1fichier.json", "other_servers.json", "updates.json", "DLC.json"]
COVER_PREFIX = "https://www.superpsx.com/wp-content/uploads/"

SERVERS = [
    ("1fichier", "1Fichier"), ("akirabox", "AkiraBox"), ("vikingfile", "VikingFile"),
    ("mediafire", "MediaFire"), ("mega.nz", "Mega"), ("buzzheavier", "BuzzHeavier"),
    ("rootz", "Rootz"), ("datanodes", "DataNodes"), ("pixeldrain", "PixelDrain"),
    ("ranoz", "Ranoz"), ("fastupload", "FastUpload"), ("1cloudfile", "1CloudFile"),
    ("ouo.io", "Link protegido"), ("keeplinks", "Link protegido"), ("filecrypt", "Link protegido"),
    ("bit.ly", "Link protegido"), ("anotepad", "Link protegido"),
]
MONTHS = {m: i for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}


def server_of(url):
    u = url.lower()
    for key, name in SERVERS:
        if key in u:
            return name
    host = re.sub(r"^https?://(www\.)?", "", u).split("/")[0]
    return host.split(".")[0].capitalize() or "Link"


def fw_min(*texts):
    nums = []
    for t in texts:
        nums += [float(x) for x in re.findall(r"\b(\d{1,2}\.\d{2})\b", str(t or ""))]
    nums = [n for n in nums if 4.0 <= n <= 13.5 or n in (14.0, 14.02)]
    return min(nums) if nums else 0


def parse_date(s):
    s = str(s or "").lower().replace(",", " ")
    s = re.sub(r"(\d)(st|nd|rd|th)\b", r"\1", s)
    year = re.search(r"\b(19|20)\d{2}\b", s)
    if not year:
        return ""
    y = int(year.group(0))
    mon = 0
    for word in re.findall(r"[a-z]+", s):
        if word[:3] in MONTHS:
            mon = MONTHS[word[:3]]
            break
    day = 1
    for d in re.findall(r"\b(\d{1,2})\b", s):
        if 1 <= int(d) <= 31:
            day = int(d)
            break
    try:
        return datetime.date(y, mon or 1, day).isoformat()
    except ValueError:
        return "%04d-%02d-01" % (y, mon or 1)


def clean_label(desc, typ):
    t = str(desc or "").replace("\xa0", " ").replace("⇛", "").strip()
    t = re.sub(r"\s+", " ", t)
    t = re.sub(r"^Game\b", "Jogo", t)
    t = re.sub(r"^(ALL DLCs?|DLCs)\b", "Todos os DLCs", t, flags=re.I)
    if not t:
        t = {"game": "Jogo", "update": "Update", "dlc": "DLC"}.get(typ, "Download")
    return t


def norm_key(name):
    n = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", " ", n).strip()


def main(out):
    games = {}
    seen = set()
    total = 0
    for f in FILES:
        try:
            raw = json.loads(urllib.request.urlopen(SRC + f, timeout=60).read().decode("utf-8"))
        except Exception as e:  # uma base fora do ar nao derruba o resto
            print("AVISO: falhou", f, e)
            continue
        data = raw.get("DATA", raw) if isinstance(raw, dict) else {}
        for url, e in data.items():
            if not isinstance(e, dict) or not e.get("name") or url in seen:
                continue
            seen.add(url)
            total += 1
            typ = (e.get("type") or "game").lower()
            if typ not in ("game", "update", "dlc"):
                typ = "game"
            key = norm_key(e["name"])
            g = games.get(key)
            if g is None:
                g = games[key] = {"n": e["name"].strip(), "c": "", "r": [], "d": "", "u": "", "k": []}
            cover = e.get("cover_url") or ""
            if cover and (not g["c"] or typ == "game"):
                g["c"] = cover[len(COVER_PREFIX):] if cover.startswith(COVER_PREFIX) else cover
            reg = e.get("region") or ""
            if reg and reg not in g["r"]:
                g["r"].append(reg)
            if e.get("cusa") and not g["u"]:
                g["u"] = e["cusa"]
            d = parse_date(e.get("release"))
            if d and (typ == "game" or not g["d"]):
                g["d"] = d
            fw = fw_min(e.get("min_fw"), e.get("key_description"))
            # link: [tipo, rotulo, url, tamanho, servidor, fw, regiao]
            g["k"].append([typ[0], clean_label(e.get("key_description"), typ), url,
                           e.get("size") or "", server_of(url), fw, reg])
    out_list = []
    for g in games.values():
        order = {"g": 0, "u": 1, "d": 2}
        g["k"].sort(key=lambda l: (order[l[0]], l[1], l[4]))
        game_fws = [l[5] for l in g["k"] if l[0] == "g" and l[5]]
        g["f"] = min(game_fws) if game_fws else 0
        g["t"] = "".join(sorted({l[0] for l in g["k"]}, key=lambda c: order[c]))  # ex. "gud"
        g["s"] = next((l[3] for l in g["k"] if l[0] == "g" and l[3]), g["k"][0][3])
        g["r"] = "/".join(g["r"])
        out_list.append(g)
    out_list.sort(key=lambda g: g["n"].lower())
    cat = {"v": 2, "gerado": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
           "capa": COVER_PREFIX, "links": total, "jogos": out_list}
    txt = json.dumps(cat, ensure_ascii=False, separators=(",", ":"))
    if len(out_list) < 500:
        print("ERRO: so", len(out_list), "jogos; nao sobrescrevo o catalogo")
        sys.exit(2)
    with open(out, "w", encoding="utf-8") as fh:
        fh.write(txt)
    print("OK jogos=%d links=%d bytes=%d" % (len(out_list), total, len(txt.encode("utf-8"))))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main(sys.argv[1] if len(sys.argv) > 1 else "catalogo.json")
