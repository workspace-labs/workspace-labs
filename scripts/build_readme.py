"""Rebuild README.md from profile.json.

The page, top to bottom: hero picture, links, About, the built projects, a few
skills on show as cards, then every skill folded under one line, shelf by shelf.

Run: GITHUB_TOKEN=... python3 scripts/build_readme.py   (needs Pillow for the card pictures)
"""
import base64, io, json, os, re, sys, tempfile, urllib.request
from html.parser import HTMLParser
from urllib.parse import unquote

API = "https://api.github.com"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CARD_DIR = "media/cards"
CARD_SIZE = (1200, 600)  # every card picture is cut to this one wide shape


def get(path):
    req = urllib.request.Request(API + path, headers={"Accept": "application/vnd.github+json"})
    if os.environ.get("GITHUB_TOKEN"):
        req.add_header("Authorization", "Bearer " + os.environ["GITHUB_TOKEN"])
    try:
        with urllib.request.urlopen(req) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        raise


def readme_html(owner, repo):
    """The repo's README as GitHub itself renders it; '' when there is none."""
    req = urllib.request.Request(f"{API}/repos/{owner}/{repo}/readme", headers={"Accept": "application/vnd.github.html"})
    if os.environ.get("GITHUB_TOKEN"):
        req.add_header("Authorization", "Bearer " + os.environ["GITHUB_TOKEN"])
    try:
        with urllib.request.urlopen(req) as r:
            return r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return ""
        raise


def write_whole(path, data):
    """Put data at path in one step: a reader, or another writer, never meets a half-written file.

    Each call writes its own temporary file beside the target and swaps it in when it is whole.
    Whatever goes wrong, the temporary file is removed and the target is left as it was.
    """
    folder = os.path.dirname(path)
    os.makedirs(folder, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=folder, prefix=".", suffix=".part")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
        os.replace(tmp, path)
    finally:  # also on Ctrl-C
        if os.path.exists(tmp):
            os.remove(tmp)


def file_text(owner, repo, name):
    data = get(f"/repos/{owner}/{repo}/contents/{name}")
    return base64.b64decode(data["content"]).decode("utf-8", "replace") if data else ""


def blurb(desc):
    """Short line: the part before ': ' or ' — ' when that part is long enough."""
    desc = (desc or "").strip()
    for sep in (": ", " — "):
        head = desc.split(sep, 1)[0]
        if sep in desc and len(head) >= 20:
            desc = head
    return desc.rstrip(".") + "." if desc else ""


def first_image(readme, owner, repo, branch):
    m = re.search(r"!\[[^\]]*\]\(([^)\s]+)", readme) or re.search(r'<img[^>]+src="([^"]+)"', readme)
    if not m:
        return None
    src = m.group(1)
    if src.startswith("http"):
        return src
    return f"https://raw.githubusercontent.com/{owner}/{repo}/{branch}/{src.lstrip('./')}"


def _permalink(tag, attrs):
    href = attrs.get("href") or ""
    if (tag == "a" and "anchor" in (attrs.get("class") or "").split()
            and href.startswith("#") and len(href) > 1
            and attrs.get("id") == "user-content-" + unquote(href[1:])):
        return href
    return ""


class _InstallHeading(HTMLParser):
    """Pair the heading with GitHub's permalink inside it or beside it in its wrapper."""

    def __init__(self):
        super().__init__()
        self.fragment = None
        self.heading = None
        self.text = []
        self.nested_link = ""
        self.after_wrapper = False
        self.wrapped_heading = False
        self.awaiting_link = False

    def handle_starttag(self, tag, attributes):
        if self.fragment is not None:
            return
        attrs = dict(attributes)
        if self.awaiting_link:
            self.fragment = _permalink(tag, attrs)
        elif self.heading:
            if not self.wrapped_heading and not self.nested_link:
                self.nested_link = _permalink(tag, attrs)
        elif tag in ("h1", "h2", "h3", "h4", "h5", "h6"):
            self.heading = tag
            self.text = []
            self.nested_link = ""
            self.wrapped_heading = self.after_wrapper
        self.after_wrapper = tag == "div" and "markdown-heading" in (attrs.get("class") or "").split()

    def handle_endtag(self, tag):
        if self.fragment is not None:
            return
        self.after_wrapper = False
        if self.awaiting_link:
            self.fragment = ""
        elif tag == self.heading:
            self.heading = None
            if re.match(r"Install\b", "".join(self.text).strip()):
                if self.wrapped_heading:
                    self.awaiting_link = True
                else:
                    self.fragment = self.nested_link

    def handle_data(self, data):
        if self.fragment is not None:
            return
        if self.heading:
            self.text.append(data)
        elif data.strip():
            self.after_wrapper = False
            if self.awaiting_link:
                self.fragment = ""


