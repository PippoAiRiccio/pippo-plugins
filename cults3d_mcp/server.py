"""Client MCP per Cults3D (API GraphQL https://cults3d.com/graphql, schema verificato con l'introspezione).

Credenziali: utente "<CULTS3D_USER>" + chiave nella cassaforte "cults3d_api_key" (o variabile CULTS3D_API_KEY).
"""
from plugin_sdk import ToolError, create_server
import base64, json, os, re, sys, uuid, urllib.error, urllib.request
from pathlib import Path

USERNAME = os.environ.get("CULTS3D_USER", "")
ENDPOINT = "https://cults3d.com/graphql"

mcp = create_server("cults3d_mcp", instructions="Cults3D: profilo, modelli pubblicati, upload file, creazione e "
                                                "modifica dei listing. Leggi GUIDA.md.")


def _secret(name: str, env: str = "") -> str:
    """Segreto dalla variabile d'ambiente o dalla cassaforte di Pippo (cifrata con Windows)."""
    if env and os.environ.get(env):
        return os.environ[env]
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools" / "cassaforte_lib"))
    try:
        from cassaforte import leggi
        return leggi(name)
    except Exception:  # noqa: BLE001
        return ""


def _gql(query: str, variables: dict | None = None) -> dict:
    key = _secret("cults3d_api_key", "CULTS3D_API_KEY")
    if not key:
        raise ToolError("Manca la chiave API: salvala con cassaforte (nome 'cults3d_api_key').")
    creds = base64.b64encode(f"{USERNAME}:{key}".encode()).decode()
    req = urllib.request.Request(ENDPOINT, data=json.dumps({"query": query, "variables": variables or {}}).encode(),
                                 headers={"Authorization": f"Basic {creds}", "Content-Type": "application/json",
                                          "User-Agent": "Mozilla/5.0 (Cults3D-<CULTS3D_USER>)"})
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            r = json.loads(resp.read().decode())
    except urllib.error.HTTPError as e:
        raise ToolError(f"HTTP {e.code}: {e.read().decode()[:500]}")
    if r.get("errors"):
        raise ToolError("Errore GraphQL: " + "; ".join(e.get("message", str(e)) for e in r["errors"])[:800])
    return r["data"]


def _out(d) -> str:
    return json.dumps(d, indent=2, ensure_ascii=False)


def _payload(data: dict, name: str) -> dict:
    p = data[name]
    if p.get("errors"):
        raise ToolError(f"{name}: {p['errors']}")
    return p.get("creation") or p


@mcp.tool()
def cults3d_status() -> str:
    """Profilo Cults3D: nick, bio, numero di modelli, follower, URL. Sola lettura."""
    return _out(_gql("{ me { nick bio creationsCount followersCount url } }"))


@mcp.tool()
def cults3d_list_creations(limit: int = 20) -> str:
    """Modelli pubblicati (id, nome, prezzo, download, visualizzazioni, vendite). Sola lettura."""
    q = """query($n: Int) { me { nick creations(limit: $n) { id name url price { cents currency } downloadsCount
           likesCount viewsCount totalSalesAmount { cents currency } publishedAt visibility madeWithAi } } }"""
    return _out(_gql(q, {"n": int(limit)}))


@mcp.tool()
def cults3d_categorie() -> str:
    """Categorie e sottocategorie con il loro ID (servono per creare un listing). Sola lettura."""
    return _out(_gql("{ categories { id name children { id name } } }"))


