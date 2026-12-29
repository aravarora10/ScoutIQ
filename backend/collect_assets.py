"""Offline-only 2025/26 asset collection. Network stages require explicit approval.
Run from root using the project venv. Set SCOUTIQ_CONTACT for network stages.
"""
import hashlib
import json
import os
import re
import sys
import time
from pathlib import Path
from urllib.parse import urlencode, unquote, urlsplit
import fetch_player_photos_pilot as pilot

ROOT = pilot.ROOT_DIR
META = ROOT / 'data/metadata'
PUBLIC = ROOT / 'frontend/public'
CACHE = ROOT / 'data/asset-cache'
BATCH = META / 'batch250.json'
AUDIT = META / 'club_audit.json'
NATIONS = json.loads(pilot.NATIONS_META_PATH.read_text())
PICKS = ['Phil Foden', 'Rodri', 'Khvicha Kvaratskhelia', 'Désiré Doué', 'Antony',
         'Jamal Musiala', 'Bradley Barcola', 'Bukayo Saka', 'Mohamed Salah',
         'Harry Kane', 'Kevin De Bruyne', 'Lamine Yamal', 'Kylian Mbappé',
         'Vinicius Júnior', 'Erling Haaland', 'Jude Bellingham', 'Antoine Griezmann']
CLUB_PAGES = [
'Arsenal F.C.|Aston Villa F.C.|AFC Bournemouth|Brentford F.C.|Brighton & Hove Albion F.C.|Burnley F.C.|Chelsea F.C.|Crystal Palace F.C.|Everton F.C.|Fulham F.C.|Leeds United F.C.|Liverpool F.C.|Manchester City F.C.|Manchester United F.C.|Newcastle United F.C.|Nottingham Forest F.C.|Sunderland A.F.C.|Tottenham Hotspur F.C.|West Ham United F.C.|Wolverhampton Wanderers F.C.',
'Deportivo Alavés|Athletic Bilbao|Atlético Madrid|FC Barcelona|RC Celta de Vigo|Elche CF|RCD Espanyol|Getafe CF|Girona FC|Levante UD|RCD Mallorca|CA Osasuna|Real Oviedo|Rayo Vallecano|Real Betis|Real Madrid CF|Real Sociedad|Sevilla FC|Valencia CF|Villarreal CF',
'Angers SCO|AJ Auxerre|Stade Brestois 29|Le Havre AC|RC Lens|Lille OSC|FC Lorient|Olympique Lyonnais|Olympique de Marseille|FC Metz|AS Monaco FC|FC Nantes|OGC Nice|Paris Saint-Germain FC|Paris FC|Stade Rennais FC|RC Strasbourg Alsace|Toulouse FC',
'FC Augsburg|FC Bayern Munich|Borussia Dortmund|Eintracht Frankfurt|SC Freiburg|Borussia Mönchengladbach|Hamburger SV|1. FC Heidenheim|TSG 1899 Hoffenheim|1. FC Köln|Bayer 04 Leverkusen|1. FSV Mainz 05|RB Leipzig|FC St. Pauli|VfB Stuttgart|1. FC Union Berlin|SV Werder Bremen|VfL Wolfsburg',
'Atalanta BC|Bologna FC 1909|Cagliari Calcio|Como 1907|US Cremonese|ACF Fiorentina|Genoa CFC|Hellas Verona FC|Inter Milan|Juventus FC|SS Lazio|US Lecce|AC Milan|SSC Napoli|Parma Calcio 1913|Pisa SC|AS Roma|US Sassuolo Calcio|Torino FC|Udinese Calcio'
]


def save(path, obj):
    tmp = path.with_suffix('.tmp')
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + '\n')
    tmp.replace(path)


def key(row):
    return f'{int(row.ss_player_id)}|{int(row.born)}|{row.nation}|{row.player}'


