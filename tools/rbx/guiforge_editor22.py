"""Adaptador opcional de la web de GuiForge. Nunca instala Playwright ni abre Studio."""
from contextlib import contextmanager
import json
import re
from urllib.parse import urlsplit

from . import guiforge22 as bridge, privacy19, toolchain as tc

SITE = "https://rbx-guiforge.netlify.app/"
SAVE = "Save project to a .json file"
OPEN = "Open project from file"
FALLBACK = ("No se pudo comprobar la interfaz de GuiForge. Guarda un JSON desde el editor "
            "y usa guiforge import o verify. Para Luau usa Export Luau > LocalScript.")


def same_site(url):
    parsed = urlsplit(url)
    return parsed.scheme == "https" and parsed.netloc == urlsplit(SITE).netloc


def button(page, label):
    item = page.get_by_role("button", name=label, exact=True)
    if not item.count():
        item = page.get_by_title(label, exact=True)
    return item


@contextmanager
def editor():
    privacy19.allow(tc.ROOT)
    try:
        from playwright.sync_api import Error, sync_playwright
    except ImportError:
        raise ValueError("La opción web requiere Playwright para Python 1.48+ y Chromium ya instalados.") from None
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True)
            try:
                ctx = browser.new_context(accept_downloads=True, service_workers="block",
                                          locale="en-US", viewport={"width": 1600, "height": 960})
                ctx.set_default_timeout(8000)
                if not hasattr(ctx, "route_web_socket"):
                    raise ValueError("Usa Playwright 1.48 o posterior para la opción web.")
                ctx.route_web_socket("**/*", lambda ws: ws.close())
                locked = False

                def route(request_route):
                    request = request_route.request
                    if not locked and request.method == "GET" and same_site(request.url):
                        request_route.continue_()
                    else:
                        request_route.abort()

                ctx.route("**/*", route)
                page = ctx.new_page()
                page.goto(SITE, wait_until="load", timeout=30000)
                page.get_by_role("button", name=SAVE, exact=True).or_(
                    page.get_by_title(SAVE, exact=True)).first.wait_for(state="visible")
                if not same_site(page.url):
                    raise ValueError(FALLBACK)
                # Bloquear peticiones antes de proporcionar el búfer del diseño.
                locked = True
                ctx.set_offline(True)
                yield page
            finally:
                browser.close()
    except Error:
        raise ValueError(FALLBACK) from None


def download(page, control):
    with page.expect_download() as event:
        control.click()
    path = event.value.path()
    if path is None:
        raise ValueError(FALLBACK)
    return bridge.read_file(path)


def capture():
    with editor() as page:
        return download(page, button(page, SAVE))


def local_script(page):
    button(page, "Export Luau").click()
    page.get_by_text("Export to Luau", exact=True).first.wait_for(state="visible")
    button(page, "LocalScript").click()
    # Preferir el archivo descargado. No acceder al portapapeles del usuario.
    label = re.compile(r"^(?:download|save)\s+(?:\.?luau?|localscript|file|script)$|^download$", re.I)
    for attempt in range(32):
        if attempt:
            page.wait_for_timeout(250)
        save = page.get_by_role("button", name=label).or_(page.get_by_title(label))
        if save.count() == 1 and save.is_visible():
            with page.expect_download() as event:
                save.click()
            item = event.value
            if not item.suggested_filename.lower().endswith((".lua", ".luau", ".txt")):
                raise ValueError(FALLBACK)
            path = item.path()
            if path is None:
                raise ValueError(FALLBACK)
            return bridge.read_file(path)
        candidates = page.locator("textarea:visible, pre:visible").evaluate_all(
            """els => els.map(el => el.value || el.innerText || "")
            .filter(s => s.length <= 6291456 && s.includes('Instance.new') && s.includes('ScreenGui'))
            .slice(0, 4)""")
        values = {s.strip() for s in candidates}
        if len(values) == 1:
            return (values.pop() + "\n").encode()
    raise ValueError(FALLBACK)


def quarantine(key, revision, script):
    if not 0 < len(script) <= bridge.LIMIT:
        raise ValueError(FALLBACK)
    text = script.decode("utf-8-sig")
    if "\0" in text or "ScreenGui" not in text or "Instance.new" not in text:
        raise ValueError(FALLBACK)
    privacy19.check(tc.ROOT, text, allow_public_links=True, template=True)
    digest = tc.sha(script)
    return dict(revision=revision, file=bridge.save(key, digest + ".luau.txt", script),
                sha256=digest, executed=False, studioVerified=False, reviewRequired=True)


def export(key, revision, doc, raw):
    with editor() as page:
        with page.expect_file_chooser() as event:
            button(page, OPEN).click()
        event.value.set_files({"name": "project.json", "mimeType": "application/json", "buffer": raw})
        # La lectura de File en la web es asíncrona. No confiar en una espera fija.
        expected = json.dumps(doc, sort_keys=True, ensure_ascii=False)
        for attempt in range(4):
            if attempt:
                page.wait_for_timeout(450 * attempt)
            try:
                saved = bridge.decode(download(page, button(page, SAVE)))
            except ValueError:
                continue
            # El ejemplo inicial podría tener las mismas etiquetas y otra estructura.
            # Exigir identidad del documento entero solo en la exportación automática.
            if json.dumps(saved, sort_keys=True, ensure_ascii=False) == expected:
                break
        else:
            raise ValueError("No se confirmó el proyecto completo en GuiForge. Usa la exportación manual.")
        report = bridge.engine("verify", doc, reopened=saved)
        if not report["matches"]:
            raise ValueError(FALLBACK)
        script = local_script(page)
    return dict(quarantine(key, revision, script), checkedFields=report["checked"])
