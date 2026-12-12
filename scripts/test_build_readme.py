import base64, os, sys
sys.path.insert(0, os.path.dirname(__file__))
import build_readme as b
from build_readme import blurb, first_image, version, crop_box, links, install_anchor

assert blurb("Plan Sunday, review Saturday: an agent skill that fits") == "Plan Sunday, review Saturday."
assert blurb("Disciplined multi-agent execution for Claude UltraCode — one leader") == "Disciplined multi-agent execution for Claude UltraCode."
assert blurb("Short: but head too short to cut here ok") == "Short: but head too short to cut here ok."
assert blurb(None) == ""
assert first_image("x ![a b](media/h.png) y", "o", "r", "main") == "https://raw.githubusercontent.com/o/r/main/media/h.png"
assert first_image('<img src="https://x/y.png">', "o", "r", "main") == "https://x/y.png"
assert first_image("no picture", "o", "r", "main") is None
assert version("# Changelog\n\n## [0.2.0] - 2026-11-12\n## 0.1.0") == "0.2.0"
assert version("nothing") is None

# every card picture is cut to 2:1: already wide, a little taller (middle), tall and poster (top)
assert crop_box(2560, 1280) == (0, 0, 2560, 1280)
assert crop_box(3000, 1000) == (500, 0, 2500, 1000)
assert crop_box(2560, 1447) == (0, 83, 2560, 1363)
assert crop_box(2640, 1909) == (0, 0, 2640, 1320)
assert crop_box(2160, 2700) == (0, 0, 2160, 1080)
for w, h in ((2560, 1280), (3000, 1000), (2560, 1447), (2640, 1909), (2160, 2700)):
    l, t, r, btm = crop_box(w, h)
    assert (r - l) == 2 * (btm - t) and l >= 0 and t >= 0 and r <= w and btm <= h

# the Install link uses the fragment GitHub itself gave the README's first Install heading
def heading(level, inner, frag, new_style=True):
    if new_style:
        return (f'<div class="markdown-heading" dir="auto"><h{level} class="heading-element" dir="auto">{inner}</h{level}>'
                f'<a id="user-content-{frag}" class="anchor" aria-label="Permalink" href="#{frag}"><svg></svg></a></div>')
    return f'<h{level}><a id="user-content-{frag}" class="anchor" href="#{frag}"><svg></svg></a>{inner}</h{level}>'
assert install_anchor(heading(1, "T", "t") + heading(2, "Install", "install")) == "#install"
assert install_anchor(heading(2, "Use it", "use-it") + heading(3, "Install the skill", "install-the-skill")) == "#install-the-skill"
assert install_anchor(heading(2, "Install", "install", new_style=False)) == "#install"
# the cases a home-made slug got wrong: the fragment is read, never worked out
assert install_anchor(heading(2, "Install <em>the skill</em>", "install-the-skill")) == "#install-the-skill"
assert install_anchor(heading(2, 'Install <a href="https://x">here</a> &amp; go', "install-here--go")) == "#install-here--go"
assert install_anchor(heading(2, "Install", "install-1")) == "#install-1"
# a '# Install' inside any kind of code block is not a heading in the rendering, so it is never picked
code = '<div class="highlight"><pre># Install fake\n## Install fake too</pre></div>'
assert install_anchor(code + heading(2, "Install real", "install-real")) == "#install-real"
assert install_anchor(code + heading(2, "Use", "use")) == ""
assert install_anchor('<h2 class="heading-element">Install</h2><p>no anchor to trust</p>') == ""   # falls back to the repo root
assert install_anchor("") == "" and install_anchor(heading(2, "Uninstall", "uninstall")) == ""

# An Installment heading is unrelated, and a data-id on inline text isn't a permalink.
assert install_anchor(heading(2, "Installment plans", "installment-plans") + heading(2, "Install", "install")) == "#install"
assert install_anchor(heading(2, 'Install <span data-id="user-content-ghost">the CLI</span>', "install-the-cli")) == "#install-the-cli"
# An adjacent anchor outside GitHub's heading wrapper does not belong to the heading.
assert install_anchor('<h2>Install</h2><a id="user-content-other" class="anchor" href="#other"></a>') == ""

assert "See an example" not in links({"install": "u", "example": None})
assert 'href="e">See an example' in links({"install": "u", "example": "e"})