def install_anchor(rendered):
    """Return the first Install heading's permalink, or '' for the repository root."""
    parser = _InstallHeading()
    parser.feed(rendered)
    parser.close()
    return parser.fragment or ""


def version(changelog):
    m = re.search(r"^##\s*\[?v?(\d+\.\d+\.\d+)", changelog, re.M)
    return m.group(1) if m else None


def crop_box(w, h):
    """The 2:1 part of a w x h picture to keep: the middle, or the top of a tall one (its title)."""
    if w >= 2 * h:
        nw = 2 * h
        left = (w - nw) // 2
        return (left, 0, left + nw, h)
    nh = w // 2
    top = 0 if w / h < 1.5 else (h - nh) // 2
    return (0, top, w, top + nh)


def make_card(name, src):
    """Save the skill's picture as one same-shape card picture; return its path in this repo.

    If the picture cannot be fetched, read or saved today, keep yesterday's card; with none, the card has no picture.
    """
    rel = f"{CARD_DIR}/{name}.jpg"
    path = os.path.join(ROOT, rel)
    try:
        from PIL import Image
        with urllib.request.urlopen(src) as r:
            im = Image.open(io.BytesIO(r.read())).convert("RGB")
        im = im.crop(crop_box(*im.size)).resize(CARD_SIZE, Image.LANCZOS)
        whole = io.BytesIO()
        im.save(whole, format="JPEG", quality=86)  # finished in memory before any file is touched
        write_whole(path, whole.getvalue())
    except Exception as e:  # one bad picture must not stop the whole page
        print(f"card picture for {name} not rebuilt: {e}", file=sys.stderr)
        return rel if os.path.exists(path) else None
    return rel


def info(cfg, r):
    owner, name, branch = cfg["owner"], r["name"], r["default_branch"]
    readme = file_text(owner, name, "README.md")
    return {
        "name": name,
        "url": r["html_url"],
        "blurb": cfg.get("blurbs", {}).get(name) or blurb(r["description"]),
        "img": first_image(readme, owner, name, branch),
        "install": r["html_url"] + install_anchor(readme_html(owner, name)),
        "example": cfg.get("examples", {}).get(name),
    }


def links(s):
    """The action line: Install, then the example when the skill has one."""
    out = f'<a href="{s["install"]}"><strong>Install →</strong></a>'
    if s.get("example"):
        out += f' &nbsp;·&nbsp; <a href="{s["example"]}">See an example</a>'
    return out


def card(s, new):
    img = f'<a href="{s["url"]}"><img src="{s["card"]}" alt="{s["name"]}"></a><br>' if s.get("card") else ""
    return (f'<td width="33%" valign="top">\n{img}\n<h3><a href="{s["url"]}">{s["name"]}</a>{new}</h3>\n'
            f'<p>{s["blurb"]}</p>\n<p>{links(s)}</p>\n</td>')


def cards(items, newest):
    rows = [items[i:i + 3] for i in range(0, len(items), 3)]
    body = ""
    for row in rows:
        cells = [card(s, " 🆕" if s["name"] == newest else "") for s in row]
        cells += ['<td width="33%"></td>'] * (3 - len(row))
        body += "<tr>\n" + "\n".join(cells) + "\n</tr>\n"
    return f"<table>\n{body}</table>\n"