def seed():
    if BATCH.exists() or AUDIT.exists():
        raise FileExistsError('Batch frozen. Use resume stages.')
    df = pilot.pd.read_csv(pilot.DATA_PATH)
    df = df[(df.season == 2526) & (df.ss_minutesPlayed >= 630)].copy()
    df['key'] = df.apply(key, axis=1)
    clubs, batch = {}, {}
    old = {f"{r['ss_player_id']}|{r['born']}|{r['nation']}|{r['player']}": r
           for r in json.loads(pilot.PILOT_REPORT_PATH.read_text())['records']}
    for (league, group), pages in zip(df.groupby('league'), CLUB_PAGES, strict=True):
        for team, page in zip(group.team.unique(), pages.split('|'), strict=True):
            clubs[team] = dict(page=page, league=league, status='pending',
                               copyright='unverified', trademark='no clearance established')
        start = len(batch)
        def add(rows, count, reason):
            for row in rows.itertuples():
                if count <= 0 or len(batch) == start + 50:
                    break
                if row.key in batch:
                    continue
                batch[row.key] = dict(player=row.player, born=int(row.born), nation=row.nation,
                    team=row.team, league=league, selection=reason, status='pending')
                count -= 1
        add(group[group.player.isin(PICKS)], 50, 'priority')
        add(group[group.key.isin(old)], 50, 'pilot')
        add(group.sort_values(['fifa_overall_rating','ss_rating'], ascending=False), 19, 'established')
        add(group[group.age <= 21].nlargest(40, 'ss_rating'), 7, 'prospect')
        add(group.nlargest(100, 'ss_minutesPlayed'), 50, 'regular')
    assert len(batch) == 250 and len(clubs) == 96 and set(old) <= batch.keys()
    assert set(PICKS[:7]) <= {r['player'] for r in batch.values()}
    save(BATCH, batch)
    save(AUDIT, clubs)

ALIASES = {
    'Tete Morente': ['José Antonio Morente Oliva'],
    'Arda Güler': ['Αrda Güler'], 'Julio Enciso': ['Julio César Enciso'],
    'Johan Vásquez': ['Johan Vázquez'], 'Orri Steinn Óskarsson': ['Orri Óskarsson'],
    'Sergio Herrera': ['Sergio Herrera Pirón'],
    'Antony': ['Antony dos Santos', 'Antony Matheus dos Santos'],
    'Rodri': ['Rodrigo Hernández', 'Rodrigo Hernández Cascante'],
    'Alisson': ['Alisson Becker'], 'Pedri': ['Pedro González López'],
    'Raphinha': ['Raphael Dias Belloli'], 'Vinicius Júnior': ['Vinícius Júnior'],
    'Marquinhos': ['Marcos Aoás Corrêa'], 'Rodrygo': ['Rodrygo Goes'],
    'Aleksandar Pavlovic': ['Aleksandar Pavlović'], 'Mateus Mane': ['Mateus Mané'],
    'Đorđe Petrović': ['Djordje Petrovic'], 'Nicolás Paz': ['Nico Paz'],
    'Abdulai Juma Bah': ['Juma Bah'],
    'Kaishū Sano': ['Kaishu Sano'], 'Khvicha Kvaratskhelia': ['ხვიჩა კვარაცხელია'],
}


def norm(name):
    text = pilot.strip_accents(name).translate(str.maketrans({'ø':'o','đ':'dj','ł':'l','ß':'ss','ð':'d'}))
    return re.sub(r'[^\w]', '', text)


def fetch(url):
    contact = os.environ.get('SCOUTIQ_CONTACT', '')
    if not contact or any(c in contact for c in '\r\n'):
        raise ValueError('Set SCOUTIQ_CONTACT to the approved public contact')
    pilot.USER_AGENT = f'ScoutIQAssetBot/1.0 ({contact}; offline football image research)'
    parsed = urlsplit(url)
    if parsed.scheme != 'https' or parsed.hostname not in {
            'query.wikidata.org','www.wikidata.org','commons.wikimedia.org',
            'thumb.wikimedia.org','upload.wikimedia.org'}:
        raise ValueError('Unexpected host')
    time.sleep(0.65)
    return pilot.download(url)


def query(endpoint, **params):
    url = endpoint + '?' + urlencode(dict(params, format='json'))
    path = CACHE / (hashlib.sha256(url.encode()).hexdigest()+'.json')
    if not path.exists():
        result = json.loads(fetch(url))
        if 'error' in result:
            raise ValueError(result['error']['code'])
        save(path, result)
    return json.loads(path.read_text())


def sparql(q):
    data = query(pilot.WIKIDATA_SPARQL, query=q)
    return [{k:v['value'] for k,v in row.items()} for row in data['results']['bindings']]


def groups(values, size=20):
    values = list(values)
    for i in range(0, len(values), size):
        yield values[i:i+size]


def titles(labels):
    return ' '.join(json.dumps(x, ensure_ascii=False)+'@en' for x in sorted(set(labels)))