# the whole page, with no network: a fake GitHub
def repo(name, created, **kw):
    return dict({"name": name, "private": False, "fork": False, "archived": False, "topics": [],
                 "default_branch": "main", "html_url": "https://github.com/o/" + name,
                 "description": name + " does one thing well for you", "created_at": created}, **kw)

b.readme_html = lambda owner, name: heading(3, "Install the skill", "install-the-skill") if name == "alpha" else ""
READMES = {"alpha": "![hero](media/a.png)\n## Install the skill\n", "beta": "no picture\n", "roadmap": "![r](media/r.jpg)\n"}
b.get = lambda path: ({"content": base64.b64encode(READMES[path.split("/")[3]].encode()).decode()}
                      if path.endswith("/contents/README.md") and path.split("/")[3] in READMES else None)
cfg = {"owner": "o", "exclude": ["o"], "hide_topic": "hide-from-profile",
       "hero": "media/h.png", "hero_alt": "Hero", "links": [{"text": "Site", "url": "https://s"}],
       "about": ["About line."], "projects_title": "Built",
       "projects": [{"repo": "roadmap", "name": "APP", "blurb": "An app.", "link_text": "See →"}],
       "featured_title": "Start", "featured_note": {"cards": 2, "text": "Note under the heading."}, "featured": ["alpha", "beta", "gone"],
       "examples": {"alpha": "https://ex"}, "blurbs": {"beta": "Beta, short."},
       "sections": [{"title": "Shelf one", "repos": ["alpha", "gone"]}], "fold_title": "Fold title", "more_title": "More"}
repos = [repo("alpha", "2026-01-01"), repo("beta", "2026-03-01"), repo("gamma", "2026-02-01"),
         repo("roadmap", "2026-04-01"), repo("o", "2026-05-01"), repo("secret", "2026-06-01", private=True),
         repo("hidden", "2026-06-02", topics=["hide-from-profile"]), repo("old", "2026-06-03", archived=True)]
made = []
page = b.build(cfg, repos, picture=lambda name, src: made.append((name, src)) or f"media/cards/{name}.jpg")

assert made == [("alpha", "https://raw.githubusercontent.com/o/alpha/main/media/a.png")]   # beta has no picture
assert page.index("## About") < page.index("## Built") < page.index("## Start") < page.index("<details>")
assert "Note under the heading." in page                            # two cards show, the note speaks of two
assert "Note under" not in b.build({k: v for k, v in cfg.items() if k != "featured_note"}, repos, picture=lambda n, s: None)
assert "<summary><strong>Fold title</strong></summary>" in page and "skills, shelf by shelf" not in page
all_there = dict(cfg, featured=["alpha", "beta"])
full = b.build(all_there, repos, picture=lambda n, s: f"media/cards/{n}.jpg")
assert full.index("## Start") < full.index("Note under the heading.") < full.index("media/cards/alpha.jpg")
fewer = b.build(dict(cfg, featured=["alpha"]), repos, picture=lambda n, s: None)     # a name taken out of profile.json itself
assert "## Start" in fewer and "Note under the heading." not in fewer
more = b.build(dict(cfg, featured=["alpha", "beta", "gamma"]), repos, picture=lambda n, s: None)
assert "Note under the heading." not in more
assert ">APP</a></h3>" in page and "See →" in page
assert page.count('<td width="33%"></td>') == 1                    # two cards, one empty cell
assert 'src="media/cards/alpha.jpg"' in page and "media/cards/beta.jpg" not in page
assert 'alpha#install-the-skill"' in page and "alpha#install\"" not in page and 'href="https://ex">See an example' in page
assert "Beta, short." in page
assert "beta</a></h3>" not in page and "beta</a> 🆕</h3>" in page    # newest skill is marked, on its card
assert page.count("🆕") == 2                                        # and on its line in the folded list
assert page.index("Shelf one") < page.index("More") and "gamma" in page.split("More")[1]
for absent in ("secret", "hidden", "/o/old", "gone"):
    assert absent not in page, absent

# a picture that cannot be fetched: yesterday's card is kept, and with none the card has no picture
import tempfile
b.ROOT = tempfile.mkdtemp()
assert b.make_card("nope", "file:///no/such/picture.png") is None
os.makedirs(os.path.join(b.ROOT, b.CARD_DIR)); open(os.path.join(b.ROOT, b.CARD_DIR, "kept.jpg"), "w").close()
assert b.make_card("kept", "file:///no/such/picture.png") == "media/cards/kept.jpg"
page = b.build(cfg, repos, picture=lambda name, src: None)
assert "<img" in page.split("## Start")[0] and "<img" not in page.split("## Start")[1]

