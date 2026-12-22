"""Draws the screenshots of Tabkeeper, a made-up browser extension, into shots/.

Stands in for your own captures (`reelspec capture web`, at twice the size they are shown)."""

from pathlib import Path

from playwright.sync_api import sync_playwright

from reelspec.runtime import launch

HERE = Path(__file__).parent
CSS = """
*{box-sizing:border-box;margin:0}body{font:15px/1.45 Inter,"DejaVu Sans",sans-serif;color:#1c2333;
background:#f5f7fb;height:100vh;display:flex}aside{width:230px;background:#fff;padding:24px 16px;
border-right:1px solid #e3e8f2}aside b{display:block;font-size:19px;margin:0 10px 22px}aside p{
padding:9px 12px;border-radius:9px;display:flex;justify-content:space-between;color:#56607a}
aside p.on{background:#e8eefe;color:#2f5bea;font-weight:600}main{flex:1;padding:32px 38px}
h1{font-size:27px;margin-bottom:4px}.dim{color:#6b7590}.grid{display:grid;
grid-template-columns:repeat(3,1fr);gap:18px;margin-top:26px}.card{background:#fff;border:1px solid
#e3e8f2;border-radius:14px;padding:18px}.card h2{font-size:16px;display:flex;gap:9px;
align-items:center;margin-bottom:12px}.dot{width:11px;height:11px;border-radius:4px}
.tab{display:flex;gap:10px;align-items:center;padding:7px 0;border-top:1px solid #eef1f7;
font-size:14px}.fav{width:16px;
height:16px;border-radius:5px;flex:none}.field{background:#fff;border:2px solid #2f5bea;
border-radius:12px;padding:15px 18px;font-size:18px;margin:24px 0}.row{background:#fff;border:1px
solid #e3e8f2;border-radius:12px;padding:14px 18px;margin-bottom:10px;display:flex;gap:14px;
align-items:center}.row span:last-child{margin-left:auto}mark{background:#ffe9a8;border-radius:3px}
.phone{flex-direction:column}.phone main{padding:70px 20px 0}.phone .grid{grid-template-columns:1fr}
"""
COLOURS = ["#2f5bea", "#12a594", "#e5734a", "#8e4ec6", "#d6409f", "#c79a00"]
GROUPS = {
    "Trip to Lisbon": ["Flights in May", "Where to stay in Alfama", "Tram 28 route", "Day trips"],
    "Work": ["Sprint board", "Quarterly report", "Design review notes", "Release checklist"],
    "Recipes": ["Lentil soup", "Sourdough, step by step", "Roast peppers", "Lemon tart"],
    "Reading list": ["How tides work", "A short history of maps", "Why bread rises", "Night sky"],
    "Garden": ["When to plant tomatoes", "Compost basics", "Pruning roses", "Rain barrels"],
    "Gifts": ["Wooden puzzles", "Tea sampler", "Notebook set", "Desk lamp"],
}


def side(on: str) -> str:
    rows = [("Groups", 6), ("Search", ""), ("Saved for later", 12), ("Closed today", 31)]
    items = "".join(f"<p class={'on' if n == on else 'off'}>{n}<i>{c}</i></p>" for n, c in rows)
    return f"<aside><b>Tabkeeper</b>{items}</aside>"


def cards(most: int) -> str:
    out = ""
    for (name, tabs), colour in list(zip(GROUPS.items(), COLOURS, strict=True))[:most]:
        rows = "".join(
            f"<div class=tab><span class=fav style='background:{colour}33'></span>{t}</div>"
            for t in tabs
        )
        out += f"<div class=card><h2><span class=dot style='background:{colour}'></span>{name}"
        out += f"</h2>{rows}</div>"
    return f"<div class=grid>{out}</div>"


def found() -> str:
    hits = [
        ("Sourdough, step by <mark>step</mark>", "Recipes"),
        ("Release checklist, <mark>step</mark> 4", "Work"),
        ("First <mark>steps</mark> with compost", "Garden"),
        ("Alfama on foot: every <mark>step</mark>", "Trip to Lisbon"),
    ]
    return "".join(
        f"<div class=row><span class=fav style='background:{c}55'></span>{t}"
        f"<span class=dim>{g}</span></div>"
        for (t, g), c in zip(hits, COLOURS, strict=False)
    )


GROUPED = "<h1>Your tabs, in groups</h1><p class=dim>24 tabs in 6 groups</p>"
PAGES = {
    "groups": ((1280, 800), side("Groups") + f"<main>{GROUPED}{cards(6)}</main>", ""),
    "search": (
        (1280, 800),
        side("Search")
        + "<main><h1>Search</h1><p class=dim>Open, saved and closed tabs</p>"
        + f"<div class=field>step</div>{found()}</main>",
        "",
    ),
    "phone": ((390, 844), f"<main>{GROUPED}{cards(3)}</main>", "phone"),
}


def main() -> None:
    (HERE / "shots").mkdir(exist_ok=True)
    with sync_playwright() as p:
        browser = launch(p)
        for name, ((w, h), body, kind) in PAGES.items():
            size = {"width": w, "height": h}
            page = browser.new_page(viewport=size, device_scale_factor=3 if kind else 2)
            page.set_content(f"<style>{CSS}</style><body class='{kind}'>{body}")
            page.screenshot(path=HERE / "shots" / f"{name}.png")
        browser.close()


if __name__ == "__main__":
    main()
