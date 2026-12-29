import html, json, re, sys, urllib.request
from datetime import datetime, timedelta, timezone

URL = 'https://4d-result-today.com/'   # 第三方网站，非官方
GAMES = [('Magnum 4D', '万能 Magnum'), ('Da Ma Cai 1+3D', '大马彩 Da Ma Cai'),
         ('Sports Toto 4D', '多多 Sports Toto'), ('Singapore 4D', '新加坡 4D'),
         ('Sabah 88 4D', '沙巴 Sabah 88'), ('Cash Sweep (Sarawak)', '砂拉越 Cash Sweep'),
         ('STC 4D (Sandakan)', '山打根 STC 4D'), ('GD Lotto 4D', '豪龙 Grand Dragon'),
         ('9 Lotto 4D', '9 Lotto')]

def fetch(url=URL):
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
    with urllib.request.urlopen(req, timeout=20) as res:
        return res.read().decode('utf-8', 'replace')

def parse(page):
    page = re.sub(r'(?s)<(script|style).*?</\1>', ' ', page)
    text = ' '.join(html.unescape(re.sub(r'<[^>]+>', ' ', page)).split())
    ten = r'((?:\d ?){40})'
    out = []
    for name, label in GAMES:
        m = re.search(re.escape(name) + r' \w+day, (\d{1,2} \w+ \d{4})(?: · Draw ([\d/]+))? '
                      r'1st ?(\d{4}) 2nd ?(\d{4}) 3rd ?(\d{4}) Special ?' + ten + r'Consolation ?' + ten, text)
        if not m:
            out.append({'name': label})
            continue
        date, draw, a, b, c, sp, co = m.groups()
        split = lambda x: re.findall(r'\d{4}', x.replace(' ', ''))
        out.append({'name': label, 'date': date, 'draw': draw, 'top': [a, b, c],
                    'special': split(sp), 'consolation': split(co)})
    return out

# 新加坡号码按开彩位置排列（主来源是按大小排的）
def sg_order(page):
    page = re.sub(r'(?s)<(script|style).*?</\1>', ' ', page)
    text = ' '.join(html.unescape(re.sub(r'<[^>]+>', ' ', page)).split())
    ten = r'((?:\D{0,12}?\d{4}){10})'
    m = re.search(r'Singapore 4D Date: \S+ \(\w+\) Draw No: (\d+) .{0,120}?'
                  r'Special 特別獎' + ten + r'\D{0,40}?Consolation 安慰獎' + ten, text)
    if not m:
        return None
    return m.group(1), re.findall(r'\d{4}', m.group(2)), re.findall(r'\d{4}', m.group(3))

# 沙巴的 3D 是另外开的号码，不能从 4D 推算
def sabah_3d(draw):
    sources = [('https://www.4dmoon.com/sabah-sarawak-4d-results/',
                r'Sabah 3D \(\w+\) \S+ #([\d/]+) 1st Prize 2nd Prize 3rd Prize (\d{3}) (\d{3}) (\d{3})'),
               ('https://i.check4d.today/ktm.html',
                r'No\. ([\d/]+) Sabah 3D 1st ?(\d{3}) 2nd ?(\d{3}) 3rd ?(\d{3})')]
    for url, pattern in sources:
        try:
            page = fetch(url)
        except OSError:
            continue
        text = ' '.join(html.unescape(re.sub(r'<[^>]+>', ' ', page)).split())
        m = re.search(pattern, text)
        if m and m.group(1) == draw:
            return list(m.groups()[1:])
    return None

def games():
    out = parse(fetch())
    sg = next(g for g in out if g['name'] == '新加坡 4D')
    try:
        found = sg_order(fetch('https://4d2ulive.com/'))
    except OSError:
        found = None
    # 期号和号码都对得上才换顺序
    if found and sg.get('top') and found[0] == sg['draw'] \
            and sorted(found[1]) == sorted(sg['special']) and sorted(found[2]) == sorted(sg['consolation']):
        sg['special'], sg['consolation'] = found[1], found[2]
    for g in out:
        if not g.get('top'):
            continue
        # 大马彩和 Cash Sweep 的 3D 就是 4D 的后三位
        if g['name'] in ('大马彩 Da Ma Cai', '砂拉越 Cash Sweep'):
            g['three'] = [n[1:] for n in g['top']]
        elif g['name'] == '沙巴 Sabah 88':
            g['three'] = sabah_3d(g['draw'])
    return out


if __name__ == '__main__':
    result = games()
    if not any(g.get('top') for g in result):
        sys.exit('一家都读不到，保留网站上原来的版本')
    now = datetime.now(timezone(timedelta(hours=8))).strftime('%Y-%m-%d %H:%M')
    with open('data.json', 'w', encoding='utf-8') as f:
        json.dump({'updated': now, 'games': result}, f, ensure_ascii=False)