@mcp.tool()
def cults3d_upload_file(file_path: str) -> str:
    """Carica un file 3D (STL/OBJ/3MF/ZIP) o un'immagine sullo spazio di Cults3D. Restituisce la fileKey da passare a
    cults3d_create_creation (file_keys per i modelli, image_keys per le immagini)."""
    path = Path(file_path)
    if not path.is_file():
        raise ToolError(f"File non trovato: {path} (usa un percorso assoluto).")
    is_image = path.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp", ".gif")
    mutation = "createImageUploader" if is_image else "createFileUploader"
    up = _gql(f"mutation {{ {mutation} {{ uploader {{ url fields {{ name value }} }} errors }} }}")[mutation]
    if up.get("errors") or not up.get("uploader"):
        raise ToolError(f"{mutation}: {up.get('errors')}")
    fields = {f["name"]: f["value"] for f in up["uploader"]["fields"]}
    boundary = uuid.uuid4().hex
    body = b""
    for name, value in fields.items():
        body += f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{value}\r\n'.encode()
    body += (f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="{path.name}"\r\n'
             f"Content-Type: application/octet-stream\r\n\r\n").encode() + path.read_bytes() + f"\r\n--{boundary}--\r\n".encode()
    req = urllib.request.Request(up["uploader"]["url"], data=body, method="POST",
                                 headers={"Content-Type": f"multipart/form-data; boundary={boundary}"})
    try:
        with urllib.request.urlopen(req, timeout=300) as resp:
            answer = resp.read().decode(errors="replace")
    except urllib.error.HTTPError as e:
        raise ToolError(f"Upload rifiutato (HTTP {e.code}): {e.read().decode(errors='replace')[:400]}")
    match = re.search(r"<Key>([^<]+)</Key>", answer)
    key = match.group(1) if match else fields.get("key", "").replace("${filename}", path.name)
    return _out({"file_key": key, "tipo": "image_keys" if is_image else "file_keys", "file": path.name,
                 "byte": path.stat().st_size})


@mcp.tool()
def cults3d_create_creation(name: str, description: str, category_id: str, file_keys: list[str],
                            image_keys: list[str] | None = None, price: float = 0, currency: str = "EUR",
                            sub_category_ids: list[str] | None = None, tags: list[str] | None = None,
                            locale: str = "EN", visibility: str = "PUBLIC", made_with_ai: bool = True,
                            details: str = "", license_code: str = "") -> str:
    """Pubblica un nuovo modello. Prima: cults3d_upload_file per ogni file (file_keys) e immagine (image_keys);
    category_id da cults3d_categorie. price 0 = gratis. locale EN/FR/ES/DE/IT...; currency EUR/USD."""
    if not name or not description or not file_keys:
        raise ToolError("Servono name, description e almeno una file_key (cults3d_upload_file).")
    q = """mutation($name: String!, $description: String!, $details: String, $categoryId: ID!, $sub: [ID!],
             $tags: [String!], $locale: LocaleEnum!, $price: Float, $currency: CurrencyEnum, $license: String,
             $visibility: CreationVisibilityEnum, $fileKeys: [String!], $imageKeys: [String!], $ai: Boolean) {
           createCreation(name: $name, description: $description, details: $details, categoryId: $categoryId,
             subCategoryIds: $sub, tagNames: $tags, locale: $locale, downloadPrice: $price, currency: $currency,
             licenseCode: $license, visibility: $visibility, fileKeys: $fileKeys, imageKeys: $imageKeys,
             madeWithAi: $ai) { creation { id name url } errors } }"""
    v = {"name": name, "description": description, "details": details or None, "categoryId": category_id,
         "sub": sub_category_ids or None, "tags": tags or None, "locale": locale.upper(), "price": float(price),
         "currency": currency.upper(), "license": license_code or None, "visibility": visibility.upper(),
         "fileKeys": file_keys, "imageKeys": image_keys or None, "ai": made_with_ai}
    return _out(_payload(_gql(q, v), "createCreation"))


@mcp.tool()
def cults3d_update_creation(creation_id: str, name: str = "", description: str = "", price: float = -1,
                            visibility: str = "", tags: list[str] | None = None, locale: str = "EN") -> str:
    """Modifica un listing esistente: cambia solo i campi indicati (price -1 = invariato, 0 = gratis)."""
    v: dict = {"id": creation_id, "locale": locale.upper()}
    if name:
        v["name"] = name
    if description:
        v["description"] = description
    if price >= 0:
        v["downloadPrice"] = float(price)
    if visibility:
        v["visibility"] = visibility.upper()
    if tags:
        v["tagNames"] = tags
    if len(v) == 2:
        raise ToolError("Nessun campo da aggiornare.")
    types = {"id": "ID!", "locale": "LocaleEnum!", "name": "String", "description": "String", "downloadPrice": "Float",
             "visibility": "CreationVisibilityEnum", "tagNames": "[String!]"}
    decl = ", ".join(f"${k}: {types[k]}" for k in v)
    args = ", ".join(f"{k}: ${k}" for k in v)
    q = f"mutation({decl}) {{ updateCreation({args}) {{ creation {{ id name url }} errors }} }}"
    return _out(_payload(_gql(q, v), "updateCreation"))


if __name__ == "__main__":
    mcp.run()
