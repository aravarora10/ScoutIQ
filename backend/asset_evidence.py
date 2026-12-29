"""Secondary checks for the locked batch. Save evidence separately during downloads."""
import re
import sys
import json
from collect_assets import (query, pilot, sparql, norm, groups, titles, variants,
                            BATCH, AUDIT, CACHE, save)


def main():
    clubs=json.loads(AUDIT.read_text())
    batch=json.loads(BATCH.read_text())
    missing={c['page']:team for team,c in clubs.items() if not c.get('qid')}
    if missing:
        data=query(pilot.WIKIDATA_API, action='wbgetentities', sites='enwiki',
                   titles='|'.join(missing), props='sitelinks|labels', languages='en',sitefilter='enwiki')
        for qid,d in data['entities'].items():
            if 'sitelinks' in d:
                team=missing[d['sitelinks']['enwiki']['title']]
                clubs[team].update(qid=qid,label=d['labels']['en']['value'],status='no_logo')
                print(team,qid,clubs[team]['label'])
        save(AUDIT,clubs)
    people = [r for r in batch.values() if ' ' not in r['player'] or
              r['status'] in ('ambiguous','unresolved') or r['player'] in ('João Gomes','Phil Foden','Désiré Doué','Bradley Barcola','Jamal Musiala','Khvicha Kvaratskhelia')]
    results={}
    for chunk in groups(people,12):
        terms=[]
        for r in chunk:
            terms.extend(variants(r['player']))
        rows=sparql('''SELECT DISTINCT ?name ?item ?itemLabel ?dob ?countryLabel ?sportLabel ?image ?club WHERE {
          VALUES ?name { %s }
          ?item rdfs:label ?name; wdt:P106 wd:Q937857; wdt:P569 ?dob.
          OPTIONAL { ?item wdt:P27 ?country }
          OPTIONAL { ?item wdt:P1532 ?sport }
          OPTIONAL { ?item wdt:P18 ?image }
          OPTIONAL { VALUES ?club { %s } ?item wdt:P54 ?club }
          SERVICE wikibase:label { bd:serviceParam wikibase:language "en". }
        }''' % (titles(terms),' '.join('wd:'+clubs[r['team']]['qid'] for r in chunk if clubs[r['team']].get('qid'))))
        for r in chunk:
            n=r['player']
            matches=[b for b in rows if norm(b['name']) in {norm(x) for x in variants(n)} and b['dob'][:4]==str(r['born'])]
            results[n]=matches
            print(n,r['nation'],[(b['item'].split('/')[-1],b.get('countryLabel'),b.get('sportLabel'),b.get('club','').split('/')[-1]==clubs[r['team']].get('qid')) for b in matches][:5])
        save(CACHE/'checks.json',results)




def extra():
    clubs=json.loads(AUDIT.read_text())
    data=json.loads(BATCH.read_text())
    rows = sparql('''SELECT ?item ?logo WHERE { VALUES ?item { %s } ?item wdt:P154 ?logo }''' %
        ' '.join('wd:'+clubs[t]['qid'] for t in ['Brighton','Alavés','Atlético Madrid','Gladbach','Köln']))
    from urllib.parse import unquote
    for b in rows:
        club=next(c for c in clubs.values() if c['qid']==b['item'].split('/')[-1])
        name=unquote(b['logo'].split('/')[-1]).replace('_',' ')
        if name not in club['files']:
            club['files'].append(name)
    save(AUDIT,clubs)
    targets=[r for r in data.values() if r['player'] in ['Rodri','Rayan','Dodô','Rômulo','Vitor Reis','João Gomes','Bradley Barcola']]
    qids=[c['qid'] for r in targets for c in r['candidates']]
    rows=sparql('''SELECT ?item ?clubLabel WHERE { VALUES ?item { %s } ?item wdt:P54 ?club .
        SERVICE wikibase:label { bd:serviceParam wikibase:language "en". } }''' % ' '.join('wd:'+q for q in qids))
    for qid in qids:
        print(qid, [b['clubLabel'] for b in rows if b['item'].endswith('/'+qid)])
    save(CACHE/'membership.json',rows)
    found={}
    for r in data.values():
        if r['status']!='unresolved':
            continue
        name=r['player']
        search=query(pilot.WIKIDATA_API,action='wbsearchentities',search=name,language='en',type='item',limit=6)
        found[name]=[x['id'] for x in search.get('search',[]) if re.fullmatch('Q[0-9]+',x['id'])]
    for chunk in groups(found,7):
        qids = set(q for n in chunk for q in found[n])
        rows=sparql('''SELECT ?item ?itemLabel ?dob ?countryLabel ?sportLabel ?image WHERE {
            VALUES ?item { %s } ?item wdt:P106 wd:Q937857; wdt:P569 ?dob.
            OPTIONAL { ?item wdt:P27 ?country } OPTIONAL { ?item wdt:P1532 ?sport }
            OPTIONAL { ?item wdt:P18 ?image }
            SERVICE wikibase:label { bd:serviceParam wikibase:language "en". }
        }''' % ' '.join('wd:'+q for q in sorted(qids)))
        for name in chunk:
            r=next(v for v in data.values() if v['player']==name)
            found[name]=[b for b in rows if b['item'].split('/')[-1] in found[name] and b['dob'][:4]==str(r['born'])]
            print(name,[(b['itemLabel'], b.get('countryLabel'),b.get('sportLabel'),bool(b.get('image'))) for b in found[name]][:3])
    save(CACHE/'extra.json', found)




