"""AIESEC assistant: live opportunity search (AIESEC GIS GraphQL API) + a fine-tuned model.

The model never memorises opportunities. It learns two skills:
  1. turn a question into search criteria:  SEARCH {"programme": ..., "country": ..., "field": ..., "lang": ...}
  2. present the results it receives (title, place, duration, deadline, link) without inventing anything.
This file runs the search between the two steps, so the answers are always based on live data.

On a server:
  export AIESEC_TOKEN=...            # your EXPA / GIS access token (never commit it)
  export OLLAMA_MODEL=aiesec-assistant
  python3 aiesec_agent.py "Are there any marketing opportunities in Italy?"
"""
import datetime, json, os, re, sys, time, unicodedata, urllib.error, urllib.request

GRAPHQL_URL = "https://gis-api.aiesec.org/graphql"
TOKEN = os.environ.get("AIESEC_TOKEN", "")
POOL_FILE = os.environ.get("AIESEC_POOL_FILE", "")      # offline mode: a JSON file saved from the API
OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://localhost:11434")
OLLAMA_MODEL = os.environ.get("OLLAMA_MODEL", "aiesec-assistant")

# No double quotes and no line breaks: this line also goes into a .env file.
SYSTEM = ("You are the AIESEC assistant. Answer in the language of the question, concisely and accurately. "
          "To look for exchange opportunities, first reply with SEARCH and the search criteria, then answer "
          "only from the results you receive and always give the links. If you do not know something, "
          "say so and refer to aiesec.org.")

# Query that lists opportunities. If the API rejects a field ("Cannot query field ..."), remove that field,
# or replace the whole query with the one aiesec.org sends (browser DevTools > Network > graphql > Payload)
# and adapt variables_for() to its variable names.
QUERY = """
query Opportunities($page: Int, $perPage: Int) {
  allOpportunity(page: $page, per_page: $perPage) {
    paging { total_items }
    data {
      id
      title
      status
      location
      duration
      applications_close_date
      programme { short_name_display }
      home_mc { name }
      home_lc { name }
    }
  }
}"""
PER_PAGE, MAX_PAGES, CACHE_SECONDS, MAX_RESULTS = 100, 10, 900, 5


def variables_for(page):
    return {"page": page, "perPage": PER_PAGE}


PROGRAMMES = {"Global Volunteer": "global-volunteer", "Global Talent": "global-talent", "Global Teacher": "global-teacher"}
PROGRAMME_CODES = {"GV": "Global Volunteer", "GTA": "Global Talent", "GTE": "Global Teacher",
                   "GLOBALVOLUNTEER": "Global Volunteer", "GLOBALTALENT": "Global Talent", "GLOBALTEACHER": "Global Teacher",
                   "7": "Global Volunteer", "8": "Global Talent", "9": "Global Teacher"}

# Fields the assistant knows, with the words that identify them in an opportunity (start of a word, any case).
FIELDS = {
    "Marketing": ["marketing", "social media", "content", "brand", "digital", "communication", "seo"],
    "Business Development": ["business development", "sales", "account manager", "partnership", "business developer"],
    "IT": ["developer", "software", "web", "data", "programmer", "programming", "python", "java", "full stack",
           "frontend", "backend", "devops", "cloud", "cyber", "information technology", "it support"],
    "Engineering": ["engineer", "mechanical", "civil", "electrical", "industrial"],
    "Finance": ["finance", "financial", "accounting", "accountant", "audit"],
}
TEXT_KEYS = ("title", "text", "backgrounds", "skills", "sub_product", "sub_products", "description", "role_info")

# French names of countries, with the preposition used before them ("en Italie", "au Brésil").
PAYS_FR = {
    "Italy": ("Italie", "en"), "Germany": ("Allemagne", "en"), "France": ("France", "en"), "Spain": ("Espagne", "en"),
    "Portugal": ("Portugal", "au"), "Poland": ("Pologne", "en"), "Turkey": ("Turquie", "en"), "Türkiye": ("Turquie", "en"), "Turkiye": ("Turquie", "en"),
    "Egypt": ("Égypte", "en"), "Morocco": ("Maroc", "au"), "Tunisia": ("Tunisie", "en"), "Brazil": ("Brésil", "au"),
    "Mexico": ("Mexique", "au"), "Colombia": ("Colombie", "en"), "Peru": ("Pérou", "au"), "Argentina": ("Argentine", "en"),
    "India": ("Inde", "en"), "Indonesia": ("Indonésie", "en"), "Malaysia": ("Malaisie", "en"), "Vietnam": ("Viêt Nam", "au"),
    "Thailand": ("Thaïlande", "en"), "Japan": ("Japon", "au"), "Sri Lanka": ("Sri Lanka", "au"), "Kenya": ("Kenya", "au"),
    "Nigeria": ("Nigeria", "au"), "Ghana": ("Ghana", "au"), "Romania": ("Roumanie", "en"), "Hungary": ("Hongrie", "en"),
    "Czech Republic": ("République tchèque", "en"), "Netherlands": ("Pays-Bas", "aux"), "Belgium": ("Belgique", "en"),
    "United States": ("États-Unis", "aux"), "Canada": ("Canada", "au"), "United Kingdom": ("Royaume-Uni", "au"),
    "Greece": ("Grèce", "en"), "Austria": ("Autriche", "en"), "Philippines": ("Philippines", "aux"),
    "Cambodia": ("Cambodge", "au"), "Georgia": ("Géorgie", "en"), "Armenia": ("Arménie", "en"),
    "Kazakhstan": ("Kazakhstan", "au"), "Sweden": ("Suède", "en"), "Finland": ("Finlande", "en"),
}


