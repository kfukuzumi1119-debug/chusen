# 抽選ノート（chusen.hibitool.com）を作る
# 使い方: python build.py   → docs/ に全ページ（GitHub Pages は main ブランチの /docs を公開。chusen/ 全体が git の作業フォルダ）
# データは data/lotteries.json だけ。毎朝のルーティンもこれを書き換えて build.py → push する。
import io, os, json, shutil, html, datetime as dt, urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
PUB = os.path.join(HERE, 'docs')
SITE = 'https://chusen.hibitool.com/'
JST = dt.timezone(dt.timedelta(hours=9))
NOW = dt.datetime.now(JST).replace(tzinfo=None)
TODAY = NOW.date()
H = html.escape

GENRES = [
    ('pokeca', 'ポケカ', 'ポケモンカードの抽選', 'ポケモンカードの新弾・再販・福袋の抽選販売を、締切が近い順にまとめています。'),
    ('whisky', 'ウイスキー', 'ウイスキーの抽選', '山崎・白州・響・竹鶴など、入手しにくいウイスキーを定価で買える抽選販売をまとめています。'),
    ('game', 'ゲーム機・ホビー', 'ゲーム機・ホビーの抽選', '新型ゲーム機・限定フィギュア・ガンプラ・ポケカ以外のトレカなどの抽選販売をまとめています。'),
    ('limited', '限定品', '限定品の抽選', '限定スニーカー・日本酒・限定コラボ品など、そのほかの入手困難品の抽選販売をまとめています。'),
]
GNAME = {g[0]: g[1] for g in GENRES}
# 応募条件のタグ（表示名, 説明）
COND = {
    'member':  ('無料の会員登録', 'その店の会員登録（無料）が必要'),
    'mail':    ('メルマガ登録', 'メールマガジンの登録が必要'),
    'history': ('購入履歴が必要', '決まった期間にその店で買い物をしている必要がある'),
    'card':    ('指定カード・会員', '店のクレジットカードや有料・指定会員が必要'),
    'app':     ('アプリ', '店のアプリから応募'),
    'sms':     ('SMS認証', '携帯電話番号の確認あり'),
    'follow':  ('SNSフォロー', '公式SNSのフォローやリポストが必要'),
    'pickup':  ('店頭受取', '当選後は店で受け取る'),
    'age20':   ('20歳以上', 'お酒のため20歳以上'),
}
HOW = {'web': 'ネットで応募', 'app': 'アプリで応募', 'store': '店頭で応募'}
WD = '月火水木金土日'

ADS = ('<meta name="google-adsense-account" content="ca-pub-3965836277553422">\n'
       '<script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=ca-pub-3965836277553422" crossorigin="anonymous"></script>\n')


def pt(s, end=False):
    """'2026-12-09T23:59' / '2026-12-09' → datetime（時刻なしの締切は 23:59、開始は 0:00）"""
    if not s: return None
    if 'T' in s: return dt.datetime.fromisoformat(s)
    d = dt.date.fromisoformat(s)
    return dt.datetime(d.year, d.month, d.day, 23, 59) if end else dt.datetime(d.year, d.month, d.day)


def fmt(s, end=False):
    if not s: return ''
    t = pt(s, end)
    out = f'{t.month}/{t.day}（{WD[t.weekday()]}）'
    if 'T' in s: out += f' {t.hour}:{t.minute:02d}'
    if t.year != TODAY.year: out = f'{t.year}年' + out
    return out


def status(l):
    s, e = pt(l.get('start')), pt(l.get('end'), True)
    if e and e < NOW: return 'closed'
    if s and s > NOW: return 'soon'
    return 'open'


def gcal(text, start, end, details):
    q = {'action': 'TEMPLATE', 'text': text, 'dates': f'{start}/{end}', 'ctz': 'Asia/Tokyo', 'details': details}
    return 'https://calendar.google.com/calendar/render?' + urllib.parse.urlencode(q)


def cal_links(l):
    """締切・当選発表の Google カレンダー用リンク"""
    out = []
    e = pt(l.get('end'), True)
    if e:
        a = (e - dt.timedelta(hours=1)).strftime('%Y%m%dT%H%M00'); b = e.strftime('%Y%m%dT%H%M00')
        out.append(('締切', gcal(f'【抽選締切】{l["title"]}', a, b, f'応募ページ: {l["url"]}\n抽選ノート: {SITE}l/{l["id"]}.html')))
    if l.get('announce'):
        d = dt.date.fromisoformat(l['announce'])
        out.append(('当選発表', gcal(f'【当選発表】{l["title"]}', d.strftime('%Y%m%d'), (d + dt.timedelta(days=1)).strftime('%Y%m%d'),
                                    f'{l.get("announceNote", "")}\n購入: {l.get("buy", "")}\n応募ページ: {l["url"]}')))
    return out