def photo_rows(names, prop):
    return sparql('''SELECT DISTINCT ?name ?item ?itemLabel ?dob ?countryLabel ?image WHERE {
      VALUES ?name { %s }
      ?item %s ?name; wdt:P106 wd:Q937857; wdt:P569 ?dob; wdt:P27 ?country.
      OPTIONAL { ?item wdt:P18 ?image }
      SERVICE wikibase:label { bd:serviceParam wikibase:language "en". }
    }''' % (titles(names), prop))


def variants(name):
    return {name, pilot.strip_accents(name).title(), *ALIASES.get(name, [])}


def match(record, rows):
    names = {norm(n) for n in variants(record['player'])}
    countries = {norm(n) for n in [NATIONS[record['nation']]['name'],
                 *pilot.EXTRA_NATIONALITY_ALIASES.get(record['nation'], [])]}
    hits = {}
    for row in rows:
        if (norm(row['name']) not in names or row['dob'][:4] != str(record['born'])
                or norm(row['countryLabel']) not in countries):
            continue
        qid = row['item'].split('/')[-1]
        hit = hits.setdefault(qid, dict(qid=qid, label=row['itemLabel'], matched=row['name'],
            year=record['born'], country=row['countryLabel'], occupation='Q937857', files=[]))
        if 'image' in row:
            file = unquote(row['image'].split('/')[-1]).replace('_',' ')
            if file not in hit['files']:
                hit['files'].append(file)
    record['candidates'] = list(hits.values())
    if len(hits) != 1:
        record['status'] = 'ambiguous' if hits else 'unresolved'
    else:
        hit = next(iter(hits.values()))
        record['status'] = 'matched' if hit['files'] else 'no_photo'


def identify(batch):
    for prop, state in [('rdfs:label','pending'), ('skos:altLabel','unresolved')]:
        for chunk in groups([r for r in batch.values() if r['status']==state]):
            rows = photo_rows([v for r in chunk for v in variants(r['player'])], prop)
            for r in chunk:
                match(r,rows)
                r['method'] = prop
            save(BATCH,batch)
            print(prop, sum(r['status']=='matched' for r in batch.values()), flush=True)


def club_lookup(clubs):
    for chunk in groups([t for t,c in clubs.items() if c["status"]=="pending"]):
        pages = {clubs[t]['page'].replace(' ','_'):t for t in chunk}
        urls = ' '.join('<https://en.wikipedia.org/wiki/'+s+'>' for s in pages)
        rows = sparql('''SELECT ?page ?item ?itemLabel ?logo WHERE {
          VALUES ?page { %s } ?page schema:about ?item.
          OPTIONAL { ?item wdt:P154 ?logo }
          SERVICE wikibase:label { bd:serviceParam wikibase:language "en". }
        }''' % urls)
        for t in chunk:
            clubs[t].update(status='unresolved_page', files=[])
        for row in rows:
            club = clubs[pages[unquote(row['page'].split('/')[-1])]]
            club.update(qid=row['item'].split('/')[-1], label=row['itemLabel'], status='no_logo')
            if 'logo' in row:
                club['files'].append(unquote(row['logo'].split('/')[-1]).replace('_',' '))
                club['status']='candidate'
        save(AUDIT, clubs)


def run(stage):
    CACHE.mkdir(exist_ok=True)
    batch = json.loads(BATCH.read_text())
    clubs = json.loads(AUDIT.read_text())
    assert len(batch)==250 and len(clubs)==96
    if stage == 'identify':
        identify(batch)
        club_lookup(clubs)
    else:
        process(stage, batch, clubs)


def file_metadata(files, size):
    for chunk in groups(sorted(set(files)), 15):
        result = query(pilot.COMMONS_API,action='query',titles='|'.join('File:'+f for f in chunk),
            prop='imageinfo', iiprop='url|size|sha1|extmetadata|timestamp', iiurlwidth=size)
        for page in result['query']['pages'].values():
            if not page.get('imageinfo'):
                continue
            info = page['imageinfo'][0]
            ext = info.get('extmetadata', {})
            def value(field):
                return pilot._strip_html(ext.get(field, {}).get('value',''))
            yield page['title'][5:], dict(title=page['title'][5:], source_page_url=info['descriptionurl'],
                attribution=value('Artist'), credit=value('Attribution') or value('Credit')[:500],
                license=value('LicenseShortName'), restrictions=value('Restrictions'),
                license_url=value('LicenseUrl').replace('http://creativecommons.org/', 'https://creativecommons.org/').removesuffix('/deed.en'),
                image_url=info.get('thumburl',info['url']), timestamp=info.get('timestamp'),
                source_sha1=info.get('sha1'), width=info.get('thumbwidth',info['width']),
                height=info.get('thumbheight',info['height']))


