"""Adresses des unes du jour, pour l'écran mural.

La tablette ne peut pas lire elle-même les pages de ces journaux. Ce script note seulement
l'adresse de l'image que chacun montre en accès libre ; aucune image n'est copiée dans le dépôt.
"""
import datetime
import json
import re
import sys
import urllib.request
from zoneinfo import ZoneInfo

AGENT = "Mozilla/5.0 (X11; Linux x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/140.0.0.0 Safari/537.36"
KIOSKO = {"lesechos": "echos", "lacroix": "lacroix", "leparisien": "parisien", "lequipe": "l_equip"}


def read(url, method="GET"):
    request = urllib.request.Request(url, headers={"User-Agent": AGENT, "Accept-Language": "fr-FR,fr"}, method=method)
    return urllib.request.urlopen(request, timeout=30)


def page(url):
    with read(url) as answer:
        return answer.read().decode("utf-8", "replace")


def lefigaro(day):
    text = page("https://kiosque.lefigaro.fr/catalog/le-figaro/le-figaro/" + day.isoformat())
    # La page d'un jour sans parution renvoie vers une autre édition : sa date doit être la bonne
    month = "janvier février mars avril mai juin juillet août septembre octobre novembre décembre".split()[day.month - 1]
    if not re.search(r"édition du 0?%d(er)? %s %d" % (day.day, month, day.year), text):
        return None
    found = re.search(r"static\.milibris\.com/thumbnail/issue/[0-9a-f-]{36}/front/catalog-cover-large\.jpeg", text)
    return found and "https://" + found.group(0)


def lorientlejour(day):
    text = page("https://www.lorientlejour.com/")
    if "Édition du " + day.strftime("%d.%m.%y") not in text:
        return None
    found = re.search(r"https://s\.lorientlejour\.com/storage/pdfs/\d{4}/\w+\.jpe?g", text)
    return found and found.group(0)


def kiosko(name, day):
    def look(date):
        url = "https://img.kiosko.net/%s/fr/%s.750.jpg" % (date.strftime("%Y/%m/%d"), name)
        with read(url, "HEAD") as answer:
            return url, answer.headers.get("Content-Type", ""), answer.headers.get("Content-Length")
    url, kind, size = look(day)
    if not kind.startswith("image/"):
        return None
    # Faute de nouvelle une, le site ressert parfois celle de la veille : une adresse vide la signale
    try:
        if look(day - datetime.timedelta(days=1))[2] == size:
            return ""
    except OSError:
        pass
    return url


def collect(today):
    tomorrow = today + datetime.timedelta(days=1)
    sources = {"lefigaro": lefigaro, "lorientlejour": lorientlejour}
    for paper, name in KIOSKO.items():
        sources[paper] = lambda day, name=name: kiosko(name, day)
    result = {}
    for paper, find in sources.items():
        for day in (today, tomorrow):
            try:
                src = find(day)
            except (OSError, ValueError) as error:
                print(paper, day, "illisible :", error)
                continue
            print(paper, day, src or "pas de une")
            if src is not None:
                result.setdefault(paper, {})[day.isoformat()] = src
    return result


if __name__ == "__main__":
    target = sys.argv[1]
    found = collect(datetime.datetime.now(ZoneInfo("Europe/Paris")).date())
    try:
        with open(target, encoding="utf-8") as file:
            known = json.load(file)
    except (OSError, ValueError):
        known = {}
    # Une panne passagère n'efface pas ce qui a déjà été trouvé pour ces deux jours
    today = datetime.datetime.now(ZoneInfo("Europe/Paris")).date().isoformat()
    for paper, days in known.items():
        for day, src in days.items():
            if day >= today:
                found.setdefault(paper, {}).setdefault(day, src)
    with open(target, "w", encoding="utf-8") as file:
        json.dump(found, file, ensure_ascii=False, indent=1, sort_keys=True)
        file.write("\n")