def reconcile():
    from collect_assets import rights, acquire
    clubs=json.loads(AUDIT.read_text())
    batch=json.loads(BATCH.read_text())
    extra=json.loads((CACHE/'extra.json').read_text())
    evidence=[c['qid'] for r in batch.values() if ' ' not in r['player'] or
              r['player'] in ['Phil Foden','Désiré Doué','Bradley Barcola','Jamal Musiala',
                              'Khvicha Kvaratskhelia','Kylian Mbappé','Vitor Reis','João Gomes']
              for c in r['candidates']]
    refs={}
    for group in groups(evidence):
        entities=query(pilot.WIKIDATA_API,action='wbgetentities',ids='|'.join(group),
                       props='claims|labels',languages='en')['entities']
        for q,v in entities.items():
            refs[q]=[a['mainsnak']['datavalue']['value']['id'] for a in v['claims'].get('P54',[])
                     if a['rank']!='deprecated' and 'datavalue' in a['mainsnak']]
    targets={}
    for ident,r in batch.items():
        if len(r['candidates'])==1 and clubs[r['team']]['qid'] in refs.get(r['candidates'][0]['qid'],[]):
            r['club_evidence']=clubs[r['team']]['qid']
        if r['status']=='unresolved':
            for b in extra.get(r['player'],[]):
                targets[b['item'].split('/')[-1]]=ident
        if r['status']=='no_photo' and 'checked_category' not in r:
            targets[r['candidates'][0]['qid']]=ident
    for group in groups(targets,10):
        result=query(pilot.WIKIDATA_API,action='wbgetentities',ids='|'.join(group),props='labels|aliases|sitelinks|claims',
                     languages='en|es|de|fr|it|pt',sitefilter='enwiki|eswiki|frwiki')
        for qid,d in result['entities'].items():
            r=batch[targets[qid]]
            def prop(p):
                return [v['mainsnak']['datavalue']['value'] for v in d['claims'].get(p,[])
                        if v['rank']!='deprecated' and 'datavalue' in v['mainsnak']]
            labels=[x['value'] for x in d.get('labels',{}).values()]
            labels += [a['value'] for group in d.get('aliases',{}).values() for a in group]
            labels += [x['title'] for x in d.get('sitelinks',{}).values()]
            if r['status']=='unresolved':
                print(qid,r['player'],labels[:3], [v['id'] for v in prop('P27')+prop('P1532')])
                names={norm(n) for n in variants(r['player'])}
                matched=next((n for n in labels if norm(n) in names),None)
                if not matched:
                    continue
                codes={'URU':'Q77','BFA':'Q965','CIV':'Q1008','FRA':'Q142','SRB':'Q403','MTN':'Q1025'}
                if (r['nation'] not in codes or codes[r['nation']] not in [v['id'] for v in prop('P27')+prop('P1532')]
                    or 'Q937857' not in [v['id'] for v in prop('P106')]
                    or {int(v['time'][1:5]) for v in prop('P569')} != {r['born']}):
                    continue
                r.update(method='Wikidata entity labels and aliases, P106, P569, P27 or P1532',
                         candidates=[dict(qid=qid,label=matched,country=codes[r['nation']],year=r['born'],occupation='Q937857',files=[])],
                         status='no_photo')
            if prop('P18'):
                r['candidates'][0]['files']=prop('P18')
                r['status']='matched'
                print('Recovered',r['player'])
            elif prop('P373'):
                r['commons_category']=prop('P373')[0]
    save(BATCH,batch)
    rights(batch)
    acquire(batch)


if __name__ == '__main__':
    if sys.argv[1] == 'reconcile':
        reconcile()
    elif sys.argv[1] == 'checks':
        main()
        extra()