def reusable(asset):
    if pilot.reusable(asset):
        return True
    if asset.get('license') == 'CC BY-SA 3.0 at' and asset.get('license_url','').rstrip('/') == 'https://creativecommons.org/licenses/by-sa/3.0/at':
        return pilot.reusable(dict(asset, license='CC BY-SA 3.0', license_url='https://creativecommons.org/licenses/by-sa/3.0'))
    return False


def rights(batch):
    pending = [r for r in batch.values() if r['status']=='matched']
    by_file = dict(file_metadata([f for r in pending for f in r['candidates'][0]['files']],500))
    for r in pending:
        candidates = [by_file[f] for f in r['candidates'][0]['files'] if f in by_file]
        r['status']='review_rights'
        for asset in sorted(candidates, key=lambda a: ('cropped' not in a['title'].lower(), a['width']>a['height'])):
            if reusable(asset) and min(asset['width'],asset['height'])>=220:
                r.update(status='ready', asset=asset)
                break
        if r['status']=='review_rights':
            r['held'] = candidates
    save(BATCH,batch)


def audit(clubs):
    old = json.loads((META/'clubs_meta.json').read_text())
    for team,club in clubs.items():
        if old[team]['source']:
            title=unquote(old[team]['source'].split('File:')[-1]).replace('_',' ')
            if title not in club['files']:
                club['files'].append(title)
    by_file = dict(file_metadata([f for c in clubs.values() for f in c['files']],120))
    for club in clubs.values():
        club['evidence']=[by_file[f] for f in club['files'] if f in by_file]
        if club['evidence']:
            club['copyright'] = sorted({a['license'] or 'unknown' for a in club['evidence']})
            club['status']='hold_for_clearance'
        club['trademark'] = 'No permission documented. No endorsement or trademark licence inferred.'
    save(AUDIT,clubs)


def acquire(batch):
    from PIL import Image, ImageOps
    old = json.loads(pilot.PLAYERS_META_PATH.read_text())['players']
    for i,(identity,record) in enumerate(batch.items()):
        if record['status'] not in {'ready','retry'}:
            continue
        asset=record['asset']
        path=CACHE/(asset['source_sha1']+'-'+str(asset['width'])+'.source' if record.get('large_source') else asset['source_sha1']+'.source')
        prior = old.get(identity.split('|')[0])
        if prior and prior['source_page_url']==asset['source_page_url']:
            source = ROOT / 'data/pilot-assets' / prior['image_url'].lstrip('/')
            if source.exists():
                with Image.open(source) as im:
                    if im.width >= asset['width']:
                        path = source
        record['attempts']=record.get('attempts',0)+1
        record['last_attempt']=int(time.time())
        save(BATCH,batch)
        try:
            if not path.exists():
                content=fetch(asset['image_url'])
                tmp=path.with_suffix('.part')
                tmp.write_bytes(content)
                with Image.open(tmp,formats=['JPEG','PNG','WEBP']) as img:
                    img.verify()
                tmp.replace(path)
            with Image.open(path) as img:
                rgb=ImageOps.exif_transpose(img).convert('RGB')
                rgb.thumbnail((1280,1280) if record.get('large_source') else (600,900),Image.Resampling.LANCZOS)
                filename=hashlib.sha256(identity.encode()).hexdigest()[:20]+'.webp'
                out=CACHE/filename
                rgb.save(out,'WEBP',quality=87,method=5)
                record.update(status='review', filename=filename, dimensions=list(rgb.size),
                    sha256=hashlib.sha256(out.read_bytes()).hexdigest(), bytes=out.stat().st_size,
                    modification='Resized and converted to WebP. Displayed in a cropped frame.')
        except Exception as exc:
            record.update(status='retry',error=type(exc).__name__)
        save(BATCH,batch)
        print(i,record['player'],record['status'],flush=True)