def ics(l):
    def esc(s): return s.replace('\\', '\\\\').replace(',', '\\,').replace(';', '\\;').replace('\n', '\\n')
    ev = []
    e = pt(l.get('end'), True)
    stamp = l.get('checked', '2026-12-09').replace('-', '') + 'T000000Z'  # 確認日（ビルドのたびに変わらないように）
    if e:
        ev.append(['BEGIN:VEVENT', f'UID:{l["id"]}-end@chusen.hibitool.com', f'DTSTAMP:{stamp}',
                   f'DTSTART;TZID=Asia/Tokyo:{(e - dt.timedelta(hours=1)).strftime("%Y%m%dT%H%M00")}',
                   f'DTEND;TZID=Asia/Tokyo:{e.strftime("%Y%m%dT%H%M00")}',
                   'SUMMARY:' + esc('【抽選締切】' + l['title']), 'DESCRIPTION:' + esc('応募ページ: ' + l['url']), 'URL:' + l['url'],
                   'BEGIN:VALARM', 'ACTION:DISPLAY', 'DESCRIPTION:' + esc('抽選の締切が近づいています'), 'TRIGGER:-PT3H', 'END:VALARM', 'END:VEVENT'])
    if l.get('announce'):
        d = dt.date.fromisoformat(l['announce'])
        ev.append(['BEGIN:VEVENT', f'UID:{l["id"]}-ann@chusen.hibitool.com', f'DTSTAMP:{stamp}',
                   f'DTSTART;VALUE=DATE:{d.strftime("%Y%m%d")}', f'DTEND;VALUE=DATE:{(d + dt.timedelta(days=1)).strftime("%Y%m%d")}',
                   'SUMMARY:' + esc('【当選発表】' + l['title']), 'DESCRIPTION:' + esc((l.get('announceNote') or '') + ' 購入: ' + (l.get('buy') or '')),
                   'URL:' + l['url'], 'END:VEVENT'])
    lines = ['BEGIN:VCALENDAR', 'VERSION:2.0', 'PRODID:-//hibitool//chusen//JA', 'CALSCALE:GREGORIAN',
             'BEGIN:VTIMEZONE', 'TZID:Asia/Tokyo', 'BEGIN:STANDARD', 'DTSTART:19700101T000000', 'TZOFFSETFROM:+0900', 'TZOFFSETTO:+0900', 'TZNAME:JST', 'END:STANDARD', 'END:VTIMEZONE']
    for x in ev: lines += x
    lines.append('END:VCALENDAR')
    return '\r\n'.join(lines) + '\r\n'


PREFS = '北海道 青森県 岩手県 宮城県 秋田県 山形県 福島県 茨城県 栃木県 群馬県 埼玉県 千葉県 東京都 神奈川県 新潟県 富山県 石川県 福井県 山梨県 長野県 岐阜県 静岡県 愛知県 三重県 滋賀県 京都府 大阪府 兵庫県 奈良県 和歌山県 鳥取県 島根県 岡山県 広島県 山口県 徳島県 香川県 愛媛県 高知県 福岡県 佐賀県 長崎県 熊本県 大分県 宮崎県 鹿児島県 沖縄県'.split()


def area_of(l):
    a = l.get('area') or ['全国']
    return [x for x in a if x == '全国' or x in PREFS] or ['全国']


def area_label(l):
    a = area_of(l)
    if '全国' in a: return '全国'
    return '・'.join(x if x == '北海道' else x[:-1] for x in a[:3]) + ('ほか' if len(a) > 3 else '')


