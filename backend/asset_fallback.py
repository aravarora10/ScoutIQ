"""Check in-batch Commons categories. Accept only explicit depicts statements."""
import json
from collect_assets import BATCH, CACHE, query, pilot, groups, save, rights, acquire, file_metadata, reusable


def categories(batch):
    pages = {}
    for identity, record in batch.items():
        if record['status'] != 'no_photo' or record.get('category_checked'):
            continue
        candidate = record['candidates'][0]
        category = record.get('commons_category') or candidate['label']
        result = query(pilot.COMMONS_API, action='query',list='categorymembers',
                       cmtitle='Category:'+category, cmtype='file', cmlimit=20)
        for f in result['query']['categorymembers']:
            if f['title'].lower().endswith(('.png','.jpg','.jpeg')):
                pages['M'+str(f['pageid'])]=(identity,f['title'][5:])
        record['checked_category']=category
        save(BATCH,batch)
    for chunk in groups(pages,35):
        entities=query(pilot.COMMONS_API,action='wbgetentities',ids='|'.join(chunk),props='claims')
        for mid,e in entities['entities'].items():
            identity,title=pages[mid]
            r=batch[identity]
            subjects=[s['mainsnak']['datavalue']['value'].get('id')
                      for s in e.get('statements',e.get('claims',{})).get('P180',[])
                      if s.get('rank')!='deprecated' and 'datavalue' in s['mainsnak']]
            candidate=r['candidates'][0]
            if subjects==[candidate['qid']]:
                candidate['files'].append(title)
                r['status']='matched'
                r.setdefault('depicts',{})[title]=mid
        save(BATCH,batch)
    for r in batch.values():
        if 'checked_category' in r:
            r['category_checked']=True
    save(BATCH,batch)
    rights(batch)
    acquire(batch)


def enlarge(batch):
    # Re-encode action shots from larger Commons thumbnails for CSS framing.
    for r in batch.values():
        if r['player'] != 'Antony' or r.get('large_source'):
            continue
        old=r['asset']
        updated=dict(file_metadata([old['title']],1280))[old['title']]
        if reusable(updated) and updated['source_sha1']==old['source_sha1'] and updated['width']>old['width']:
            r.update(asset=updated,status='ready',large_source=True)
    save(BATCH,batch)
    acquire(batch)


if __name__ == '__main__':
    data=json.loads(BATCH.read_text())
    assert len(data)==250
    enlarge(data)
    categories(data)
