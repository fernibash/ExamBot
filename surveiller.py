import os
import re

import requests
from playwright.sync_api import sync_playwright

URL = "https://eresultats.bj/examens"
TOKEN = os.environ["TELEGRAM_TOKEN"]
CHAT_ID = os.environ["TELEGRAM_CHAT_ID"]
TEST = os.environ.get("MODE_TEST") == "true"


def notifier(message):
    r = requests.post(
        f"https://api.telegram.org/bot{TOKEN}/sendMessage",
        data={"chat_id": CHAT_ID, "text": message[:4000]},
        timeout=30,
    )
    r.raise_for_status()


NUMERO = os.environ["NUMERO_TABLE"].strip()
# En test, on utilise LICENCE, dont les résultats sont déjà sortis
EXAMEN = "licence" if TEST else "master"
URL_PAGE = os.environ.get("URL_PAGE", "").strip()


# Accepte « Master 2026 » et « 2026 Master »
MOTIF = re.compile(rf"{EXAMEN}\W*2026|2026\W*{EXAMEN}", re.I)


def chercher():
    with sync_playwright() as p:
        navigateur = p.chromium.launch()
        page = navigateur.new_page()
        page.goto(URL_PAGE or URL, wait_until="networkidle", timeout=90_000)

        if not URL_PAGE:
            lien = page.get_by_text(MOTIF).locator("visible=true")
            if lien.count() == 0:
                if TEST:
                    notifier("TEST : lien introuvable. Page lue :\n\n" + page.inner_text("body"))
                return None
            lien.first.click()
            page.wait_for_load_state("networkidle")

        champ = page.get_by_placeholder("0000000000000")
        champ.wait_for(timeout=30_000)
        if not MOTIF.search(page.inner_text("body")):
            raise SystemExit("Ce n'est pas la page attendue.")
        champ.fill(NUMERO)
        page.get_by_role("button", name="Rechercher").click()
        page.wait_for_load_state("networkidle")
        page.wait_for_timeout(5000)
        texte = page.inner_text("body")
        navigateur.close()

    # Ne garder que la partie résultat
    return texte.split("Résultat de la recherche")[-1].split("À propos")[0].strip()


resultat = chercher()
if resultat is None:
    print(f"Pas encore de {EXAMEN} 2026.")
    if os.environ.get("MESSAGE_MATIN") == "true":
        notifier("☀️ Bonjour ! La surveillance fonctionne. Master 2026 : rien trouvé pour le moment.")
else:
    notifier(f"🎓 {EXAMEN.upper()} 2026\n\n{resultat}\n\n{URL}")