def project(cfg, r, p):
    """A built project: its picture beside its own name, words and link from profile.json."""
    s = info(cfg, r)
    img = f'<a href="{s["url"]}"><img src="{s["img"]}" alt="{p["name"]}" width="100%"></a>' if s["img"] else ""
    return ("<table>\n<tr>\n"
            f'<td width="50%">{img}</td>\n'
            f'<td valign="middle">\n<h3><a href="{s["url"]}">{p["name"]}</a></h3>\n<p>{p["blurb"]}</p>\n'
            f'<p><a href="{s["url"]}"><strong>{p["link_text"]}</strong></a></p>\n</td>\n'
            "</tr>\n</table>\n")


def shelf_rows(title, items, newest):
    out = [f'<tr><th colspan="2" align="left">{title}</th></tr>']
    for s in items:
        new = " 🆕" if s["name"] == newest else ""
        out.append(f'<tr>\n<td><strong><a href="{s["url"]}">{s["name"]}</a></strong>{new}<br>{s["blurb"]}</td>\n'
                   f'<td width="220" valign="middle">{links(s)}</td>\n</tr>')
    return out


def build(cfg, repos, picture=None):
    picture = picture or make_card
    public = {r["name"]: r for r in repos
              if not r["private"] and not r["fork"] and not r["archived"]
              and r["name"] not in cfg["exclude"] and cfg["hide_topic"] not in r.get("topics", [])}
    built = [p for p in cfg.get("projects", []) if p["repo"] in public]
    skills = {n: r for n, r in public.items() if n not in {p["repo"] for p in built}}
    if not skills and not built:
        sys.exit("no public repos found")
    newest = max(skills.values(), key=lambda r: r["created_at"])["name"] if skills else None
    infos = {n: info(cfg, r) for n, r in skills.items()}

    out = ["<!-- Generated by scripts/build_readme.py. Edit profile.json or the script, not this file. -->", "",
           f'![{cfg["hero_alt"]}]({cfg["hero"]})', "",
           '<p align="center">',
           " &nbsp;·&nbsp;\n".join(f'<a href="{l["url"]}"><strong>{l["text"]}</strong></a>' for l in cfg["links"]),
           "</p>", "",
           "## About", ""]
    for line in cfg["about"]:
        out += [line, ""]
    if built:
        out += [f"## {cfg['projects_title']}", ""] + [project(cfg, public[p["repo"]], p) for p in built]

    shown = [infos[n] for n in cfg.get("featured", []) if n in infos]
    for s in shown:
        s["card"] = picture(s["name"], s["img"]) if s["img"] else None
    if shown:
        # the note names a number of cards ("these six"), so it shows only when exactly that many are there
        note = cfg.get("featured_note")
        note = [note["text"], ""] if note and len(shown) == note["cards"] else []
        out += [f"## {cfg['featured_title']}", ""] + note + [cards(shown, newest)]

    rows, left = [], dict(infos)
    for sec in cfg["sections"]:
        items = [left.pop(n) for n in sec["repos"] if n in left]
        if items:
            rows += shelf_rows(sec["title"], items, newest)
    if left:  # public repos not placed on a shelf yet
        rows += shelf_rows(cfg["more_title"], list(left.values()), newest)
    if rows:
        out += ["<details>", f"<summary><strong>{cfg['fold_title']}</strong></summary>", "<br>", "",
                "<table>"] + rows + ["</table>", "", "</details>", ""]
    out += [f'<p align="center"><a href="https://github.com/{cfg["owner"]}?tab=repositories">'
            "<strong>All repositories →</strong></a></p>", ""]
    return "\n".join(out)


def main():
    cfg = json.load(open(os.path.join(ROOT, "profile.json")))
    repos = get(f"/users/{cfg['owner']}/repos?per_page=100&type=owner")
    page = build(cfg, repos)  # a failed build stops here, before README.md is touched
    write_whole(os.path.join(ROOT, "README.md"), page.encode("utf-8"))


if __name__ == "__main__":
    main()
