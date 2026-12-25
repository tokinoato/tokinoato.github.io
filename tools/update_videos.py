#!/usr/bin/env python3
"""YouTubeのチャンネルで公開した動画を、AI映像制作のページに並べ直す。
   1時間に1回、GitHub Actions（.github/workflows/videos.yml）が動かす。手で動かすとき： python3 tools/update_videos.py
   ・サイトに出るのは、チャンネルで公開した動画の全部（非公開・限定公開はYouTubeの一覧に出ないので並ばない）
   ・tools/videos_config.json の playlist_id に再生リストのIDを書くと、その再生リストに入れた動画だけになる
   ・YouTubeの一覧は新しい15本までしか返さないので、前に並べた動画は覚えておく（ai-movie/videos.json）。
     サイトから外したい動画は、videos.json のその行に "hide": true を足す
   ・取りに行けなかった日は、何も変えない
"""
import json, re, sys, html, time, urllib.request, xml.etree.ElementTree as ET
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
cfg = json.loads((ROOT/'tools/videos_config.json').read_text(encoding='utf-8'))
PAGE = ROOT/cfg['page']; DATA = ROOT/cfg['data']
NS = {'a': 'http://www.w3.org/2005/Atom', 'yt': 'http://www.youtube.com/xml/schemas/2015'}

def fetch():
    if len(sys.argv) > 2 and sys.argv[1] == '--from-file': return Path(sys.argv[2]).read_bytes()   # 試し用
    qs = []
    if cfg.get('playlist_id'): qs.append('playlist_id=' + cfg['playlist_id'])
    elif cfg.get('channel_id'):                       # チャンネルの一覧と、同じ中身の「アップロード」の一覧の2通りを試す
        qs += ['channel_id=' + cfg['channel_id'], 'playlist_id=UU' + cfg['channel_id'][2:]]
    else: print('チャンネルも再生リストも未設定（tools/videos_config.json）。何もしません'); return None
    for n in range(3):                                # YouTubeの一覧はときどき落ちるので、間をあけて3回まで
        for q in qs:
            try:
                with urllib.request.urlopen(urllib.request.Request('https://www.youtube.com/feeds/videos.xml?' + q, headers={'User-Agent': 'Mozilla/5.0 (compatible; tokinoato-site)'}), timeout=30) as r: return r.read()
            except Exception as e: print('取りに行けませんでした：', q.split('=')[0], e)
        time.sleep(20)
    return None

def short(t):                       # サイトに出す題は、最初の「｜」の前まで
    return re.split(r'[｜|]', t)[0].strip()

def main():
    if len(sys.argv) > 3 and sys.argv[1] == '--add':     # 手で1本足す： --add 動画ID "題名" 2026-12-25
        raw = ('<feed xmlns:yt="http://www.youtube.com/xml/schemas/2015" xmlns="http://www.w3.org/2005/Atom"><entry><yt:videoId>%s</yt:videoId><title>%s</title><published>%s</published></entry></feed>' % (sys.argv[2], html.escape(sys.argv[3]), sys.argv[4] if len(sys.argv) > 4 else '')).encode()
    else: raw = fetch()
    if raw is None: return
    try: feed = ET.fromstring(raw)
    except ET.ParseError as e: print('一覧が読めませんでした：', e); return
    old = json.loads(DATA.read_text(encoding='utf-8'))['videos'] if DATA.exists() else []
    by = {v['id']: v for v in old}
    for e in feed.findall('a:entry', NS):
        vid = (e.findtext('yt:videoId', '', NS) or '').strip()
        if not re.fullmatch(r'[A-Za-z0-9_-]{11}', vid): continue
        v = by.setdefault(vid, {'id': vid})
        v['title'] = (e.findtext('a:title', '', NS) or '').strip(); v['published'] = (e.findtext('a:published', '', NS) or '')[:10]
    vids = sorted(by.values(), key=lambda v: v.get('published', ''), reverse=True)
    DATA.write_text(json.dumps({'videos': vids}, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    show = [v for v in vids if not v.get('hide')]
    cards = '\n'.join(
        f'      <li><button class="vplay" type="button" data-id="{v["id"]}" aria-label="再生：{html.escape(short(v["title"]), quote=True)}">'
        f'<img loading="lazy" width="270" height="480" alt="" src="https://i.ytimg.com/vi/{v["id"]}/oar2.jpg" onerror="this.onerror=null;this.src=\'https://i.ytimg.com/vi/{v["id"]}/hqdefault.jpg\'"><span class="vmark" aria-hidden="true"></span></button>'
        f'<p>{html.escape(short(v["title"]))}</p></li>' for v in show)
    block = ('' if not show else f'''
  <section class="band works" id="works"><div class="inner">
    <h2>制作した映像</h2>
    <p class="wnote">トキノアトが企画から制作したCMです。会社名・商品・人物は架空で、企画と表現の見本としてAIで制作しています。</p>
    <ul class="vgrid">
{cards}
    </ul>
    <p class="wmore"><a href="{cfg["channel_url"]}" target="_blank" rel="noopener">YouTubeで全部見る</a></p>
  </div></section>
''')
    s = PAGE.read_text(encoding='utf-8'); a, b = '<!--videos:start-->', '<!--videos:end-->'
    if a not in s or b not in s: sys.exit('ページに目印（videos:start／end）がありません')
    new = s[:s.index(a) + len(a)] + block + '  ' + s[s.index(b):]
    if new != s: PAGE.write_text(new, encoding='utf-8'); print(f'並べ直しました：{len(show)}本')
    else: print(f'変わりなし：{len(show)}本')

if __name__ == '__main__': main()