def card(l, root='', link=True):
    st = status(l)
    tags = ''.join(f'<li class="t t-{c}" title="{H(COND[c][1])}">{H(COND[c][0])}</li>' for c in l.get('cond', []))
    its = [f'<li><span>{H(n)}</span><b>{H(p)}</b></li>' for n, p in l.get('items', [])]
    items = ''.join(its[:3])
    if len(its) > 3:
        items += f'<li class="more"><details><summary>ほか{len(its) - 3}点を見る</summary><ul class="items">{"".join(its[3:])}</ul></details></li>'
    period = (fmt(l.get('start')) + ' 〜 ' if l.get('start') else '〜 ') + fmt(l.get('end'), True)
    ann = (fmt(l['announce']) if l.get('announce') else '') + (l.get('announceNote') or '')
    cals = ''.join(f'<a class="cal" href="{H(u)}" target="_blank" rel="noopener">{k}をGoogleカレンダーへ</a>' for k, u in cal_links(l))
    title = f'<a href="{root}l/{l["id"]}.html">{H(l["title"])}</a>' if link else H(l['title'])
    conds = ''.join(f'<li>{H(c)}</li>' for c in l.get('condText', []))
    return f'''<article class="card" data-id="{l["id"]}" data-g="{l["genre"]}" data-start="{l.get("start", "")}" data-end="{l.get("end", "")}" data-c="{" ".join(l.get("cond", []))}" data-how="{l.get("how", "web")}" data-area="{" ".join(area_of(l))}" data-st="{st}">
  <p class="c-top"><span class="g g-{l["genre"]}">{GNAME[l["genre"]]}</span><span class="store">{H(l["store"])}</span><span class="area{' area-local' if '全国' not in area_of(l) else ''}" title="{H(l.get('areaNote') or ('全国から応募・購入できます' if '全国' in area_of(l) else 'この地域のお店で受け取り・購入'))}">{H(area_label(l))}</span><span class="how how-{l.get("how", "web")}">{HOW[l.get("how", "web")]}</span></p>
  <h3 class="c-title">{title}</h3>
  <p class="c-when"><span class="left" data-left></span><span class="per">受付 {period}</span></p>
  <ul class="items">{items}</ul>
  {f'<p class="inote">{H(l["itemsNote"])}</p>' if l.get('itemsNote') else ''}
  <ul class="tags">{tags}</ul>
  <details class="cond"><summary>応募条件と日程</summary>
    <ul>{conds}</ul>
    <dl><dt>当選発表</dt><dd>{H(ann) or '未公表'}</dd>{f'<dt>購入</dt><dd>{H(l["buy"])}</dd>' if l.get('buy') else ''}</dl>
  </details>
  <div class="acts"><a class="go" href="{H(l["url"])}" target="_blank" rel="noopener">公式ページで応募する</a><button type="button" class="mark" data-mark>応募した</button></div>
  <div class="cals">{cals}<a class="cal" href="{root}l/{l["id"]}.ics" download>カレンダー用ファイル（.ics）</a></div>
  <p class="src">確認元：{H(l.get("src", "公式ページ"))}（{fmt(l["checked"])}に確認）</p>
</article>'''


def page(path, title, desc, body, root='', h1=None, crumbs=None, extra_head='', ld=None):
    canon = SITE + path
    bc = ''
    if crumbs:
        bc = '<nav class="crumbs">' + ' › '.join(f'<a href="{root}{u}">{H(n)}</a>' if u is not None else H(n) for n, u in crumbs) + '</nav>'
    ld = list(ld or [])
    if crumbs:   # 画面のパンくずと同じ内容を構造化データにも入れる（最後の項目はこのページ）
        ld.append({'@context': 'https://schema.org', '@type': 'BreadcrumbList', 'itemListElement': [
            {'@type': 'ListItem', 'position': i + 1, 'name': n, 'item': canon if u is None else SITE + u.replace('./', '')} for i, (n, u) in enumerate(crumbs)]})
    lds = ''
    for x in ld:
        lds += '<script type="application/ld+json">' + json.dumps(x, ensure_ascii=False) + '</script>\n'
    return f'''<!doctype html>
<html lang="ja">
<head>
<meta charset="utf-8">
{ADS if path == '' else ''}<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{H(title)}</title>
<meta name="description" content="{H(desc)}">
<link rel="canonical" href="{canon}">
<meta name="theme-color" content="#1d2a4a">
<link rel="icon" href="{root}favicon.svg" type="image/svg+xml">
<link rel="apple-touch-icon" href="{root}icon-180.png">
<link rel="manifest" href="{root}manifest.json">
<meta property="og:type" content="website"><meta property="og:title" content="{H(title)}"><meta property="og:description" content="{H(desc)}"><meta property="og:url" content="{canon}"><meta property="og:image" content="{SITE}og-image.png"><meta name="twitter:card" content="summary_large_image">
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=BIZ+UDPGothic:wght@400;700&family=Mochiy+Pop+One&display=swap" rel="stylesheet">
<link rel="stylesheet" href="{root}style.css">
{extra_head}{lds}</head>
<body>
<header class="top"><div class="in">
  <a class="logo" href="{root}./"><span class="ball" aria-hidden="true"></span>抽選ノート</a>
  <nav class="gnav">{''.join(f'<a href="{root}{g}/">{n}</a>' for g, n, *_ in GENRES)}<a class="bell" href="{root}tsuchi/">通知</a></nav>
</div></header>
<main class="in">
{bc}
{f'<h1>{H(h1)}</h1>' if h1 else ''}
{body}
</main>
<footer class="foot"><div class="in">
  <p class="policy">抽選ノートは、<b>定価で買いたい人</b>のための抽選情報まとめです。各店の公式ページで確かめた抽選だけを載せ、転売相場や買取価格は扱いません。応募の前に必ず公式ページで最新の条件を確かめてください。</p>
  <p><a href="{root}about/">抽選ノートについて</a>　<a href="{root}tsuchi/">通知の設定</a>　<a href="https://hibitool.com/yomimono/">読み物</a>　<a href="https://hibitool.com/about.html">運営者情報</a>　<a href="https://hibitool.com/contact.html">お問い合わせ</a>　<a href="https://hibitool.com/privacy.html">プライバシーポリシー</a>　<a href="https://hibitool.com/">ひびツール</a></p>
</div></footer>
<script src="{root}app.js" defer></script>
</body>
</html>
'''


