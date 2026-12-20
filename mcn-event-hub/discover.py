"""Daily public-source discovery of event pages with schema.org Event JSON-LD.

Uses optional Brave Web Search API key. Newly discovered candidates go into a
review queue. Only explicitly approved, verified events go into the live feed.
Respect robots.txt, avoid protected/private pages, and don't scrape social login walls.
"""
import json, os, re, time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser
import requests
from bs4 import BeautifulSoup
from dateutil.parser import parse as parse_date

ROOT = Path(__file__).resolve().parent
DATA = ROOT / 'data'
NOW = datetime.now(timezone.utc)
SEARCHES = [
    'Missouri cannabis industry events conference networking {year}',
    'Missouri cannabis community event education {year}',
    'Missouri cannabis microbusiness event {year}',
    'Kansas City Missouri cannabis event {year}',
    'St Louis Missouri cannabis industry event {year}',
    'Springfield Missouri cannabis event {year}',
    'Columbia Missouri cannabis event {year}',
]
UA = 'MCNEventDirectory/1.0 (public-event-discovery; contact: events@missouricannabisnetwork.com)'
SESSION = requests.Session()
SESSION.headers.update({'User-Agent': UA})
ROBOTS = {}

def allowed(url):
    p = urlparse(url)
    if p.scheme != 'https' or not p.netloc:
        return False
    host = p.netloc.lower()
    if any(s in host for s in ['facebook.com', 'instagram.com', 'tiktok.com', 'x.com', 'twitter.com']):
        return False
    origin = f'{p.scheme}://{p.netloc}'
    if origin not in ROBOTS:
        rp = RobotFileParser()
        rp.set_url(origin + '/robots.txt')
        try:
            rp.read()
            ROBOTS[origin] = rp
        except Exception:
            return False  # fail closed if permissions cannot be checked
    return ROBOTS[origin].can_fetch(UA, url)

def search_urls(key):
    urls = set()
    if not key:
        print('BRAVE_SEARCH_API_KEY not configured; retaining existing feed.')
        return urls
    for template in SEARCHES:
        for year in (NOW.year, NOW.year + 1):
            query = template.format(year=year)
            try:
                r = SESSION.get('https://api.search.brave.com/res/v1/web/search',
                    headers={'X-Subscription-Token': key, 'Accept': 'application/json'},
                    params={'q': query, 'count': 20, 'country': 'us'}, timeout=20)
                r.raise_for_status()
                for row in r.json().get('web', {}).get('results', []):
                    url = row.get('url','')
                    if url.startswith('https://'):
                        urls.add(url.split('#')[0])
            except (requests.RequestException, ValueError) as e:
                print('Search failed:', str(e)[:150])
            time.sleep(1)
    return urls

def structured_events(url):
    if not allowed(url):
        return []
    try:
        r = SESSION.get(url, timeout=15, headers={'Accept':'text/html'})
        r.raise_for_status()
        if 'text/html' not in r.headers.get('Content-Type','') or len(r.content)>2_000_000:
            return []
        soup = BeautifulSoup(r.text, 'html.parser')
        out = []
        for script in soup.find_all('script', type='application/ld+json'):
            try: obj = json.loads(script.string or script.get_text())
            except (ValueError, TypeError): continue
            def walk(o):
                if isinstance(o, list):
                    for x in o: yield from walk(x)
                elif isinstance(o, dict):
                    types=o.get('@type',[])
                    if isinstance(types,str): types=[types]
                    if any(t in ('Event','BusinessEvent','EducationEvent','Festival','SocialEvent') for t in types):
                        yield o
                    for k in ('@graph','mainEntity','itemListElement'):
                        if k in o: yield from walk(o[k])
            out.extend(walk(obj))
        return out
    except (requests.RequestException, ValueError) as e:
        print('Page skipped:', url, str(e)[:100])
        return []

