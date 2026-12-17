"""Gera o banco da Inovare Store (store/catalogo.json + store/descricoes.json).

Uso:
  python -I extrair_detalhes.py  detalhes.json   # posts de jogo: genero, modo, trailer, descricao, origem PS4/PS2/PC
  python -I extrair_downloads.py downloads.json  # paginas de download: versoes (CUSA/regiao), links, voz, tela, senha
  python -I gerar_catalogo.py store/catalogo.json detalhes.json downloads.json

Fonte principal: paginas de download do SuperPSX (atualizadas). Jogos sem pagina de download caem para
a base antiga do GitHub tutw/SuperPSX-PS4 (parada desde 24/01/2026, muitos links mortos) marcados como "antigo".

Banco (chaves curtas para ficar leve no navegador do PS4):
 jogo: n=nome i=id c=capa d=lancamento p=atualizado gen=[categorias] mp=multiplayer yt=trailer ds=tem descricao
       o=origem (ps4|ps2|pc) pt=marcas de portugues (d=dublado BR, l=legenda/menu BR, t=portugues PT, p=patch BR)
       f=menor firmware do jogo, t=tipos (g/u/d), s=tamanho, r=regioes, u=CUSA principal, fx=fonte antiga
       V=[versoes]
 versao: c=CUSA r=regiao a=idiomas de voz l=idiomas de tela/legenda pw=senha ob=observacao por=autor
         k=[arquivos]
 arquivo: [tipo g/u/d/x, rotulo, fw, [[servidor, url, formato]]]   formato: pkg|rar|zip|?
"""
import datetime, json, os, re, sys, unicodedata, urllib.request

OLD = "https://raw.githubusercontent.com/tutw/SuperPSX-PS4/main/"
OLD_FILES = ["games.json", "akirabox.json", "1fichier.json", "other_servers.json"]
COVER_PREFIX = "https://www.superpsx.com/wp-content/uploads/"

HOSTS = [("1fichier", "1Fichier"), ("onefile", "1Fichier"), ("akirabox", "AkiraBox"), ("akr", "AkiraBox"),
         ("vikingfile", "VikingFile"), ("viki", "VikingFile"), ("mocha", "Mocha"), ("filekeeper", "FileKeeper"),
         ("filek", "FileKeeper"), ("mediafire", "MediaFire"), ("mediaf", "MediaFire"), ("mega", "Mega"),
         ("pixeldrain", "PixelDrain"), ("pixeld", "PixelDrain"), ("zippy", "Zippy"), ("dood", "Dood"),
         ("buzzheavier", "BuzzHeavier"), ("rootz", "Rootz"), ("datanodes", "DataNodes"), ("datan", "DataNodes"),
         ("ranoz", "Ranoz"), ("rnz", "Ranoz"), ("link-vault", "Link protegido"), ("ouo.io", "Link protegido"),
         ("keeplinks", "Link protegido"), ("filecrypt", "Link protegido"), ("bit.ly", "Link protegido")]

GENRES = [
    ("Terror", r"horror|terror|zombie"), ("Luta", r"fight|beat.?em|brawl|wrestl|boxing"),
    ("Tiro", r"shoot|fps|first.person"), ("Corrida", r"racing|driving|kart"),
    ("Esporte", r"sport|football|soccer|basket|golf|tennis|skate|hockey|baseball"),
    ("RPG", r"rpg|role.?playing|souls"), ("Estratégia", r"strateg|tactic|rts|turn.based"),
    ("Simulação", r"simulat|farming|management|tycoon|builder|sandbox"),
    ("Plataforma", r"platform|metroidvania"), ("Puzzle", r"puzzle|logic"), ("Furtivo", r"stealth"),
    ("Música", r"music|rhythm|danc"), ("Arcade", r"arcade|shmup|retro|pinball"),
    ("Família", r"family|kids|party|casual"), ("Aventura", r"adventure|visual novel|point.and.click|narrative"),
    ("Ação", r"action|hack.and.slash|open.world"), ("Indie", r"indie"),
]
LANG = [("pt-br", r"portugu\w*\s*\(?\s*(brazil|br\b|brasil)|brazilian"), ("pt", r"portugu\w*\s*\(?\s*portugal|(?<!brazilian )portugu\w*\b(?!\s*\(?\s*(br|bra))"),
        ("en", r"english|ingl"), ("es", r"spanish|espa|latin"), ("fr", r"french|fran"), ("de", r"german|deutsch"),
        ("it", r"italian"), ("ja", r"japanese"), ("ru", r"russian"), ("zh", r"chinese"), ("ko", r"korean"),
        ("pl", r"polish"), ("nl", r"dutch"), ("ar", r"arabic"), ("tr", r"turkish")]