def faq_ld(qa):
    return {'@context': 'https://schema.org', '@type': 'FAQPage',
            'mainEntity': [{'@type': 'Question', 'name': q, 'acceptedAnswer': {'@type': 'Answer', 'text': a}} for q, a in qa]}


def faq_html(qa):
    return '<section class="read"><h2>よくある質問</h2><dl class="faq">' + ''.join(f'<dt>{H(q)}</dt><dd>{H(a)}</dd>' for q, a in qa) + '</dl></section>'


FILTERS = '''<div class="filters" hidden><p class="f-lbl"><label for="prefSel">住んでいる所</label></p>
<select id="prefSel" class="pref" data-pref><option value="">すべての地域</option>''' + ''.join(f'<option>{p}</option>' for p in PREFS) + '''</select>
<p class="f-lbl f-lbl2">応募条件でしぼる</p>
<button type="button" class="chip" data-f="nohistory" aria-pressed="false">購入履歴なしでOK</button>
<button type="button" class="chip" data-f="nocard" aria-pressed="false">指定カード不要</button>
<button type="button" class="chip" data-f="noapp" aria-pressed="false">アプリ不要</button>
<button type="button" class="chip" data-f="nofollow" aria-pressed="false">SNSフォロー不要</button>
<button type="button" class="chip" data-f="online" aria-pressed="false">ネットで完結</button>
<button type="button" class="chip" data-f="store" aria-pressed="false">店頭で応募</button>
<p class="f-count" data-count aria-live="polite"></p></div>'''

TIPS = {
    'pokeca': [
        ('当たりやすい抽選の選び方', '応募条件が重い抽選（購入履歴・指定カード・店頭のみ）ほど応募者は少なくなります。条件を満たしているお店があれば、まずそこから応募しましょう。この一覧の「応募条件でしぼる」で、自分が応募できるものだけを表示できます。'),
        ('購入履歴が条件のお店', '家電量販店やネット通販は「決まった期間に〇円以上の購入」を条件にすることがよくあります。期間は抽選ごとに違うので、条件の欄で期間と金額を確かめてください。'),
        ('当選後の購入期限に注意', '当選しても、決められた期間内に購入・受け取りをしないと無効になります。「応募した」を押しておくと、当選発表日と購入期間をトップページでまとめて見られます。'),
    ],
    'whisky': [
        ('定価はいくら？', '山崎・白州（ノンエイジ）は1本8,250円、Story of the Distillery の限定ボトルは17,600円が多い値段です。抽選ではこの定価か、それに送料を足した値段で買えます。'),
        ('20歳以上・本人確認', 'お酒の抽選はどこも20歳以上が条件です。店頭受取では年齢確認の書類を求められることがあります。'),
        ('百貨店はカード会員が条件のことが多い', '百貨店の抽選は、その百貨店のカード会員だけが応募できる形がよくあります。カードを持っていない場合は「指定カード不要」でしぼってください。'),
    ],
    'game': [
        ('ゲーム機の抽選は短期決戦', '新型ゲーム機の抽選は受付が数日で終わることが多く、購入履歴やアプリ会員が条件になることもよくあります。通知をオンにしておくと、新しい抽選が出た朝にお知らせします。'),
        ('ホビーの抽選販売', 'フィギュアやプラモデルは、メーカー直販サイトの抽選販売（2次・3次受付）が定番です。発送月が先になることが多いので、お届け時期も確かめましょう。'),
    ],
    'limited': [
        ('限定品の抽選', '限定スニーカー・日本酒・コラボ商品などは、お店の公式サイトやアプリでの抽選が中心です。SNSのフォローが条件になるものもあります。'),
        ('福袋の抽選', '年末年始は、人気店の福袋が抽選販売になることがあります。受け取り方法（配送か店頭か）と支払い時期を確かめてから応募しましょう。'),
    ],
}

GFAQ = {
    'pokeca': [('ポケカの抽選はどこでやっていますか？', 'ポケモンセンターオンライン、家電量販店、イオンなどのスーパー、ホビーショップ、ネット通販などで行われます。抽選ノートでは、公式ページで確かめられた抽選を締切が近い順に載せています。'),
               ('転売価格は載せていますか？', '載せていません。抽選ノートは定価で買いたい人のための情報サイトです。')],
    'whisky': [('山崎や白州の抽選はどこでありますか？', 'コンビニの通販、スーパーのネットショップ、百貨店、酒販店などで抽選販売があります。抽選ノートでは公式ページで確かめた抽選だけを、締切が近い順に載せています。'),
               ('抽選のウイスキーは定価ですか？', '多くはメーカー希望小売価格か、それに送料を足した値段です。各抽選の価格欄で確かめてください。')],
    'game': [('ゲーム機の抽選はいつ出ますか？', '発売前後や再販のときに、家電量販店やメーカー直販で抽選になることがあります。抽選ノートは毎朝確認して、新しい抽選が出たら載せます。')],
    'limited': [('限定品の抽選には何がありますか？', '限定スニーカー、日本酒、限定コラボ品、福袋などです。公式ページで確かめられた抽選だけを載せています。')],
}