def normalize(o,url):
    loc=o.get('location') or {}
    if isinstance(loc,list): loc=loc[0] if loc else {}
    if isinstance(loc,str): loc={'name':loc}
    addr=loc.get('address') or {}
    if isinstance(addr,str): addr={'streetAddress':addr}
    state=str(addr.get('addressRegion','')).strip().lower()
    region_ok=state in ('mo','missouri')
    location_text=' '.join(str(v) for v in [loc.get('name',''),*addr.values()]).lower()
    # Require explicitly tagged MO or Missouri in structured location fields.
    if not region_ok and not re.search(r'\bmissouri\b|\bmo\s*\d{5}\b',location_text):
        return None
    title=str(o.get('name') or '').strip()
    start=str(o.get('startDate') or '')
    try: when=parse_date(start)
    except (ValueError,TypeError,OverflowError):return None
    if not title or when.date()<NOW.date(): return None
    text=(title+' '+str(o.get('description',''))).lower()
    if not any(t in text for t in ('cannabis','marijuana','dispensary','hemp','microbusiness','cannabinoid','canna')):
        return None
    organizer=o.get('organizer') or {}
    if isinstance(organizer,list): organizer=organizer[0] if organizer else {}
    if isinstance(organizer,str): organizer={'name':organizer}
    city=str(addr.get('addressLocality') or '').strip()
    categories={'Microbusiness':['microbusiness','micro-license','micro license'], 'Industry':['industry','conference','expo','networking','trade show'], 'Education':['education','workshop','training','seminar'], 'Advocacy':['advocacy','legislative','policy'], 'Patient':['patient','medical'], 'Community':['community','festival','fundraiser']}
    category=next((k for k,terms in categories.items() if any(term in text for term in terms)),'Commercial')
    city_low=city.lower()
    metro={'Kansas City':['kansas city','independence','gladstone','lees summit','blue springs','liberty'], 'St. Louis':['st. louis','saint louis','st louis','chesterfield','florissant','st. charles','saint charles'], 'Springfield':['springfield'], 'Columbia':['columbia']}
    region=next((k for k,v in metro.items() if city_low in v),'Other Missouri')
    eurl=str(o.get('url') or url)
    if not eurl.startswith('https://'): eurl=url
    description=BeautifulSoup(str(o.get('description') or ''),'html.parser').get_text(' ',strip=True)[:600]
    import hashlib
    id_=hashlib.sha256((title.lower()+'|'+start[:10]+'|'+city_low).encode()).hexdigest()[:20]
    return dict(id=id_,title=title[:180],start=start,end=str(o.get('endDate') or ''),city=city,state='MO',venue=str(loc.get('name') or '')[:160],region=region,category=category,sector='Microbusiness' if category=='Microbusiness' else 'Independent',organizer=str(organizer.get('name') or '')[:160],description=description,url=eurl,source_url=url,status='pending',discovered_at=NOW.isoformat())

def read(path,default):
    try: return json.loads(path.read_text())
    except (OSError,ValueError):return default

def write(path,obj):
    path.write_text(json.dumps(obj,indent=2,ensure_ascii=False)+'\n')

def main():
    live_path=DATA/'events.json'
    review_path=DATA/'review-queue.json'
    live=read(live_path,{'updated_at':None,'events':[]})
    queue=read(review_path,{'updated_at':None,'events':[]})
    existing={e['id']:e for e in live.get('events',[])+queue.get('events',[]) if 'id' in e}
    found=0
    for url in sorted(search_urls(os.environ.get('BRAVE_SEARCH_API_KEY'))):
        for raw in structured_events(url):
            event=normalize(raw,url)
            if not event or event['id'] in existing:continue
            existing[event['id']]=event
            queue.setdefault('events',[]).append(event)
            found+=1
        time.sleep(.7)
    # No automatic public posting: manually verify against the organizer before approving.
    queue['events']=[e for e in queue.get('events',[]) if e.get('status')=='pending' and e.get('start','')[:10]>=NOW.date().isoformat()]
    live['events']=[e for e in live.get('events',[]) if e.get('status')=='verified' and e.get('start','')[:10]>=NOW.date().isoformat()]
    queue['updated_at']=NOW.isoformat()
    live['updated_at']=NOW.isoformat()
    write(review_path,queue)
    write(live_path,live)
    print(f'New candidates awaiting review: {found}; published: {len(live["events"])}')

if __name__=='__main__':main()
