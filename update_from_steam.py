"""Refresh index.html from the live Steam page and the YouTube channel.

Run by .github/workflows/update.yml every day; safe to run by hand: python update_from_steam.py
Rewrites only: the screenshots and chapters between the <!-- steam:... --> markers,
the header / background picture URLs, and the trailer video id.
"""
import html, json, re, urllib.request, xml.etree.ElementTree as ET

APP = 5551820
CHANNEL = "UC_SGzhJfIoZ3l76E02fa4jg"  # youtube.com/@RakRackStudio
PAGE = "index.html"
# Section titles are painted on the banners; these give screen readers the words.
# Unknown banner (a new one on Steam) -> the section's first sentence instead.
TITLES = {
    "63e74651f98b72c636801bfc1baca606": "One planet. Zero pavers. Get to work!",
    "dc25fb48b7db747191a3ace6c1204af3": "Dig, level, pave!",
    "7e41074f3c003e3e321de0ae79e1d9c5": "From craft to factory!",
    "a66a8086f2de36764a873c80bdf3d9e5": "Let the robots do the work!",
    "421b1d9134455ad3c43121fb1d25f0c0": "Defend your planet!",
    "14a0159d442e8eb338feafde6e3119e9": "Better with friends!",
}


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (site updater)"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode("utf8")


def bare(url):
    return url.split("?")[0]


def shots_html(shots):
    out, n = [], len(shots)
    half = (n + 1) // 2  # two rows sliding against each other
    for r, row in enumerate((shots[:half], shots[half:])):
        out.append('      <div class="shots__row">')
        for i, big in enumerate(row, 1 + r * half):
            small = big.replace(".1920x1080.", ".600x338.")
            out.append(
                f'        <a class="shot" href="{big}"><img src="{small}" srcset="{small} 600w, {big} 1920w" '
                f'sizes="max(240px, 29vw)" alt="Pave The Universe screenshot {i} of {n}" width="600" height="338" loading="lazy"></a>')
        out.append("      </div>")
    return "\n".join(out)


def chapters_html(about):
    out = []
    parts = re.split(r'(?=<img[^>]+extras/[0-9a-f]{32}\.avif)', about)
    for part in parts:
        m = re.match(r'<img[^>]+src="([^"]+extras/([0-9a-f]{32})\.avif)', part)
        if not m:
            continue
        banner, key = bare(m.group(1)), m.group(2)
        texts = [html.unescape(re.sub(r"<[^>]+>", "", t)).strip()
                 for t in re.findall(r'<p class="bb_paragraph"[^>]*>(.*?)</p>', part, re.S)]
        texts = [t for t in texts if t]
        title = TITLES.get(key) or (re.split(r"(?<=[.!?])\s", texts[0])[0] if texts else "Pave The Universe")
        t = html.escape(title)
        out.append('          <article class="chapter">')
        out.append(f'            <h3 class="chapter__title"><img src="{banner}" alt="" width="1560" height="307"><span class="chapter__text">{t}</span></h3>')
        v = re.search(r'<video[^>]*poster="([^"]+)".*?</video>', part, re.S)
        if v:
            webm = re.search(r'src="([^"]+\.webm[^"]*)"', v.group(0))
            mp4 = re.search(r'src="([^"]+\.mp4[^"]*)"', v.group(0))
            srcs = "".join(f'<source src="{bare(x.group(1))}" type="video/{k}">' for x, k in ((webm, "webm"), (mp4, "mp4")) if x)
            out.append(f'            <div class="chapter__media"><video muted loop playsinline preload="none" poster="{bare(v.group(1))}" aria-label="Gameplay clip: {t}">{srcs}</video></div>')
        body = "".join(f"<p>{html.escape(x, quote=False)}</p>" for x in texts)
        out.append(f'            <div class="chapter__body">{body}</div>')
        out.append("          </article>")
    return "\n".join(out)


def latest_trailer():
    feed = ET.fromstring(get(f"https://www.youtube.com/feeds/videos.xml?channel_id={CHANNEL}"))
    ns = {"a": "http://www.w3.org/2005/Atom", "yt": "http://www.youtube.com/xml/schemas/2015"}
    for e in feed.findall("a:entry", ns):  # newest first
        if "trailer" in e.find("a:title", ns).text.lower():
            return e.find("yt:videoId", ns).text
    return None


def put(s, name, block):
    a, b = f"<!-- steam:{name} -->", f"<!-- /steam:{name} -->"
    i, j = s.index(a) + len(a), s.index(b)
    return s[:i] + "\n" + block + "\n" + " " * (len(s[:j]) - len(s[:j].rstrip(" "))) + s[j:]


def main():
    d = json.loads(get(f"https://store.steampowered.com/api/appdetails?appids={APP}&l=english"))[str(APP)]["data"]
    shots = [bare(x["path_full"]) for x in d["screenshots"]]
    chapters = chapters_html(d["about_the_game"])
    # never blank the page if Steam answers with something odd
    assert len(shots) >= 3 and chapters.count("<article") >= 2, "Steam data looks wrong, page left as it is"

    s = open(PAGE, encoding="utf8").read()
    s = put(s, "shots", shots_html(shots))
    s = put(s, "chapters", chapters)
    header = re.search(r"/(\w{40})/header\.jpg", d["header_image"]).group(1)
    s = re.sub(r"/\w{40}/(header(?:_2x)?\.jpg)", rf"/{header}/\1", s)
    bg = re.search(r"/(\w{40})/page_bg_raw\.jpg", d.get("background_raw", ""))
    if bg:
        s = re.sub(r"/\w{40}/page_bg_raw\.jpg", f"/{bg.group(1)}/page_bg_raw.jpg", s)
    try:
        vid = latest_trailer()
    except Exception as e:  # YouTube down: keep the trailer we have
        print("YouTube feed:", e)
        vid = None
    if vid:
        s = re.sub(r'data-video="[\w-]{11}"', f'data-video="{vid}"', s)
        s = re.sub(r"youtu\.be/[\w-]{11}", f"youtu.be/{vid}", s)
    open(PAGE, "w", encoding="utf8", newline="\n").write(s)
    print(f"{len(shots)} screenshots, {chapters.count('<article')} chapters, trailer {vid}")


if __name__ == "__main__":
    main()