MONTHS = {m: i for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}


def norm_key(name):
    n = unicodedata.normalize("NFKD", name or "").encode("ascii", "ignore").decode().lower()
    n = re.sub(r"\b(ps4|ps2|pc|ps5)\b.*\b(port(ed)?)\b", "", n)
    n = re.sub(r"\s+(ps4|ps2|pc)\s*$", "", n.strip())
    return re.sub(r"[^a-z0-9]+", " ", n).strip()


def host_name(label, url):
    s = (label + " " + url).lower()
    for k, v in HOSTS:
        if k in s:
            return v
    h = re.sub(r"^https?://(www\.)?", "", url.lower()).split("/")[0]
    return h.split(".")[0].capitalize() or "Link"


def file_format(url, label):
    s = (url + " " + label).lower()
    m = re.search(r"\.(pkg|rar|zip|7z|exfat)\b", s)
    if m:
        return "rar" if m.group(1) in ("rar", "zip", "7z") else m.group(1)
    if "vikingfile" in s:   # amostra 17/12/2026: 4 de 4 eram .pkg direto
        return "pkg"
    if "mediafire" in s:    # amostra: .rar
        return "rar"
    return "?"


def fw_min(*texts):
    nums = []
    for t in texts:
        nums += [float(x) for x in re.findall(r"\b(\d{1,2}\.\d{2})\b", str(t or ""))]
    nums = [n for n in nums if 4.0 <= n <= 14.5]
    return min(nums) if nums else 0


def parse_date(s):
    s = str(s or "").lower().replace(",", " ")
    s = re.sub(r"(\d)(st|nd|rd|th)\b", r"\1", s)
    y = re.search(r"\b(19|20)\d{2}\b", s)
    if not y:
        return ""
    mon = next((MONTHS[w[:3]] for w in re.findall(r"[a-z]+", s) if w[:3] in MONTHS), 1)
    day = next((int(d) for d in re.findall(r"\b(\d{1,2})\b", s) if 1 <= int(d) <= 31), 1)
    try:
        return datetime.date(int(y.group(0)), mon, day).isoformat()
    except ValueError:
        return "%s-%02d-01" % (y.group(0), mon)


def langs(text):
    t = (text or "").lower()
    out = [code for code, rx in LANG if re.search(rx, t)]
    return out


def kind(label):
    l = label.lower()
    if re.search(r"\bdlc|add.?on|season pass|pack\b", l) and "update" not in l:
        return "d"
    if re.search(r"update|patch|\bfix\b|\bv\d", l) and not re.search(r"^game", l):
        return "u"
    if re.search(r"game|jogo|full|install", l):
        return "g"
    return "x"


def clean_label(t):
    t = re.sub(r"\s+", " ", (t or "").replace("\xa0", " ").replace("⇛", "")).strip(" -–")
    t = re.sub(r"^Game\b", "Jogo", t)
    t = re.sub(r"^(ALL DLCs?|All DLCs?|DLCs)\b", "Todos os DLCs", t)
    t = re.sub(r"^Installation\b", "Instalação", t)
    return t or "Download"


def categorias(gen):
    g = (gen or "").lower()
    return [name for name, rx in GENRES if re.search(rx, g)][:3]


def region_of(s):
    m = re.search(r"\b(EUR|USA|US|JPN|JP|ASIA|KOR|UK|BR)\b", s or "")
    r = m.group(1) if m else ""
    return {"US": "USA", "JP": "JPN"}.get(r, r)