def write(path, text):
    p = os.path.join(PUB, path)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    io.open(p, 'w', encoding='utf-8', newline='\n').write(text)


def main():
    data = json.load(io.open(os.path.join(HERE, 'data', 'lotteries.json'), encoding='utf-8'))
    L = data['lotteries']
    upd = dt.datetime.fromisoformat(data['updated'])
    upd_s = f'{upd.month}/{upd.day} {upd.hour}:{upd.minute:02d}'
    os.makedirs(PUB, exist_ok=True)

    def sort_key(l):
        st = status(l)
        if st == 'open': return (0, pt(l['end'], True) or dt.datetime.max)
        if st == 'soon': return (1, pt(l['start']))
        return (2, -(pt(l['end'], True).timestamp()))

    L.sort(key=sort_key)
    recent = TODAY - dt.timedelta(days=14)
    shown = [l for l in L if status(l) != 'closed' or pt(l['end'], True).date() >= recent]
    urls = ['']

    # ---- ジャンルページ ----
    counts = {}
    for g, name, h1, lead in GENRES:
        gl = [l for l in shown if l['genre'] == g]
        op = [l for l in gl if status(l) == 'open']; so = [l for l in gl if status(l) == 'soon']; cl = [l for l in gl if status(l) == 'closed']
        counts[g] = (len(op), len(so))
        empty = '<p class="empty" data-empty>いま受付中の抽選はありません。毎朝確認して、見つかりしだい載せます。<a href="../tsuchi/">通知をオン</a>にしておくと、新しい抽選が出た朝にお知らせします。</p>'
        tips = ''.join(f'<h3>{H(a)}</h3><p>{H(b)}</p>' for a, b in TIPS[g])
        body = f'''<p class="lead">{H(lead)}各店の<b>公式ページで確かめた抽選だけ</b>を載せています。<span class="upd">{upd_s} 更新・朝と夕方に更新</span></p>
{FILTERS}
<section class="sec" data-sec="open"><h2 class="band">受付中<small>締切が近い順</small></h2><div class="list" data-list="open">{''.join(card(l, '../') for l in op)}</div>{empty if not op else ''}</section>
<section class="sec" data-sec="soon"{'' if so else ' hidden'}><h2 class="band band-soon">これから受付開始</h2><div class="list" data-list="soon">{''.join(card(l, '../') for l in so)}</div></section>
<section class="sec" data-sec="closed"{'' if cl else ' hidden'}><h2 class="band band-closed">締め切った抽選<small>直近2週間</small></h2><div class="list" data-list="closed">{''.join(card(l, '../') for l in cl)}</div></section>
<section class="read"><h2>{H(name)}の抽選に応募するコツ</h2>{tips}</section>
{faq_html(GFAQ[g])}
<p class="tolink"><a href="../tsuchi/">新しい{H(name)}の抽選が出たら通知を受け取る →</a></p>'''
        write(f'{g}/index.html', page(f'{g}/', f'{h1}一覧【受付中・締切順】｜抽選ノート', f'{lead}締切・当選発表日・応募条件（購入履歴・会員・アプリ）つき。毎朝更新。', body,
                                      root='../', h1=f'{h1}（受付中・締切順）', crumbs=[('抽選ノート', './'), (name, None)], ld=[faq_ld(GFAQ[g])]))
        urls.append(f'{g}/')

    # ---- 1件ずつのページ ----
    for l in L:
        st = status(l)
        note = {'closed': '<p class="banner closed">この抽選は締め切りました。</p>', 'soon': '<p class="banner soon">まもなく受付開始です。</p>', 'open': ''}[st]
        others = [x for x in shown if x['genre'] == l['genre'] and x['id'] != l['id'] and status(x) != 'closed'][:5]
        olist = ''.join(f'<li><a href="{x["id"]}.html">{H(x["title"])}</a>（〜{fmt(x["end"], True)}）</li>' for x in others)
        body = f'''{note}{card(l, '../', link=False)}
{f'<section class="read"><h2>ほかの{GNAME[l["genre"]]}の抽選</h2><ul>{olist}</ul></section>' if olist else ''}
<p class="tolink"><a href="../{l["genre"]}/">{GNAME[l["genre"]]}の抽選一覧へ →</a></p>'''
        names = '・'.join(n for n, _ in l['items'][:3])
        desc = f'{l["store"]}の抽選販売（{names}）。受付{fmt(l.get("start")) + "〜" if l.get("start") else "〜"}{fmt(l["end"], True)}、当選発表・応募条件・価格をまとめました。'
        write(f'l/{l["id"]}.html', page(f'l/{l["id"]}.html', f'{l["title"]} 抽選販売｜締切{fmt(l["end"], True)}｜抽選ノート', desc, body, root='../',
                                        crumbs=[('抽選ノート', './'), (GNAME[l['genre']], l['genre'] + '/'), (l['store'], None)]))
        io.open(os.path.join(PUB, 'l', l['id'] + '.ics'), 'w', encoding='utf-8', newline='').write(ics(l))
        urls.append(f'l/{l["id"]}.html')

    # ---- トップ ----
    gcards = ''.join(f'''<a class="gcard gc-{g}" href="{g}/"><span class="gn">{H(name)}</span><span class="gc"><b data-gcount="{g}">{counts[g][0]}</b>件 受付中</span>{f'<span class="gs">ほか {counts[g][1]}件 まもなく開始</span>' if counts[g][1] else ''}</a>''' for g, name, *_ in GENRES)
    soon_end = [l for l in shown if status(l) == 'open'][:5]
    toplist = ''.join(card(l) for l in soon_end)
    qa = [('抽選ノートとは何ですか？', 'ポケカ・ウイスキー・ゲーム機・限定品の抽選販売を、各店の公式ページで確かめてまとめたサイトです。締切が近い順に並べ、応募条件（購入履歴・会員・アプリなど）でしぼり込めます。'),
          ('情報はいつ更新されますか？', '毎朝確認して、新しい抽選を追加しています。締め切った抽選は自動で「締め切った抽選」に移ります。'),
          ('新しい抽選が出たら知らせてもらえますか？', 'はい。通知の設定で、ジャンルや「山崎」「30th」などの言葉を登録すると、合う抽選が出た朝にブラウザの通知でお知らせします。'),
          ('応募した抽選の当選発表日を忘れそうです', '各抽選の「応募した」を押すと、トップページの「応募した抽選」に当選発表日と購入期間がまとまって表示されます。Googleカレンダーやスマホのカレンダーにも登録できます。'),
          ('転売相場は載っていますか？', '載せていません。抽選ノートは定価で買いたい人のための情報サイトです。'),
          ('1つの商品に、いくつものお店で応募してもいいですか？', 'お店が違えば別の抽選なので、それぞれに応募できるのがふつうです。同じ店で何度も応募すると無効になることがあるため、各店の応募条件を確かめてください。両方当たったときに買えるかも考えておくと安心です。'),
          ('抽選ノートから応募できますか？', '応募の受付はしていません。各抽選のリンクから、お店の公式ページやアプリで応募してください。')]
    body = f'''<section class="hero"><h1>抽選ノート<small>ポケカ・ウイスキー・ゲーム機・限定品の抽選販売まとめ</small></h1>
<p>入手しにくい商品を<b>定価で買える抽選</b>を、各店の<b>公式ページで確かめて</b>毎朝まとめています。応募条件でしぼり込み、締切と当選発表日はカレンダーへ。<span class="upd">{upd_s} 更新</span></p></section>
<nav class="gcards" aria-label="ジャンル">{gcards}</nav>
<section class="sec mine" id="mine" hidden><h2 class="band band-mine">応募した抽選<small>当選発表日と購入期間</small></h2><div id="mineList"></div><p class="hint">この端末のブラウザにだけ保存しています。</p></section>
<section class="sec"><h2 class="band">締切が近い抽選<small>全ジャンル</small></h2><div class="list" data-list="open">{toplist or '<p class="empty">いま受付中の抽選はありません。</p>'}</div></section>
<section class="read"><h2>抽選ノートの使い方</h2>
<h3>1. 応募できる抽選だけ表示する</h3><p>ジャンルのページで「購入履歴なしでOK」「指定カード不要」「アプリ不要」などを押すと、自分が応募できる抽選だけが残ります。「住んでいる所」で都道府県を選ぶと、全国の抽選と、その都道府県のお店の抽選だけになります（選んだ所は次から覚えています）。</p>
<h3>2. 締切と当選発表をカレンダーに入れる</h3><p>各抽選の「締切をGoogleカレンダーへ」「当選発表をGoogleカレンダーへ」、またはカレンダー用ファイル（.ics）で、iPhone・Android のカレンダーに登録できます。</p>
<h3>3. 応募したら「応募した」を押す</h3><p>トップページに、応募した抽選の当選発表日と購入期間がまとまって表示されます。当選したのに買い忘れた、を防げます。</p>
<h3>4. 欲しい物だけ通知</h3><p><a href="tsuchi/">通知の設定</a>でジャンルや言葉（「山崎」「30th」など）を登録すると、合う抽選が出た朝にお知らせします。</p></section>
<section class="read tsukaikata"><h2>こんなときに便利</h2>
<ul>
  <li><b>お店ごとの告知を追いきれないとき</b>：抽選の知らせは、店のサイト・アプリ・SNSにばらばらに出ます。締切の近い順に並んでいるので、今日のうちに応募するものから片づけられます。</li>
  <li><b>条件を読んでから「対象外だった」と気づくとき</b>：購入履歴や会員カードが必要な抽選は、応募の画面まで進まないと分からないことがあります。先に条件でしぼれば、応募できるものだけが残ります。</li>
  <li><b>プレゼントを定価で用意したいとき</b>：ゲーム機や人気のカードは、欲しい日の直前では間に合いません。当選発表日と購入期間を見て、渡す日に間に合う抽選を選べます。</li>
</ul></section>
{faq_html(qa)}'''
    write('index.html', page('', '抽選ノート｜ポケカ・ウイスキー・ゲーム機の抽選販売まとめ【受付中・締切順】',
                             'ポケモンカード・山崎や響などのウイスキー・ゲーム機・限定品の抽選販売を、公式ページで確かめて毎朝まとめています。応募条件でしぼり込み、締切・当選発表はカレンダーへ、新しい抽選は通知でお知らせ。', body,
                             ld=[faq_ld(qa), {'@context': 'https://schema.org', '@type': 'WebSite', 'name': '抽選ノート', 'url': SITE}]))

    # ---- 通知の設定 ----
    gchk = ''.join(f'<label class="ck"><input type="checkbox" name="pg" value="{g}"> {H(n)}</label>' for g, n, *_ in GENRES)
    body = f'''<p class="lead">新しい抽選が載った朝に、ブラウザの通知でお知らせします。受け取りたいジャンルか、気になる言葉を登録してください。</p>
<section class="pbox" id="pushBox"><h2>受け取る抽選</h2>
<p class="plbl">ジャンル（そのジャンルの新しい抽選を全部）</p><div class="prow">{gchk}</div>
<p class="plbl">気になる言葉（ジャンルに関係なく、商品名・お店に含まれていたら）</p>
<div class="prow"><input type="text" id="pushWords" placeholder="例：山崎、30th、Switch" maxlength="120"></div>
<p class="pnote">読点（、）かスペースで区切って5つまで。</p>
<div class="prow"><label>知らせる時刻 <select id="pushTime"><option value="450">7:30</option><option value="480" selected>8:00</option><option value="540">9:00</option><option value="720">12:00</option><option value="1080">18:00</option><option value="1260">21:00</option></select></label></div>
<p id="pushState"></p>
<div class="prow"><button class="pbtn main" id="pushOn" type="button">通知をオンにする</button><button class="pbtn" id="pushTest" type="button">テスト通知</button><button class="pbtn" id="pushOff" type="button">オフにする</button></div>
<p class="pmsg" id="pushMsg"></p>
<div class="pios hide" id="pushIos"><b>iPhone・iPad の場合</b>：Safari の共有ボタン（□に↑）→「ホーム画面に追加」で追加し、ホーム画面のアイコンから開くと通知をオンにできます（iOS 16.4 以降）。</div>
</section>
<section class="read"><h2>通知について</h2><p>通知は1日1回、選んだ時刻に届きます。その朝に新しく載った抽選のうち、選んだジャンルか言葉に合うものがあるときだけ送ります。送るのは抽選の名前・お店・締切だけで、登録した言葉は通知を選ぶためだけに使います。</p></section>
''' + r'''<script>
window.PUSH_SW = "../sw.js";
var PUSH_APP = "chusen";
var GN = {"pokeca": "ポケカ", "whisky": "ウイスキー", "game": "ゲーム機・ホビー", "limited": "限定品"};
function pushGenres() { return Array.prototype.slice.call(document.querySelectorAll('input[name=pg]:checked')).map(function (x) { return x.value; }); }
function pushWords() { return document.getElementById("pushWords").value.split(/[、,，\s　]+/).map(function (s) { return s.trim(); }).filter(Boolean).slice(0, 5); }
function pushPayload() { var m = +document.getElementById("pushTime").value; return { minute: m, settings: { genres: pushGenres(), words: pushWords() } }; }
function pushDesc() {
  var m = +document.getElementById("pushTime").value, g = pushGenres().map(function (x) { return GN[x]; }), w = pushWords(), what = [];
  if (g.length) what.push(g.join("・") + "の新しい抽選");
  if (w.length) what.push("「" + w.join("」「") + "」を含む抽選");
  return "毎日 " + Math.floor(m / 60) + ":" + String(m % 60).padStart(2, "0") + " に、" + (what.join("と") || "（ジャンルか言葉を選んでください）") + "が新しく載ったときだけお知らせします。";
}
function pushReady() { return (pushGenres().length || pushWords().length) ? "" : "ジャンルか気になる言葉を、ひとつ以上選んでください。"; }
(function () {
  var KEY = "chusen-push-settings";
  try { var s = JSON.parse(localStorage.getItem(KEY) || "{}");
    (s.genres || []).forEach(function (g) { var el = document.querySelector('input[name=pg][value="' + g + '"]'); if (el) el.checked = true; });
    if (s.words) document.getElementById("pushWords").value = s.words.join("、");
    if (s.minute) document.getElementById("pushTime").value = String(s.minute);
  } catch (e) {}
  function save() { try { localStorage.setItem(KEY, JSON.stringify({ genres: pushGenres(), words: pushWords(), minute: +document.getElementById("pushTime").value })); } catch (e) {} if (window.pushSync) pushSync(); }
  document.getElementById("pushBox").addEventListener("change", save);
  document.getElementById("pushWords").addEventListener("input", save);
})();
</script>
<script src="../push-client.js"></script>'''
    write('tsuchi/index.html', page('tsuchi/', '新しい抽選の通知を受け取る｜抽選ノート', 'ポケカ・ウイスキー・ゲーム機・限定品の新しい抽選販売が出たら、ブラウザの通知でお知らせします。ジャンルや「山崎」「30th」などの言葉で選べます。',
                                    body, root='../', h1='新しい抽選の通知', crumbs=[('抽選ノート', './'), ('通知', None)]))
    urls.append('tsuchi/')

    # ---- このサイトについて ----
    body = '''<section class="read">
<h2>定価で買いたい人のための抽選情報</h2><p>人気のポケモンカード、山崎・白州・響などのウイスキー、新型ゲーム機や限定品は、抽選でしか定価で買えないことがよくあります。でも抽選はお店ごとに告知の場所も応募条件もバラバラで、受付は数日で終わります。抽選ノートは、それを1か所で見られるようにしたサイトです。</p>
<h2>載せる基準</h2><ul>
<li><b>公式の告知で確かめた抽選だけ</b>を載せます。お店の公式ページ（または公式の発表）で、受付期間・応募条件を確かめ、確かめた日を各抽選に書いています。</li>
<li>まとめサイトやSNSの書き込みだけで確かめられない抽選は載せません。</li>
<li>転売相場・買取価格・転売を勧める情報は扱いません。</li>
<li>応募条件・価格・日程はお店の都合で変わることがあります。応募の前に必ず公式ページを見てください。</li></ul>
<h2>更新</h2><p>毎朝、各店の公式ページを確認して新しい抽選を追加します。締め切った抽選は自動で一覧の下に移り、2週間で一覧から外れます。</p>
<h2>運営</h2><p>抽選ノートは、暮らしの小さな道具を集めた<a href="https://hibitool.com/">ひびツール</a>のひとつです。載っている情報の誤りや、載せてほしい抽選は<a href="https://hibitool.com/contact.html">お問い合わせ</a>からお知らせください。</p>
</section>'''
    write('about/index.html', page('about/', '抽選ノートについて（載せる基準・更新）｜抽選ノート', '抽選ノートは、ポケカ・ウイスキー・ゲーム機・限定品の抽選販売を公式の告知で確かめてまとめるサイトです。載せる基準と更新のしかた。',
                                   body, root='../', h1='抽選ノートについて', crumbs=[('抽選ノート', './'), ('このサイトについて', None)]))
    urls.append('about/')

    # ---- data.json（ページの「応募した抽選」と通知サーバーが読む） ----
    slim = [{k: l.get(k, '') for k in ('id', 'genre', 'title', 'store', 'start', 'end', 'announce', 'announceNote', 'buy', 'url', 'added')} | {'area': area_of(l)} for l in L]
    write('data.json', json.dumps({'updated': data['updated'], 'lotteries': slim}, ensure_ascii=False, separators=(',', ':')))

    # ---- 共通ファイル ----
    # 共通部品の元が手元にあれば src/ に取り込む（クラウドのルーティンでは src/ のコピーをそのまま使う）
    for a, b in [(('..', 'hibitool-push', 'push-client.js'), 'push-client.js'), (('..', 'kondate-app', 'public', 'google17e460ef0b4cede4.html'), 'google17e460ef0b4cede4.html')]:
        if os.path.exists(os.path.join(HERE, *a)): shutil.copyfile(os.path.join(HERE, *a), os.path.join(HERE, 'src', b))
    for fn in os.listdir(os.path.join(HERE, 'src')):
        shutil.copyfile(os.path.join(HERE, 'src', fn), os.path.join(PUB, fn))
    write('CNAME', 'chusen.hibitool.com\n')
    write('.nojekyll', '')
    write('robots.txt', f'User-agent: *\nAllow: /\nSitemap: {SITE}sitemap.xml\n')
    # lastmod は実際に中身を変えた日：1件ずつのページは確認日、一覧はデータの更新日。決まった文章のページには付けない
    mod = {f'l/{l["id"]}.html': l.get('checked') or l['added'] for l in L}
    mod |= {u: upd.date().isoformat() for u in ['', *(f'{g}/' for g, *_ in GENRES)]}
    sm = ''.join(f'  <url><loc>{SITE}{u}</loc>' + (f'<lastmod>{mod[u]}</lastmod>' if u in mod else '') + '</url>\n' for u in urls)
    write('sitemap.xml', '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + sm + '</urlset>\n')
    print('ok', len(L), 'lotteries,', len(urls), 'pages;', {g: counts[g] for g in counts})


if __name__ == '__main__':
    main()
