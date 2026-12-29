"""What already gets watched for a search: ytsearch.py NAME "query" ["query" ...]  (top titles by views, last 30 days)"""
import sys, urllib.parse, datetime
sys.path.insert(0, __file__.rsplit('/', 1)[0]); import ytpush as y
a = y.access(sys.argv[1])
after = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=30)).strftime('%Y-%m-%dT%H:%M:%SZ')
for q in sys.argv[2:]:
    p = dict(part='snippet', q=q, type='video', maxResults=10, order='relevance', publishedAfter=after, relevanceLanguage='en', regionCode='US')
    ids = [i['id']['videoId'] for i in y.call(f"{y.API}/search?" + urllib.parse.urlencode(p), headers=a)[2]['items']]
    items = y.call(f"{y.API}/videos?part=snippet,statistics&id={','.join(ids)}", headers=a)[2]['items']
    print('\n##', q)
    for v in sorted(items, key=lambda v: -int(v['statistics'].get('viewCount', 0)))[:7]:
        print(f"{int(v['statistics'].get('viewCount', 0)):>9}  {v['snippet']['title']}")