def from_dll(page):
    vers = []
    for v in page["vers"]:
        cusa = re.search(r"(CUSA|PLAS|PCAS|PLJS|PLJM|PCJS)\d{5}", v["v"] or "")
        by = re.search(r"\bby\s+(.+)$", v["v"] or "")
        files = []
        for f in v["f"]:
            label = clean_label(f["t"])
            links = []
            for name, url in f["l"]:
                if "superpsx.com/go/" in url:
                    continue
                links.append([host_name(name, url), url, file_format(url, name)])
            if links:
                files.append([kind(f["t"]), label, fw_min(f["t"]), links])
        if not files:
            continue
        x = {"c": cusa.group(0) if cusa else "", "r": region_of(v["v"]), "k": files}
        a, l = langs(v["voz"]), langs(v["tela"])
        if a: x["a"] = a
        if l: x["l"] = l
        if v.get("senha"): x["pw"] = v["senha"]
        if v.get("obs"): x["ob"] = v["obs"]
        if by: x["por"] = by.group(1).strip()[:40]
        vers.append(x)
    return vers


def old_base():
    """Base antiga (GitHub tutw). Agrupa por nome e devolve versoes no mesmo formato."""
    games = {}
    for f in OLD_FILES:
        try:
            raw = json.loads(urllib.request.urlopen(OLD + f, timeout=90).read().decode("utf-8"))
        except Exception as e:
            print("AVISO: base antiga falhou", f, e)
            continue
        for url, e in (raw.get("DATA", raw) or {}).items():
            if not isinstance(e, dict) or not e.get("name"):
                continue
            key = norm_key(e["name"])
            g = games.setdefault(key, {"n": e["name"].strip(), "c": "", "d": "", "vers": {}})
            typ = (e.get("type") or "game").lower()[0]
            cov = e.get("cover_url") or ""
            if cov and (not g["c"] or typ == "g"):
                g["c"] = cov
            d = parse_date(e.get("release"))
            if d and (typ == "g" or not g["d"]):
                g["d"] = d
            reg = e.get("region") or ""
            v = g["vers"].setdefault(reg, {"c": e.get("cusa") or "", "r": reg, "k": {}})
            label = clean_label(e.get("key_description"))
            fw = fw_min(e.get("min_fw"), e.get("key_description"))
            k = v["k"].setdefault((typ, label), [typ if typ in "gud" else "x", label, fw, [], e.get("size") or ""])
            if not any(l[1] == url for l in k[3]):
                k[3].append([host_name(e.get("download_text") or "", url), url, file_format(url, "")])
    out = {}
    for key, g in games.items():
        vers = []
        for v in g["vers"].values():
            files = [[k[0], k[1], k[2], k[3]] for k in v["k"].values()]
            vers.append({"c": v["c"], "r": v["r"], "k": files})
        sizes = {}
        for v in g["vers"].values():
            for k in v["k"].values():
                if k[0] == "g" and k[4]:
                    sizes.setdefault("s", k[4])
        out[key] = {"n": g["n"], "c": g["c"], "d": g["d"], "V": vers, "s": sizes.get("s", "")}
    return out


def size_from(det):
    s = (det.get("campos") or {}).get("Size") or ""
    return s.strip()


