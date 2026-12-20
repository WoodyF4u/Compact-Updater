#!/usr/bin/env python3
"""Maakt het releasepakket van de uitbreiding Updates.

Wordt aangeroepen door .github/workflows/release.yml zodra er een release
gepubliceerd wordt met een tag als uitbreiding-v1.2.3. Doet drie dingen:
  1. het versienummer uit de tag invullen in uitbreiding_versie.php;
  2. uitbreiding-updates.zip maken (alleen de map uitbreidingen/updates);
  3. uitbreiding.json bijwerken: versie, datum, downloadlink, sha256 en de
     wijzigingen (de regels uit de beschrijving van de release die met
     "-", "*" of "•" beginnen).

uitbreiding.json blijft onder de 400 tekens: versies 1.0.0 tot en met 1.0.3
van de uitbreiding bewaren het hele bestand in een instelling van hooguit
500 tekens. Zo nodig worden de wijzigingen ingekort of weggelaten.

Invoer via omgevingsvariabelen: TAG, REPO (eigenaar/naam), BESCHRIJVING.
Draait ook lokaal, om te testen.
"""
import hashlib
import json
import os
import re
import sys
import zipfile
from datetime import datetime, timezone

MAP = 'uitbreidingen/updates'
VERSIEBESTAND = MAP + '/uitbreiding_versie.php'
ZIP = 'uitbreiding-updates.zip'
MAX_TEKENS = 400

tag = os.environ.get('TAG', '').strip()
repo = os.environ.get('REPO', '').strip()
beschrijving = os.environ.get('BESCHRIJVING', '')

m = re.fullmatch(r'uitbreiding-v(\d+\.\d+\.\d+)', tag)
if not m:
    print(f'::error::De tag moet de vorm uitbreiding-v1.2.3 hebben (nu: "{tag}"). '
          'Releases van de plugin (v1.2.3) horen niet bij deze workflow.')
    sys.exit(1)
versie = m.group(1)

# 1. Versienummer invullen.
with open(VERSIEBESTAND, encoding='utf-8') as f:
    inhoud = f.read()
nieuw, aantal = re.subn(r"const UPDATES_UITBREIDING_VERSIE = '[^']*';",
                        f"const UPDATES_UITBREIDING_VERSIE = '{versie}';", inhoud)
if aantal != 1:
    print(f'::error::In {VERSIEBESTAND} staat geen regel met UPDATES_UITBREIDING_VERSIE.')
    sys.exit(1)
with open(VERSIEBESTAND, 'w', encoding='utf-8', newline='\n') as f:
    f.write(nieuw)

# 2. De zip: alleen uitbreidingen/updates (met de plugin erin), met de mappen erbij.
if os.path.exists(ZIP):
    os.remove(ZIP)
with zipfile.ZipFile(ZIP, 'w', zipfile.ZIP_DEFLATED) as z:
    z.write('uitbreidingen', 'uitbreidingen/')
    for root, dirs, files in os.walk(MAP):
        dirs.sort()
        z.write(root, root + '/')
        for naam in sorted(files):
            if naam in ('.DS_Store', 'Thumbs.db'):
                continue
            pad = os.path.join(root, naam)
            z.write(pad, pad)
with open(ZIP, 'rb') as f:
    sha = hashlib.sha256(f.read()).hexdigest()

# 3. uitbreiding.json.
wijzigingen = []
for regel in beschrijving.replace('\r', '').split('\n'):
    regel = regel.strip()
    if regel[:1] in ('-', '*', '•'):
        tekst = regel[1:].strip()
        if tekst:
            wijzigingen.append(tekst if len(tekst) <= 60 else tekst[:59].rstrip() + '…')
if not wijzigingen:
    wijzigingen = [f'Versie {versie}']
wijzigingen = wijzigingen[:3]


def maak_json(lijst):
    manifest = {
        'versie': versie,
        'datum': datetime.now(timezone.utc).strftime('%Y-%m-%d'),
        'download': f'https://github.com/{repo}/releases/download/{tag}/{ZIP}',
        'sha256': sha,
        'wijzigingen': lijst,
    }
    return json.dumps(manifest, ensure_ascii=False, indent=4) + '\n'


tekst = maak_json(wijzigingen)
while len(tekst) > MAX_TEKENS and len(wijzigingen) > 1:
    wijzigingen = wijzigingen[:-1]
    tekst = maak_json(wijzigingen)
if len(tekst) > MAX_TEKENS:
    tekst = maak_json([f'Versie {versie}'])
    print('::warning::De wijzigingen waren te lang voor uitbreiding.json; alleen het versienummer staat erin.')

with open('uitbreiding.json', 'w', encoding='utf-8', newline='\n') as f:
    f.write(tekst)

print(f'Versie {versie}: {ZIP} gemaakt (sha256 {sha}), uitbreiding.json bijgewerkt ({len(tekst)} tekens).')