# only the built project is public: the page still shows it, with no empty skill parts
only = b.build(cfg, [repo("roadmap", "2026-04-01"), repo("secret", "2026-06-01", private=True)], picture=lambda n, s: None)
assert ">APP</a></h3>" in only and "## Start" not in only and "<details>" not in only and "🆕" not in only

# a card that cannot be saved whole: the saved card is kept exactly, and no temporary file is left
from PIL import Image
cards_dir = os.path.join(b.ROOT, b.CARD_DIR)
src = os.path.join(b.ROOT, "src.png"); Image.new("RGB", (400, 300), "#3D5AFE").save(src)
assert b.make_card("good", "file://" + src) == "media/cards/good.jpg"
card_path = os.path.join(cards_dir, "good.jpg")
before = open(card_path, "rb").read()
assert Image.open(card_path).size == b.CARD_SIZE
real_replace, real_save = os.replace, Image.Image.save
def disk_full(*a, **k): raise OSError(28, "No space left on device")
os.replace = disk_full
try:
    assert b.make_card("good", "file://" + src) == "media/cards/good.jpg"
    assert b.make_card("fresh", "file://" + src) is None
finally:
    os.replace = real_replace
Image.Image.save = disk_full                                        # the picture cannot even be encoded
try:
    assert b.make_card("good", "file://" + src) == "media/cards/good.jpg"
finally:
    Image.Image.save = real_save
assert open(card_path, "rb").read() == before
assert sorted(os.listdir(cards_dir)) == ["good.jpg", "kept.jpg"]

# two writers at once on one file: each uses its own temporary file, so neither can damage the other's
target = os.path.join(cards_dir, "shared.jpg")
def second_writer_then(first):
    def replace(tmp, path):
        os.replace = real_replace
        b.write_whole(target, b"second, whole")                      # the second writer finishes in the middle of the first
        assert open(target, "rb").read() == b"second, whole"
        return first(tmp, path)
    return replace
os.replace = second_writer_then(real_replace)
b.write_whole(target, b"first, whole")
assert open(target, "rb").read() == b"first, whole"                  # the later swap wins, and it is whole
os.replace = second_writer_then(disk_full)                           # now the first writer fails after the second published
try:
    b.write_whole(target, b"first, never lands"); raise AssertionError("the failure must be reported")
except OSError:
    pass
finally:
    os.replace = real_replace
assert open(target, "rb").read() == b"second, whole"
def ctrl_c(*a, **k): raise KeyboardInterrupt
os.replace = ctrl_c                                                  # Ctrl-C in the middle of a write
try:
    b.write_whole(target, b"interrupted"); raise AssertionError("Ctrl-C must still stop the run")
except KeyboardInterrupt:
    pass
finally:
    os.replace = real_replace
assert open(target, "rb").read() == b"second, whole"
assert sorted(os.listdir(cards_dir)) == ["good.jpg", "kept.jpg", "shared.jpg"]     # no temporary file anywhere
os.remove(target)

# a failed build leaves yesterday's README as it was
import json
open(os.path.join(b.ROOT, "profile.json"), "w").write(json.dumps(cfg))
open(os.path.join(b.ROOT, "README.md"), "w").write("yesterday's page")
real_get = b.get
b.get = lambda path: [] if path.startswith("/users/") else real_get(path)
try:
    b.main(); raise AssertionError("an empty account must stop the build")
except SystemExit as e:
    assert str(e) == "no public repos found"
assert open(os.path.join(b.ROOT, "README.md")).read() == "yesterday's page"
b.get = lambda path: repos if path.startswith("/users/") else real_get(path)
b.make_card = lambda name, src: None
b.main()
assert open(os.path.join(b.ROOT, "README.md")).read().startswith("<!-- Generated")
os.replace = disk_full                                               # the page is built, but cannot be put in place
try:
    b.main(); raise AssertionError("the failure must be reported")
except OSError:
    pass
finally:
    os.replace = real_replace
assert open(os.path.join(b.ROOT, "README.md")).read().startswith("<!-- Generated")
assert not [f for f in os.listdir(b.ROOT) if f.endswith(".part")]
print("ok")