def main(out, det_path, dl_path):
    det = json.load(open(det_path, encoding="utf-8")) if det_path and os.path.exists(det_path) else []
    dl = json.load(open(dl_path, encoding="utf-8")) if dl_path and os.path.exists(dl_path) else {}
    old = old_base()
    games, descs, used_dll, used_old = {}, {}, set(), set()

    for x in det:
        title = re.sub(r"\s*PS2-PS4 Ported\s*$|\s+PS4\s*$|\s+PC\s*(to|on)?\s*PS4.*$", "", x["t"], flags=re.I).strip()
        key = norm_key(title)
        if not key or key in games:
            continue
        g = {"n": title, "i": key.replace(" ", "-")}
        img = next((i for i in x.get("imgs", []) if "-ps4" in i.lower() or "pkg" in i.lower()), (x.get("imgs") or [""])[0])
        o = old.get(key)
        g["c"] = (o or {}).get("c") or img
        g["d"] = parse_date((x.get("campos") or {}).get("Release Date")) or (o or {}).get("d", "")
        g["p"] = x.get("data", "")
        if x.get("orig") in ("ps2", "pc"):
            g["o"] = x["orig"]
        gen = categorias(x.get("gen"))
        if gen: g["gen"] = gen
        if re.search(r"multi|co.?op|online|split|local", (x.get("modo") or ""), re.I):
            g["mp"] = 1
        if x.get("yt"): g["yt"] = x["yt"]
        if x.get("desc"):
            descs[g["i"]] = x["desc"]
            g["ds"] = 1
        vers = []
        if x.get("dll") and x["dll"] in dl:
            vers = from_dll(dl[x["dll"]])
            used_dll.add(x["dll"])
            g["p"] = max(g["p"], dl[x["dll"]].get("mod", ""))
        elif x.get("diretos"):  # PS2 ports e posts antigos: link direto no proprio post
            campos = x.get("campos") or {}
            cusa = campos.get("ID") or ""
            links = [[host_name("", u), u, file_format(u, "")] for u in x["diretos"]]
            vers = [{"c": cusa if cusa.startswith("CUSA") else "", "r": region_of(campos.get("Region") or ""),
                     "k": [["g", "Jogo", fw_min(campos.get("Firmware")), links]]}]
        if not vers and o:
            vers = o["V"]
            g["fx"] = 1
            used_old.add(key)
        if not vers:
            continue
        g["V"] = vers
        g["s"] = size_from(x) or (o or {}).get("s", "")
        games[key] = g

    # jogos que so existem na base antiga
    for key, o in old.items():
        if key in games:
            continue
        games[key] = {"n": o["n"], "i": key.replace(" ", "-"), "c": o["c"], "d": o["d"], "V": o["V"], "s": o["s"], "fx": 1}

    for g in games.values():
        if g.get("c", "").startswith(COVER_PREFIX):
            g["c"] = g["c"][len(COVER_PREFIX):]
        kinds, fws, regs, cusas, flags = set(), [], [], [], set()
        for v in g["V"]:
            if v.get("r") and v["r"] not in regs: regs.append(v["r"])
            if v.get("c"): cusas.append(v["c"])
            for k in v["k"]:
                kinds.add(k[0])
                if k[0] == "g" and k[2]: fws.append(k[2])
                if re.search(r"brazil|pt-?br|portugu", k[1], re.I): flags.add("p")
            if "pt-br" in v.get("a", []): flags.add("d")
            if "pt-br" in v.get("l", []): flags.add("l")
            if "pt" in v.get("a", []) or "pt" in v.get("l", []): flags.add("t")
        g["t"] = "".join(c for c in "gud" if c in kinds) or "g"
        g["f"] = min(fws) if fws else 0
        g["r"] = "/".join(regs)
        if cusas: g["u"] = cusas[0]
        if flags: g["pt"] = "".join(sorted(flags))
        g["pk"] = 1 if any(l[2] == "pkg" for v in g["V"] for k in v["k"] for l in k[3]) else 0
        if not g.get("p"): g.pop("p", None)

    lst = sorted(games.values(), key=lambda g: g["n"].lower())
    if len(lst) < 1000:
        print("ERRO: so", len(lst), "jogos; nao sobrescrevo o catalogo")
        sys.exit(2)
    nlinks = sum(len(k[3]) for g in lst for v in g["V"] for k in v["k"])
    cat = {"v": 3, "gerado": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
           "capa": COVER_PREFIX, "links": nlinks, "jogos": lst}
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(cat, fh, ensure_ascii=False, separators=(",", ":"))
    with open(os.path.join(os.path.dirname(os.path.abspath(out)), "descricoes.json"), "w", encoding="utf-8") as fh:
        json.dump(descs, fh, ensure_ascii=False, separators=(",", ":"))
    c = lambda f: sum(1 for g in lst if f(g))
    print("OK jogos=%d links=%d bytes=%d" % (len(lst), nlinks, os.path.getsize(out)))
    print("fonte nova=%d antiga=%d | ps2=%d pc=%d | dublado BR=%d legenda BR=%d PT-PT=%d patch=%d | com .pkg direto=%d"
          % (c(lambda g: not g.get("fx")), c(lambda g: g.get("fx")), c(lambda g: g.get("o") == "ps2"),
             c(lambda g: g.get("o") == "pc"), c(lambda g: "d" in g.get("pt", "")), c(lambda g: "l" in g.get("pt", "")),
             c(lambda g: "t" in g.get("pt", "")), c(lambda g: "p" in g.get("pt", "")), c(lambda g: g["pk"])))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    a = sys.argv[1:] + [None, None, None]
    main(a[0] or "catalogo.json", a[1], a[2])