def process(stage,batch,clubs):
    if stage=='supplement':
        supplement(batch,clubs)
        rights(batch)
        audit(clubs)
        acquire(batch)
    elif stage=='rights':
        rights(batch)
        audit(clubs)
    elif stage=='acquire':
        acquire(batch)
    elif stage=='audit':
        audit(clubs)
    elif stage=='publish':
        publish(batch)
    else:
        raise ValueError(stage)


def publish(batch):
    """Only ship approved renders, with a compact credit index for the UI."""
    import shutil
    index = {}
    for identity,record in batch.items():
        if record['status']!='approved':
            continue
        asset=record['asset']
        if (not reusable(asset) or len(record['candidates']) != 1
                or not record.get('visual_review', {}).get('reviewer')
                or record['visual_review']['sha256'] != record['sha256']
                or (' ' not in record['player'] and not record.get('club_evidence'))):
            raise ValueError(identity)
        filename=hashlib.sha256(identity.encode()).hexdigest()[:20]+'.webp'
        path=CACHE/filename
        if not path.exists():
            path=PUBLIC/'photos'/filename
        if hashlib.sha256(path.read_bytes()).hexdigest()!=record['sha256']:
            raise ValueError('File changed after review')
        dest=PUBLIC/'photos'/filename
        if not dest.exists() or dest.read_bytes()!=path.read_bytes():
            shutil.copyfile(path,dest)
        index[identity]=dict(image_url='/photos/'+filename, modification=record['modification'],
            framing=record.get('framing'),
            **{k:asset[k] for k in ['source_page_url','license','license_url','attribution','title','credit']})
    # Quarantine a previously published render if review status changes.
    previous = META/'photo_index.json'
    if previous.exists():
        for key, entry in json.loads(previous.read_text()).items():
            name=hashlib.sha256(key.encode()).hexdigest()[:20]+'.webp'
            file=PUBLIC/'photos'/name
            if key not in index and file.exists() and entry['image_url']=='/photos/'+name:
                file.replace(CACHE/('withdrawn-'+name))
    save(previous,index)


def sheet(batch):
    from PIL import Image, ImageDraw
    items=list(batch.values())
    for start in range(0,len(items),50):
        grid=Image.new('RGB',(1000,650),'#191919')
        draw=ImageDraw.Draw(grid)
        for n,r in enumerate(items[start:start+50]):
            x,y=n%10*100,n//10*130
            if 'filename' in r:
                path=CACHE/r['filename']
                if not path.exists():
                    path=PUBLIC/'photos'/r['filename']
                if not path.exists():
                    continue
                with Image.open(path) as im:
                    im.thumbnail((99,110))
                    grid.paste(im,(x,y))
            draw.text((x,y+111),str(n+start)+' '+r['player'][:12],fill='white')
        grid.save(CACHE/f'review-{start}.jpg',quality=88)


def supplement(batch, clubs):
    checks=json.loads((CACHE/'checks.json').read_text())
    extra=json.loads((CACHE/'extra.json').read_text())
    for r in batch.values():
        name=r['player']
        club_id=clubs[r['team']]['qid']
        linked={b['item'].split('/')[-1] for b in checks.get(name,[])
                if b.get('club','').endswith('/'+club_id)}
        if r['status']=='ambiguous':
            keep=[c for c in r['candidates'] if c['qid'] in linked]
            if len(keep)==1:
                r['alternatives']=r['candidates']
                r['candidates']=keep
                r['method']='unique name, year and nationality candidate with P54 club'
                r['status']='matched' if keep[0]['files'] else 'no_photo'
        if r['status']=='unresolved':
            rows=[]
            for b in extra.get(name,[]):
                if norm(b['itemLabel']) not in {norm(v) for v in variants(name)}:
                    continue
                for field in ['countryLabel','sportLabel']:
                    country=b.get(field,'')
                    if country=='Republic of Ireland':
                        country='Ireland'
                    rows.append(dict(b,name=b['itemLabel'],countryLabel=country))
            match(r,rows)
            r['method']='Wikidata search + P106, P569 and citizenship or sporting nationality'
        if r.get('candidates') and r['candidates'][0]['qid'] in linked:
            r['club_evidence']=club_id
        if r['status']=='review_rights' and any(reusable(a) for a in r['held']):
            r['status']='matched'
    save(BATCH,batch)


if __name__ == '__main__':
    if sys.argv[1]=='sheet':
        sheet(json.loads(BATCH.read_text()))
    else:
        run(sys.argv[1])