def norm(s):
    s = unicodedata.normalize("NFKD", str(s or "").lower()).encode("ascii", "ignore").decode()
    return re.sub(r"\s+", " ", s).strip()


# ---------------------------------------------------------------- API
def graphql(query, variables=None, timeout=60):
    if not TOKEN:
        raise RuntimeError("No AIESEC token: set AIESEC_TOKEN, or POOL_FILE for offline mode.")
    req = urllib.request.Request(GRAPHQL_URL, data=json.dumps({"query": query, "variables": variables or {}}).encode(),
                                 headers={"content-type": "application/json", "authorization": TOKEN,
                                          "user-agent": "aiesec-assistant/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            rep = json.load(r)
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"HTTP {e.code} from the AIESEC API: {e.read()[:300].decode(errors='replace')}") from None
    if rep.get("errors"):
        raise RuntimeError("GraphQL error: " + " | ".join(str(x.get("message", x)) for x in rep["errors"])[:600])
    return rep.get("data") or {}


def _walk(x):
    if isinstance(x, dict):
        yield x
        for v in x.values():
            yield from _walk(v)
    elif isinstance(x, list):
        for v in x:
            yield from _walk(v)


def _texts(x):
    if isinstance(x, str):
        yield x
    elif isinstance(x, dict):
        for v in x.values():
            yield from _texts(v)
    elif isinstance(x, list):
        for v in x:
            yield from _texts(v)


def _name(x):
    if isinstance(x, dict):
        return x.get("name") or x.get("full_name") or ""
    return x if isinstance(x, str) else ""


def _programme(d):
    p = d.get("programme") or d.get("programmes") or ""
    if isinstance(p, list):
        p = p[0] if p else ""
    if isinstance(p, dict):
        p = p.get("short_name_display") or p.get("short_name") or p.get("name") or p.get("id") or ""
    p = str(p)
    return p if p in PROGRAMMES else PROGRAMME_CODES.get(p.upper().replace(" ", ""), "")


def normalize(data, only_open=True):
    """Find every opportunity (object with id and title) in any JSON: an API response, a saved file, a list."""
    today, out, seen = datetime.date.today().isoformat(), [], set()
    for d in _walk(data):
        if "id" not in d or not isinstance(d.get("title"), str) or str(d["id"]) in seen:
            continue
        seen.add(str(d["id"]))
        programme = _programme(d)
        branch = d.get("branch") if isinstance(d.get("branch"), dict) else {}
        status = str(d.get("status") or "").lower()
        close = str(d.get("applications_close_date") or d.get("close") or "")[:10]
        o = {"id": str(d["id"]), "title": d["title"].strip(), "programme": programme,
             "country": _name(d.get("home_mc")) or _name(d.get("country")),
             "city": _name(d.get("location")) or _name(d.get("home_lc")) or _name(d.get("city")),
             "organisation": _name(branch.get("company")) or _name(d.get("organisation")),
             "duration": d.get("duration"), "close": close,
             "url": d.get("url") or (f"https://aiesec.org/opportunity/{PROGRAMMES[programme]}/{d['id']}" if programme
                                     else f"https://aiesec.org/opportunity/{d['id']}"),
             "text": norm(" ".join(t for k in TEXT_KEYS if k in d for t in _texts(d[k])))}
        o["open"] = status not in ("closed", "removed", "draft", "expired", "completed") and not (close and close < today)
        if o["open"] or not only_open:
            out.append(o)
    return out


_cache = {"time": 0.0, "pool": []}


def fetch_pool(force=False):
    """All open opportunities: from POOL_FILE (offline) or from the API (kept CACHE_SECONDS in memory)."""
    if POOL_FILE:
        with open(POOL_FILE, encoding="utf-8") as f:
            return normalize(json.load(f))
    if not force and _cache["pool"] and time.time() - _cache["time"] < CACHE_SECONDS:
        return _cache["pool"]
    pool = {}
    for page in range(1, MAX_PAGES + 1):
        batch = normalize(graphql(QUERY, variables_for(page)), only_open=False)
        pool.update({o["id"]: o for o in batch if o["open"]})
        if len(batch) < PER_PAGE:
            break
    _cache.update(time=time.time(), pool=list(pool.values()))
    return _cache["pool"]


def matches(o, spec):
    if spec.get("country") and norm(spec["country"]) != norm(o["country"]):
        return False
    if spec.get("programme") and spec["programme"] != o["programme"]:
        return False
    if spec.get("field"):
        words = FIELDS.get(spec["field"], [spec["field"]])
        if not any(re.search(r"\b" + re.escape(norm(w)), o["text"]) for w in words):
            return False
    return True


def search(spec, pool=None):
    found = [o for o in (fetch_pool() if pool is None else pool) if matches(o, spec)]
    return sorted(found, key=lambda o: o["close"] or "9999")      # nearest deadline first


def payload(results):
    """What the model receives after its SEARCH: the total and the first MAX_RESULTS opportunities."""
    def short(o):
        r = {"title": o["title"], "organisation": o["organisation"], "city": o["city"], "country": o["country"],
             "programme": o["programme"], "duration_weeks": o["duration"], "apply_before": o["close"], "link": o["url"]}
        return {k: v for k, v in r.items() if v not in (None, "")}
    return {"total": len(results), "results": [short(o) for o in results[:MAX_RESULTS]]}


# ---------------------------------------------------------------- model messages
KEYS = ("programme", "country", "field", "lang")


def search_message(spec):
    return "SEARCH " + json.dumps({k: spec.get(k) for k in KEYS}, ensure_ascii=False)


def parse_search(text):
    m = re.search(r"SEARCH\s*(\{.*?\})", text or "", re.S)
    if not m:
        return None
    try:
        spec = json.loads(m.group(1))
    except ValueError:
        return None
    return {k: spec.get(k) or None for k in KEYS} if isinstance(spec, dict) else None


def criteria(spec, lang):
    c = spec.get("country")
    if c and lang == "fr":
        c = PAYS_FR.get(c, (c, ""))[0]
    parts = [x for x in (spec.get("programme"), spec.get("field"), c) if x]
    return ", ".join(parts) or ("toutes" if lang == "fr" else "all")


def render(spec, pl):
    """The answer the model learns to write from the results (and the safety net if it invents a link)."""
    fr = spec.get("lang") == "fr"
    crit, n, res = criteria(spec, "fr" if fr else "en"), pl["total"], pl["results"]
    if n == 0:
        if fr:
            return (f"Je ne trouve aucune opportunité ouverte pour votre recherche ({crit}) en ce moment. Les offres "
                    "changent chaque jour : réessayez plus tard, ou consultez-les toutes sur https://aiesec.org/search.")
        return (f"I found no open opportunity for your search ({crit}) right now. Opportunities change every day: "
                "try again later, or browse them all at https://aiesec.org/search.")
    if fr:
        lines = [f"Oui ! J'ai trouvé {n} {'opportunité ouverte' if n == 1 else 'opportunités ouvertes'} pour votre recherche ({crit})"
                 + (f". Voici les {len(res)} premières :" if n > len(res) else " :")]
    else:
        lines = [f"Yes! I found {n} open {'opportunity' if n == 1 else 'opportunities'} for your search ({crit})"
                 + (f". Here are the first {len(res)}:" if n > len(res) else ":")]
    for i, r in enumerate(res, 1):
        place = ", ".join(x for x in (r.get("city"), r.get("country")) if x)
        details = [place, r.get("programme")]
        if r.get("duration_weeks"):
            details.append(f"{r['duration_weeks']} {'semaines' if fr else 'weeks'}")
        if r.get("apply_before"):
            details.append(f"{'candidature avant le' if fr else 'apply before'} {r['apply_before']}")
        title = r["title"] + (f" ({r['organisation']})" if r.get("organisation") else "")
        apply = "Postuler :" if fr else "Apply:"
        lines.append(f"\n{i}. {title}\n   {' · '.join(d for d in details if d)}\n   {apply} {r['link']}")
    return "\n".join(lines)


LINK = re.compile(r"https?://aiesec\.org/opportunity/[^\s)\]>,]+")


def ask(question, generate, details=False):
    """generate(messages) -> text. Runs: model -> SEARCH -> API -> model -> answer checked against the results."""
    messages = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": question}]
    first = generate(messages).strip()
    spec = parse_search(first)
    if spec is None:                                   # a question about AIESEC itself: no search needed
        return (first, None, None, False) if details else first
    pl = payload(search(spec))
    messages += [{"role": "assistant", "content": search_message(spec)},
                 {"role": "tool", "content": json.dumps(pl, ensure_ascii=False)}]
    reply = generate(messages).strip()
    links = {l.rstrip(".;:") for l in LINK.findall(reply)}
    allowed = {r["link"] for r in pl["results"]}
    fallback = bool(links - allowed) or (bool(allowed) and not links)
    if fallback:                                       # invented or missing link: answer from the data directly
        reply = render(spec, pl)
    return (reply, spec, pl, fallback) if details else reply


def ollama_generate(messages, model=None, timeout=600):
    body = {"model": model or OLLAMA_MODEL, "stream": False, "messages": messages,
            "options": {"temperature": 0, "num_ctx": 4096}}
    req = urllib.request.Request(OLLAMA_URL + "/api/chat", data=json.dumps(body).encode(),
                                 headers={"content-type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)["message"]["content"]


if __name__ == "__main__":
    print(ask(" ".join(sys.argv[1:]) or input("Question: "), ollama_generate))
