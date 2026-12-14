# -*- coding: utf-8 -*-
"""
臺中高工停車場「配置1」（YU新拆圖--配置1.pdf）→ 可編輯 SketchUp 景觀三維模型（第二版：忠於原圖）

原則
  * 單位 cm、1:1；SketchUp 座標 X=東、Y=北、Z=上（局部原點＝設計.dxf (248900, -191382)）
  * 幾何一律取自原始向量：PDF 線段/貝茲曲線 → 端點吸附（≤6 cm，只動端點）→ 封閉成面（polygonize），
    以「種子點／圈選範圍」挑選原圖既有的封閉面，不重畫、不改成矩形、曲線點全數保留
  * 曲線：貝茲曲線約每 15 cm 取一點；SketchUp 端以 weld 焊成可整條選取的曲線
  * 每個物件為獨立群組或元件，中文名稱、中文標籤、獨立材質，尺寸參數集中於腳本開頭可修改
  * 原始圖面以「PDF 影像」與「PDF 向量線稿」兩種形式保留為可隱藏的參考底圖；設計.dxf 實測線另成一層
  * 未知尺寸（高度、厚度、樹高）一律於參數表與 README「推估尺寸表」列出

輸出：tcivs_配置1.rb（SketchUp Ruby 自動建模）、配置1_底圖.png（腳本自動匯入）、tcivs_配置1.dae（備用）、
     推估尺寸與判讀清單.json、預覽 PNG
用法：python3 gen_skp_layout1.py <配置1.pdf> <設計.dxf> <輸出資料夾> [有頂球場概念 dxf ...] [--survey=<A1-02現況實測圖.dxf>]
"""
import sys, os, json, math
from collections import defaultdict
import numpy as np
import pdfplumber, ezdxf
from ezdxf import path as ezpath
import mapbox_earcut as earcut
from shapely.geometry import Polygon, LineString, Point, box
from shapely.ops import unary_union, polygonize
from shapely.strtree import STRtree

PDF, DXF, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
CONCEPTS = [a for a in sys.argv[4:] if not a.startswith('--survey=')]
SURVEY_DXF = next((a.split('=', 1)[1] for a in sys.argv[4:] if a.startswith('--survey=')), None)
os.makedirs(OUT, exist_ok=True)
X0, Y0 = 248900.0, -191382.0
FRAME = (37, 30, 1062, 815)            # PDF 圖框（pt），框外為圖簽
pg = pdfplumber.open(PDF).pages[0]

# =============================================================== 1. PDF → 設計座標（以 4 面排球場中心對位）
courts_pdf = sorted((min(p[0] for p in c['pts']), min(p[1] for p in c['pts']), max(p[0] for p in c['pts']), max(p[1] for p in c['pts']))
                    for c in pg.curves if len(c['pts']) == 5
                    and 45 < max(p[0] for p in c['pts']) - min(p[0] for p in c['pts']) < 60
                    and 90 < max(p[1] for p in c['pts']) - min(p[1] for p in c['pts']) < 115)
assert len(courts_pdf) == 4, courts_pdf
A, B = np.polyfit([(c[0] + c[2]) / 2 for c in courts_pdf], [255853, 257154, 258454, 259780.5], 1)   # 設計.dxf 球場中心 X
C = -189827 + A * np.mean([(c[1] + c[3]) / 2 for c in courts_pdf])


def uv(x, y):                      # PDF pt → 局部 (u 東, v 南) cm
    return (A * x + B - X0, Y0 - (-A * y + C))


def bez(p0, p1, p2, p3):
    L = sum(math.dist(a, b) for a, b in ((p0, p1), (p1, p2), (p2, p3))) * A
    n = int(min(64, max(4, L / 15)))
    t = np.linspace(0, 1, n + 1)[1:, None]
    p0, p1, p2, p3 = map(np.array, (p0, p1, p2, p3))
    return list(map(tuple, ((1 - t) ** 3 * p0 + 3 * (1 - t) ** 2 * t * p1 + 3 * (1 - t) * t ** 2 * p2 + t ** 3 * p3)))


OBJ = []
for kind, objs in (('curve', pg.curves), ('line', pg.lines), ('rect', pg.rects)):
    for o in objs:
        subs, cur = [], None
        if kind == 'rect':
            x0, t, x1, b = o['x0'], o['top'], o['x1'], o['bottom']
            subs = [[(x0, t), (x1, t), (x1, b), (x0, b), (x0, t)]]
        else:
            for cmd in o['path']:
                if cmd[0] == 'm':
                    if cur and len(cur) > 1:
                        subs.append(cur)
                    cur = [cmd[1]]
                elif cmd[0] == 'l':
                    cur.append(cmd[1])
                elif cmd[0] == 'c':
                    cur += bez(cur[-1], cmd[1], cmd[2], cmd[3])
                elif cmd[0] == 'h' and cur:
                    cur.append(cur[0]); subs.append(cur); cur = None
            if cur and len(cur) > 1:
                subs.append(cur)
        for pts in subs:
            xs = [p[0] for p in pts]; ys = [p[1] for p in pts]
            if max(xs) < FRAME[0] or min(xs) > FRAME[2] or max(ys) < FRAME[1] or min(ys) > FRAME[3]:
                continue
            q = [uv(*p) for p in pts]
            if len(set(q)) < 2:
                continue
            OBJ.append(dict(kind=kind, pts=q, orig=list(q), lw=round(o.get('linewidth') or 0, 2)))
FR = [uv(FRAME[0], FRAME[1]), uv(FRAME[2], FRAME[1]), uv(FRAME[2], FRAME[3]), uv(FRAME[0], FRAME[3])]
FU0, FV0 = FR[0]; FU1, FV1 = FR[2]
REF = [o for o in OBJ if max(p[0] for p in o['pts']) - min(p[0] for p in o['pts']) < 0.95 * (FU1 - FU0)]   # 去掉圖框/通長格線

# ---- 端點吸附（容差 6 cm；只移動端點，曲線中間點不變）
EP = [p for o in REF for p in (o['pts'][0], o['pts'][-1])]
grid = defaultdict(list)
for i, p in enumerate(EP):
    grid[(int(p[0] // 6), int(p[1] // 6))].append(i)
par = list(range(len(EP)))


def fnd(i):
    while par[i] != i:
        par[i] = par[par[i]]; i = par[i]
    return i


for (gx, gy), L in grid.items():
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            for j in grid.get((gx + dx, gy + dy), []):
                for i in L:
                    if i < j and math.dist(EP[i], EP[j]) < 6:
                        par[fnd(i)] = fnd(j)
cl = defaultdict(list)
for i in range(len(EP)):
    cl[fnd(i)].append(i)
for g in cl.values():
    if len(g) > 1:
        c = tuple(np.mean([EP[i] for i in g], axis=0))
        for i in g:
            REF[i // 2]['pts'][0 if i % 2 == 0 else -1] = c

# =============================================================== 2. 設計.dxf：範圍線、柏科、實測線
src = ezdxf.readfile(DXF).modelspace()
SITE = [Polygon([(p[0] - X0, Y0 - p[1]) for p in e.get_points()]).buffer(0) for e in src.query('LWPOLYLINE[layer=="AD"]')][0]
CYP = sorted((e.dxf.insert.x - X0, Y0 - e.dxf.insert.y) for e in src.query('INSERT[name=="TREE_P12"]')) + [(8563.0, 1929.0)]
SURVEY = []
for e in src:
    if e.dxf.layer not in ('00', '0') or e.dxftype() in ('TEXT', 'MTEXT', 'HATCH', 'IMAGE', 'DIMENSION', 'MULTILEADER', 'INSERT'):
        continue
    try:
        pts = [(q.x - X0, Y0 - q.y) for q in ezpath.make_path(e).flattening(5)]
    except Exception:
        continue
    if len(pts) > 1 and FU0 - 500 < min(p[0] for p in pts) and max(p[0] for p in pts) < FU1 + 500 \
            and FV0 - 500 < min(p[1] for p in pts) and max(p[1] for p in pts) < FV1 + 500:
        SURVEY.append(pts)

# =============================================================== 3. 封閉成面（只用「成串尺度」>3 m 的線，排除鋪面紋理、點描）
idx = {}
par2 = list(range(len(REF)))


def f2(i):
    while par2[i] != i:
        par2[i] = par2[par2[i]]; i = par2[i]
    return i


for i, o in enumerate(REF):
    for p in (o['pts'][0], o['pts'][-1]):
        k = (round(p[0], 3), round(p[1], 3))
        if k in idx:
            par2[f2(i)] = f2(idx[k])
        else:
            idx[k] = i
grp = defaultdict(list)
for i in range(len(REF)):
    grp[f2(i)].append(i)
segs = []
for g in grp.values():
    us = [p[0] for i in g for p in REF[i]['pts']]; vs = [p[1] for i in g for p in REF[i]['pts']]
    if max(max(us) - min(us), max(vs) - min(vs)) > 300 or any(REF[i]['kind'] == 'rect' for i in g):
        segs += [LineString(REF[i]['pts']) for i in g]
segs += [SITE.exterior, LineString(FR + [FR[0]]), LineString([(1100, -737), (2420, -737)])]   # 補線：範圍線、圖框、北側出入口與既有道路交界
FACES = list(polygonize(unary_union(segs)))
TREE = STRtree(FACES)
BIG = max(FACES, key=lambda p: p.area)                # 圖框內未封閉之剩餘區（現況地面）


def at(*seeds):
    out = []
    for s in seeds:
        P = Point(s)
        hit = [FACES[i] for i in TREE.query(P) if FACES[i].contains(P) and FACES[i] is not BIG]
        assert hit, f'種子點 {s} 找不到封閉面'
        out.append(min(hit, key=lambda p: p.area))
    return unary_union(out)


def lasso(region, min_area=500, exclude=None):
    R = region if hasattr(region, 'area') else box(*region)
    out = []
    for i in TREE.query(R):
        f = FACES[i]
        if f is BIG or f.area < min_area or not R.contains(f.representative_point()):
            continue
        if exclude is not None and exclude.contains(f.representative_point()):
            continue
        out.append(f)
    return unary_union(out)


def fill(g, max_hole=3e5):            # 填補符號造成的小孔（<30 m²）
    ps = [g] if isinstance(g, Polygon) else list(getattr(g, 'geoms', []))
    return unary_union([Polygon(p.exterior, [r for r in p.interiors if Polygon(r).area > max_hole]) for p in ps if isinstance(p, Polygon)])


# =============================================================== 4. 物件判讀（全部取原圖封閉面）
stalls, ada = [], []
for o in pg.rects:
    if (o.get('linewidth') or 0) < 0.7:
        continue
    (u0, v0), (u1, v1) = uv(o['x0'], o['top']), uv(o['x1'], o['bottom'])
    u0, u1 = sorted((u0, u1)); v0, v1 = sorted((v0, v1))
    if 590 < v1 - v0 < 620:
        if 240 < u1 - u0 < 260:
            stalls.append((u0, v0, u1, v1))
        elif 340 < u1 - u0 < 360:
            ada.append((u0, v0, u1, v1))
stalls.sort(key=lambda s: (round(s[1], -2), s[0])); ada.sort()
STALL_G = unary_union([box(*s) for s in stalls + ada])

F = {}
F['車道'] = at((4000, 900), (1750, 300), (1300, 150), (2250, 150), (500, 800), (1750, -400)).difference(STALL_G)
_R = box(93, -737, 1150, -132)       # 無障礙車位 350 = 車位 200 ＋ 斜線通道 150（原圖分割線）
F['無障礙通道斜線區'] = unary_union([FACES[i] for i in TREE.query(_R) if FACES[i] is not BIG and _R.contains(FACES[i].representative_point())
                                   and 1e4 < FACES[i].area and FACES[i].bounds[2] - FACES[i].bounds[0] < 170])
F['北側植栽帶'] = fill(at((600, -60), (4000, -60)))
F['西南側植栽帶'] = fill(at((7250, 1600)))                        # 西側喬木帶＋南側植栽帶＋東端圓頭（原圖為同一封閉面）
F['西側喬木帶(範圍外)'] = fill(lasso((-420, -1500, -100, -15)))
F['南側人字鋪磚步道'] = at((2000, 2070), (5500, 2070))
F['中央草坪活動區'] = at((13300, -1300))
F['東側步道'] = fill(at((10000, 1610)))
EAST = SITE.intersection(box(7990, -4000, 17000, 3000))
F['東側草坪'] = fill(lasso(EAST, exclude=unary_union([F['東側步道'], F['中央草坪活動區']]))).difference(F['東側步道']).difference(F['中央草坪活動區'])
ENV = {}
ENV['排球場'] = [Polygon(at(s).exterior) for s in ((6950, -1000), (8250, -1000), (9550, -1000), (10850, -1000))]
ENV['圓角場地(待判讀)'] = at((3000, -2100))
ENV['水溝(水面)'] = at((10500, 2950), (5000, 5600))
ENV['水溝跨越橋'] = at((7700, 4300))
ENV['南側既有停車場鋪面'] = fill(at((1500, 3700), (6000, 3500)))
ENV['綜合工廠'] = Polygon(at((700, 5500)).exterior)
ENV['南側建物群'] = fill(lasso((8700, 5150, 11300, 7400), min_area=2e4))
ENV['東南側建物群'] = fill(lasso((13700, 2600, 15800, 7300), min_area=2e4))
ENV['西側人行道'] = at((-1400, 500))
ENV['既有道路區塊'] = at((8300, 3300))

# ---- 符號：以同心圓「中心標記」辨識（不靠人工點位）
marks = []
for o in REF:
    p = o['orig']
    if o['kind'] != 'curve' or len(p) < 12 or math.dist(p[0], p[-1]) > 1:
        continue
    us = [q[0] for q in p]; vs = [q[1] for q in p]
    d = max(max(us) - min(us), max(vs) - min(vs))
    if d <= 60:
        marks.append(((min(us) + max(us)) / 2, (min(vs) + max(vs)) / 2, d, o['lw']))
centers = []
for m in sorted(marks, key=lambda m: -m[2]):
    for c in centers:
        if math.dist(c[:2], m[:2]) < 25:
            c[3].append(round(m[2])); break
    else:
        centers.append([m[0], m[1], m[3], [round(m[2])]])
SYM = []                      # (種類, u, v)
for u, v, lw, ds in centers:
    ds = sorted(ds)
    if len(ds) == 4 and abs(ds[-1] - 49) <= 3 and abs(ds[0] - 11) <= 2:          # 同心圓 Ø11/19/36/49
        SYM.append(('喬木A', u, v))
    elif lw == 0.12 and SITE.buffer(300).contains(Point(u, v)) and ds[-1] < 50:  # 細線（0.12）同心圓 Ø6/11/13/43
        SYM.append(('喬木B', u, v))
    elif abs(ds[-1] - 11) <= 2 and len(ds) == 3:                                  # 同心圓 Ø6/11/11
        SYM.append(('灌木E', u, v))
dedup = []
for s in SYM:
    if all(not (s[0] == t[0] and math.dist(s[1:], t[1:]) < 120) for t in dedup):
        dedup.append(s)
SYM = dedup
for o in REF:                 # 封閉圓形符號：小喬木C（Ø310）、特殊喬木D（Ø327）
    p = o['orig']
    if o['kind'] != 'curve' or len(p) < 30 or math.dist(p[0], p[-1]) > 3:
        continue
    us = [q[0] for q in p]; vs = [q[1] for q in p]
    w, h = max(us) - min(us), max(vs) - min(vs)
    if 280 < w < 340 and 280 < h < 340:
        c = ((min(us) + max(us)) / 2, (min(vs) + max(vs)) / 2)
        if all(math.dist(c, s[1:]) > 50 for s in SYM):
            SYM.append(('特殊喬木D' if w > 320 else '小喬木C', *c))
spiky = [o for o in REF if o['lw'] == 0.6 and 9300 < o['pts'][0][0] < 9800 and 1250 < o['pts'][0][1] < 1700]   # 無中心標記之刺狀符號
if spiky:
    us = [q[0] for o in spiky for q in o['pts']]; vs = [q[1] for o in spiky for q in o['pts']]
    SYM.append(('灌木F', (min(us) + max(us)) / 2, (min(vs) + max(vs)) / 2))
SYMDIA = {'喬木A': 485, '喬木B': 300, '小喬木C': 310, '特殊喬木D': 327, '灌木E': 150, '灌木F': 250}     # 圖面符號直徑（量測）

# ---- 排球場網／柱（由球場外框推算：網位於長邊中點）
NETS = []
for c in ENV['排球場']:
    q = list(c.minimum_rotated_rectangle.exterior.coords)[:4]
    e = sorted([(q[i], q[(i + 1) % 4]) for i in range(4)], key=lambda s: -math.dist(*s))
    (a1, a2), (b1, b2) = e[0], e[1]
    m1 = ((a1[0] + a2[0]) / 2, (a1[1] + a2[1]) / 2); m2 = ((b1[0] + b2[0]) / 2, (b1[1] + b2[1]) / 2)
    L = math.dist(m1, m2); dx, dy = (m2[0] - m1[0]) / L, (m2[1] - m1[1]) / L
    NETS.append(((m1[0] - dx * 100, m1[1] - dy * 100), (m2[0] + dx * 100, m2[1] + dy * 100), round(math.dist(*e[0])), round(L)))

# =============================================================== 5. 可修改尺寸參數（推估者標 *）
PARAM = {
    '地面高程': (0, '全區以 z=0 平坦處理；原圖無高程資料*'),
    '現況地面高': (-3, '周邊現況地面（低於鋪面以免重疊閃爍）*'),
    '鋪面面高': (0, '車道、步道、停車格以面表示，未建厚度*'),
    '植栽帶高': (15, '植栽帶以緣石頂高擠出*'),
    '草坪面高': (2, '*'),
    '排球場面高': (1, '*'),
    '球網高': (243, '男子網高；女子 224*'),
    '網柱徑': (10, '*'),
    '水面高': (-60, '水溝以水面下凹表示*'),
    '橋面高': (30, '*'),
    '綜合工廠高': (900, '單層廠房*'),
    '南側建物群高': (1500, '約 4 層*'),
    '東南側建物群高': (1800, '約 5 層*'),
    '圓角場地面高': (1, '*'),
    '喬木A高': (800, '冠幅取圖面 485；樹高*'),
    '喬木B高': (600, '冠幅取圖面 300；樹高*'),
    '小喬木C高': (450, '冠幅取圖面 310；樹高*'),
    '特殊喬木D高': (500, '冠幅取圖面 327；樹高*'),
    '灌木E高': (120, '冠幅取圖面 150；高度*'),
    '灌木F高': (150, '冠幅取圖面 250；高度*'),
    '柏科高': (650, '冠幅 260*'),
    '實測樹木高': (700, 'A1-02 只有樹位，樹高推估*'),
    '實測樹木冠幅': (400, 'A1-02 只有樹位，冠幅推估*'),
}
PV = {k: v[0] for k, v in PARAM.items()}

# =============================================================== 6. 場景清單
MAT = {
    '車道瀝青': (70, 70, 72), '停車格': (150, 160, 150), '無障礙車位': (60, 110, 190), '無障礙斜線區': (235, 200, 60),
    '白色標線': (245, 245, 245), '人字鋪磚': (176, 120, 90), '東側步道鋪面': (200, 170, 130), '植栽帶': (95, 140, 70),
    '草坪': (140, 190, 90), '中央草坪活動區': (120, 180, 80), '排球場': (40, 110, 180), '圓角場地': (190, 90, 70),
    '水面': (90, 150, 190), '橋面': (170, 170, 165), '既有停車場': (110, 110, 112), '綜合工廠': (205, 195, 180),
    '南側建物群': (210, 205, 195), '東南側建物群': (200, 200, 205), '人行道': (185, 180, 170), '既有道路': (120, 120, 122),
    '現況地面': (215, 210, 195), '球網': (240, 240, 240), '網柱': (90, 90, 95), '樹幹': (100, 75, 50),
    '喬木A樹冠': (70, 135, 65), '喬木B樹冠': (55, 115, 60), '小喬木C樹冠': (100, 160, 80), '特殊喬木D樹冠': (200, 120, 150),
    '灌木E': (90, 150, 70), '灌木F': (110, 140, 60), '柏科': (40, 95, 55), '球場燈桿': (90, 90, 95), '燈具': (255, 240, 170),
    '實測建物': (215, 208, 196), '待拆除建物': (220, 150, 140), '現況地形': (175, 185, 140), '實測樹冠': (85, 125, 75),
}
ALPHA = {'水面': 0.6, '球網': 0.45, '待拆除建物': 0.5}
ITEMS = []        # (名稱, 標籤, polygon, z0, z1, 材質, 屬性)


def add(name, tag, g, z0, z1, mat, attrs=None):
    ps = [g] if isinstance(g, Polygon) else list(getattr(g, 'geoms', []))
    ps = [p for p in ps if isinstance(p, Polygon) and p.area > 2000 and p.is_valid]
    for k, p in enumerate(ps):
        ITEMS.append((name if len(ps) == 1 else f'{name}-{k + 1}', tag, p, z0, z1, mat, attrs or {}))


add('現況地面', '01_現況_地面', Polygon(FR).difference(SITE), '現況地面高', '現況地面高', '現況地面', {'來源': 'PDF 圖框範圍'})
for i, c in enumerate(ENV['排球場']):
    add(f'排球場{i + 1}', '02_現況_排球場', c, '排球場面高', '排球場面高', '排球場', {'來源': 'PDF 封閉面', '量測': f'{NETS[i][3]}×{NETS[i][2]} cm'})
add('圓角場地(待判讀)', '06_現況_圓角場地', ENV['圓角場地(待判讀)'], '圓角場地面高', '圓角場地面高', '圓角場地', {'來源': 'PDF 封閉面', '備註': '用途待確認'})
add('水溝水面', '04_現況_水溝', ENV['水溝(水面)'], '水面高', '水面高', '水面', {'來源': 'PDF 封閉面'})
add('水溝跨越橋', '04_現況_水溝', ENV['水溝跨越橋'], '地面高程', '橋面高', '橋面', {'來源': 'PDF 封閉面'})
add('南側既有停車場', '05_現況_南側停車場', ENV['南側既有停車場鋪面'], '鋪面面高', '鋪面面高', '既有停車場', {'來源': 'PDF 封閉面'})
add('綜合工廠', '03_現況_建物', ENV['綜合工廠'], '地面高程', '綜合工廠高', '綜合工廠', {'來源': 'PDF 斜線建物', '高度': '推估'})
add('南側建物群', '03_現況_建物', ENV['南側建物群'], '地面高程', '南側建物群高', '南側建物群', {'來源': 'PDF 斜線建物', '高度': '推估'})
add('東南側建物群', '03_現況_建物', ENV['東南側建物群'], '地面高程', '東南側建物群高', '東南側建物群', {'來源': 'PDF 斜線建物', '高度': '推估'})
add('西側人行道', '07_現況_道路人行道', ENV['西側人行道'], '鋪面面高', '鋪面面高', '人行道', {'來源': 'PDF 封閉面'})
add('既有道路區塊', '07_現況_道路人行道', ENV['既有道路區塊'], '鋪面面高', '鋪面面高', '既有道路', {'來源': 'PDF 封閉面'})
add('車道', '10_配置1_車道', F['車道'], '鋪面面高', '鋪面面高', '車道瀝青', {'來源': 'PDF 封閉面'})
for i, s in enumerate(stalls):
    add(f'車位{i + 1:02d}', '11_配置1_停車格', box(*s), '鋪面面高', '鋪面面高', '停車格', {'尺寸': f'{s[2] - s[0]:.0f}×{s[3] - s[1]:.0f} cm', '來源': 'PDF 矩形'})
for i, s in enumerate(ada):
    add(f'無障礙車位{i + 1}', '12_配置1_無障礙車位', box(*s).difference(F['無障礙通道斜線區']), '鋪面面高', '鋪面面高', '無障礙車位', {'尺寸': f'{s[2] - s[0]:.0f}×{s[3] - s[1]:.0f} cm', '來源': 'PDF 矩形'})
add('無障礙通道斜線區', '12_配置1_無障礙車位', F['無障礙通道斜線區'], '鋪面面高', '鋪面面高', '無障礙斜線區', {'來源': 'PDF 封閉面'})
add('南側人字鋪磚步道', '20_配置1_步道', F['南側人字鋪磚步道'], '鋪面面高', '鋪面面高', '人字鋪磚', {'來源': 'PDF 封閉面'})
add('東側步道', '20_配置1_步道', F['東側步道'], '鋪面面高', '鋪面面高', '東側步道鋪面', {'來源': 'PDF 封閉面（曲線）'})
add('中央草坪活動區', '21_配置1_中央草坪活動區', F['中央草坪活動區'], '草坪面高', '草坪面高', '中央草坪活動區', {'來源': 'PDF 封閉面（橢圓）'})
add('東側草坪', '31_配置1_草坪', F['東側草坪'], '草坪面高', '草坪面高', '草坪', {'來源': 'PDF 封閉面'})
for nm in ('北側植栽帶', '西南側植栽帶', '西側喬木帶(範圍外)'):
    add(nm, '30_配置1_植栽帶', F[nm], '地面高程', '植栽帶高', '植栽帶', {'來源': 'PDF 封閉面', '高度': '推估'})

MARK = unary_union([g for s in stalls + ada for g in (box(s[0], s[1], s[0] + 10, s[3]), box(s[2] - 10, s[1], s[2], s[3]))])
MARKS = list(MARK.geoms) if hasattr(MARK, 'geoms') else [MARK]

OBJS = [(k, u, v, '32_配置1_喬木' if k[0] in '喬小特' else '33_配置1_灌木') for k, u, v in SYM]
OBJS += [('柏科', u, v, '34_現況保留_柏科(設計dxf)') for u, v in CYP]
LIGHTS = [(6290, -350), (7604, -350), (8911, -350), (10218, -350), (11530, -350)]          # 前版建議案（預設隱藏）
OBJS += [('球場燈', u, v, '90_建議_球場照明(非原圖)') for u, v in LIGHTS]
labels = [(f'{i + 1}', (s[0] + s[2]) / 2, (s[1] + s[3]) / 2) for i, s in enumerate(stalls)] + \
         [(f'無{i + 1}', (s[0] + s[2]) / 2, (s[1] + s[3]) / 2) for i, s in enumerate(ada)]

# =============================================================== 7. 概念球場 DXF（位置未定：置於圖框西側並預設隱藏）
CONC = []
ox = FU0 - 2000
for f in CONCEPTS:
    d = ezdxf.readfile(f)
    sc = 0.1 if d.header.get('$INSUNITS', 4) == 4 else 1.0
    ls = []
    for e in d.modelspace():
        if e.dxftype() in ('TEXT', 'MTEXT', 'DIMENSION', 'INSERT', 'POINT'):
            continue
        try:
            pts = [(q.x * sc, q.y * sc) for q in ezpath.make_path(e).flattening(2)]
        except Exception:
            continue
        if len(pts) > 1:
            ls.append(pts)
    xs = [p[0] for ps in ls for p in ps]; ys = [p[1] for ps in ls for p in ps]
    w = max(xs) - min(xs)
    CONC.append((os.path.splitext(os.path.basename(f))[0].split('-', 1)[-1], ox - w - min(xs), -max(ys) + FV0 * -1 - 0, ls))
    ox -= w + 1500

# =============================================================== 7b. A1-02 現況實測圖（DXF，選用 --survey=）
#   對位：實測圖 WALL 範圍線與設計.dxf AD 範圍線共 6 個頂點，平移 (+87426.7, +11.0) 後差 ≤2 cm；
#         綜合工廠實測面積 269.6 m² 與配置1 圖面 272.7 m² 相符
#   高程：實測 z(cm) ＝ (高程 m − 46.76) × 100（B.M ±0 ＝ 46.76 m，由 98120 高程點文字與 z 值反算）
#   模型 z=0 ＝ 基地現況地面（基地周邊高程點中位數），其餘依實測高程換算
HIDDEN = {'90_建議_球場照明(非原圖)', '80_概念圖_有頂球場(位置未定)', '00_參考底圖_設計dxf實測線', '00_參考底圖_配置1PDF線稿'}
SV = dict(lines=[], texts=[], terrain=None, trees=[], datum=None, bld=[])
if SURVEY_DXF:
    import matplotlib.tri as mtri
    sm = ezdxf.readfile(SURVEY_DXF).modelspace()
    SDX, SDY = 87426.7, 11.0

    def suv(x, y):
        return (x + SDX - X0, Y0 - (y + SDY))
    CLIP = box(FU0 - 1000, FV0 - 1000, FU1 + 1000, FV1 + 1000)     # 實測線範圍
    FRB = box(FU0, FV0, FU1, FV1)                                     # 建物、樹木：中心位於配置1 圖框內
    spot = [(*suv(e.dxf.insert.x, e.dxf.insert.y), e.dxf.insert.z) for e in sm.query('INSERT[layer=="98120"]')]
    DZ = float(np.median([z for u, v, z in spot if SITE.buffer(1000).contains(Point(u, v))]))
    SV['datum'] = round(46.76 + DZ / 100, 2)
    smp = [q for q in spot if CLIP.buffer(3000).contains(Point(q[0], q[1]))]
    for e in sm.query('LWPOLYLINE[layer=="98111" | layer=="98112"]'):
        smp += [(*suv(x, y), e.dxf.elevation) for x, y in e.get_points('xy')]
    smp = np.array([q for q in smp if CLIP.buffer(3000).contains(Point(q[0], q[1]))])
    _lin = mtri.LinearTriInterpolator(mtri.Triangulation(smp[:, 0], smp[:, 1]), smp[:, 2])

    def gz(u, v):                       # 模型高程（cm，z=0＝基地地面）
        z = _lin(u, v)
        z = float(smp[np.argmin(np.hypot(smp[:, 0] - u, smp[:, 1] - v)), 2]) if np.ma.is_masked(z) else float(z)
        return z - DZ
    # ---- 地形網格（400 cm，基地範圍內不建，由配置1 鋪面取代）
    st = 400
    us = np.arange(FU0, FU1 + st, st); vs = np.arange(FV0, FV1 + st, st)
    TV, TI, TF = [], {}, []
    for j in range(len(vs) - 1):
        for i in range(len(us) - 1):
            if SITE.contains(Point(us[i] + st / 2, vs[j] + st / 2)):
                continue
            ids = []
            for a, b in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)):
                if (a, b) not in TI:
                    TI[(a, b)] = len(TV) + 1; TV.append((us[a], vs[b], gz(us[a], vs[b])))
                ids.append(TI[(a, b)])
            TF += [(ids[0], ids[1], ids[2]), (ids[0], ids[2], ids[3])]
    SV['terrain'] = (TV, TF)
    # ---- 建物：93110 線（含未閉合）封閉成面；屋頂高＝線段實測 z；地面＝地形內插
    bl = []
    for e in sm.query('LWPOLYLINE[layer=="93110"]'):
        q = [suv(x, y) for x, y in e.get_points('xy')]
        q = [(round(a, 0), round(b, 0)) for a, b in q]
        if len(set(q)) > 1 and CLIP.intersects(LineString(q)):
            bl.append((LineString(q + ([q[0]] if e.closed else [])), e.dxf.elevation))
    lab = [(suv(t.dxf.insert.x, t.dxf.insert.y), t.dxf.text) for t in sm.query('TEXT[layer=="93110A"]')]
    for k, poly in enumerate(sorted((p for p in polygonize(unary_union([l for l, _ in bl])) if p.area > 5e4), key=lambda p: -p.area)):
        c = poly.representative_point()
        if not FRB.contains(c):
            continue
        ring_ = poly.exterior.buffer(2)
        w = defaultdict(float)
        for l, z in bl:
            if l.distance(poly.exterior) < 1:
                w[round(z)] += l.intersection(ring_).length
        roof = max(w, key=w.get) - DZ
        g0 = gz(c.x, c.y)
        fl = sorted({t for q, t in lab if poly.contains(Point(q))})
        inside = SITE.contains(c)
        clash = not inside and poly.intersection(ENV['南側既有停車場鋪面']).area > 0.3 * poly.area
        nm = f'現況建物_{"/".join(fl) or "未標註"}' + ('(基地內・配置1將拆除)' if inside else '(已拆除・現為停車場)' if clash else '')
        SV['bld'].append(dict(名稱=nm, 樓層=fl, 面積_m2=round(poly.area / 1e4, 1), 屋頂高程_m=round(SV['datum'] + roof / 100, 2),
                              地面高程_m=round(SV['datum'] + g0 / 100, 2), 建物高_cm=round(roof - g0), 基地內=inside, 已拆除=clash, 中心=(round(c.x), round(c.y))))
        add(nm, '03b_現況_基地內既有建物(配置1將拆除)' if inside else '03c_現況_已拆除建物(業主確認)' if clash else '03_現況_建物(A1-02實測高度)',
            poly, round(min(g0, -3), 1), round(roof, 1), '待拆除建物' if inside or clash else '實測建物',
            {'來源': 'A1-02 現況實測圖 93110', '樓層構造標註': '/'.join(fl) or '無', '屋頂高程': f'{SV["datum"] + roof / 100:.2f} m',
             '地面高程': f'{SV["datum"] + g0 / 100:.2f} m', '建物高': f'{roof - g0:.0f} cm（實測屋頂高程－地形內插）'})
    # ---- 樹木（96920A～E 獨立樹符號）
    for e in sm.query('INSERT'):
        if e.dxf.layer.startswith('96920'):
            u, v = suv(e.dxf.insert.x, e.dxf.insert.y)
            if FRB.contains(Point(u, v)):
                near = min((math.dist((u, v), (a, b)) for _, a, b in SYM), default=1e9)
                SV['trees'].append((e.dxf.layer[-1], u, v, round(gz(u, v)), near < 150, SITE.contains(Point(u, v))))
    # ---- 實測線（3D，保留弧線；z＝實測高程換算，0 m 註記圖元置於 -9）
    def zf(z):
        return -9 if z <= -4000 else round(z - DZ, 1)
    for e in sm:
        t = e.dxftype()
        if t in ('TEXT', 'MTEXT', 'HATCH', 'DIMENSION', 'LEADER', 'IMAGE', 'POINT') or e.dxf.layer in ('f-text', '水利地'):
            continue
        subs = list(e.virtual_entities()) if t == 'INSERT' else [e]
        for x in subs:
            if x.dxftype() in ('TEXT', 'MTEXT', 'HATCH', 'ATTRIB', 'POINT', 'INSERT'):
                continue
            try:
                pth = ezpath.make_path(x)
                ps = [(*suv(q.x, q.y), zf(q.z)) for q in pth.flattening(2)]
            except Exception:
                continue
            if len(ps) > 1 and LineString([p[:2] for p in ps]).intersects(CLIP) and LineString([p[:2] for p in ps]).length > 1:
                SV['lines'].append(ps)
    for t in sm.query('TEXT'):
        u, v = suv(t.dxf.insert.x, t.dxf.insert.y)
        if CLIP.contains(Point(u, v)) and t.dxf.layer != 'f-text' and t.dxf.text.strip():
            SV['texts'].append((t.dxf.text.strip(), u, v, zf(t.dxf.insert.z)))
    for i, it in enumerate(ITEMS):                     # 配置1 圖上的建物（高度推估）改由實測建物取代，預設隱藏
        if it[1] == '03_現況_建物':
            ITEMS[i] = (it[0], '03_現況_建物(配置1圖・高度推估)') + it[2:]
    HIDDEN |= {'03_現況_建物(配置1圖・高度推估)', '03b_現況_基地內既有建物(配置1將拆除)', '03c_現況_已拆除建物(業主確認)', '08_現況_地形(A1-02實測高程)',
               '00_參考底圖_A1-02現況實測線', '00_參考底圖_A1-02註記與高程點'}
    cnt_t = defaultdict(int)
    for c, u, v, z, ov, ins in SV['trees']:
        cnt_t[c] += 1
        OBJS.append((f'實測樹木{c}', u, v, '35_現況_實測樹木(A1-02)'))

# =============================================================== 8. 底圖影像
pg.crop((FRAME[0], FRAME[1], FRAME[2], FRAME[3])).to_image(resolution=200).save(os.path.join(OUT, '配置1_底圖.png'))
IMG_W = (FRAME[2] - FRAME[0]) * A


# =============================================================== 9. Ruby 腳本
def ring(coords):
    out = []
    for u, v in list(coords)[:-1]:
        q = (round(u, 1), round(-v, 1))
        if out and math.dist(q, out[-1]) < 0.5:
            continue
        out.append(q)
    if len(out) > 2 and math.dist(out[0], out[-1]) < 0.5:
        out.pop()
    return out


def flat(r):
    return '[' + ','.join(f'{a},{b}' for a, b in r) + ']'


rb = ['# encoding: UTF-8',
      '# ======================================================================',
      '# 臺中高工停車場「配置1」可編輯 SketchUp 景觀模型（gen_skp_layout1.py 產生）',
      '# 使用：SketchUp「視窗 → Ruby 主控台」輸入  load "C:/路徑/tcivs_配置1.rb"  ，完成後另存 .skp',
      '#       配置1_底圖.png 請與本檔放在同一資料夾（自動匯入為可隱藏底圖）',
      '# 單位 cm、1:1；X=東、Y=北；局部原點＝設計.dxf (248900, -191382)',
      '# 幾何皆取自原始 PDF 向量封閉面；下列 P 為可修改尺寸參數（* 為推估值），修改後重新執行即可',
      '# ======================================================================',
      'P = {']
for k, (v, note) in PARAM.items():
    rb.append(f'  "{k}" => {v},   # {note}')
rb += ['}',
       'model = Sketchup.active_model',
       'model.start_operation("配置1 模型", true)',
       'begin; model.options["UnitsOptions"]["LengthUnit"] = 3; rescue; end   # 顯示單位：公分',
       'ENTS = model.active_entities',
       'def pt(x, y, z) Geom::Point3d.new(x.cm, y.cm, z.cm) end',
       'def tag(n) m = Sketchup.active_model; m.layers[n] || m.layers.add(n) end',
       'def mat(n, r, g, b, a = 1.0) m = Sketchup.active_model.materials; x = m[n] || m.add(n); x.color = Sketchup::Color.new(r, g, b); x.alpha = a; x end',
       'def zz(v) v.is_a?(String) ? P[v] : v end',
       'def pts(a, h) (0...a.length / 2).map { |i| pt(a[2 * i], a[2 * i + 1], h) } end',
       'def pts3(a) (0...a.length / 3).map { |i| pt(a[3 * i], a[3 * i + 1], a[3 * i + 2]) } end',
       '# 連續短邊且轉角小者焊成曲線（保留原圖曲線，可整條選取；SketchUp 2020.1 以上）',
       'def weld_curves(ents, face)',
       '  return unless ents.respond_to?(:weld)',
       '  face.loops.each do |lp|',
       '    es = lp.edges; run = []',
       '    es.each_with_index do |e, i|',
       '      nx = es[(i + 1) % es.length]',
       '      a = e.line[1].angle_between(nx.line[1]); a = Math::PI - a if a > Math::PI / 2',
       '      if e.length < 150.cm && nx.length < 150.cm && a < 0.35',
       '        run << e unless run.include?(e); run << nx',
       '      else',
       '        (ents.weld(run) rescue nil) if run.length >= 3; run = []',
       '      end',
       '    end',
       '    (ents.weld(run) rescue nil) if run.length >= 3',
       '  end',
       'end',
       '# 物件：獨立群組＋中文名稱＋標籤＋材質＋屬性；z0==z1 為面，否則擠出',
       'def slab(parent, name, tg, outer, holes, z0, z1, m, attrs = {})',
       '  g = parent.add_group; g.name = name; g.layer = tag(tg); e = g.entities',
       '  begin',
       '    h0 = zz(z0); h1 = zz(z1)',
       '    f = e.add_face(pts(outer, h0))',
       '    holes.each { |hp| hf = e.add_face(pts(hp, h0)); hf.erase! if hf && hf.valid? }',
       '    f = e.grep(Sketchup::Face).max_by(&:area)',
       '    if f',
       '      f.reverse! if f.normal.z < 0',
       '      weld_curves(e, f)',
       '      f.pushpull((h1 - h0).cm) if h1 > h0',
       '    end',
       '    e.grep(Sketchup::Face).each { |x| x.material = m }',
       '  rescue => err',
       '    puts "略過 #{name}：#{err}"',
       '  end',
       '  attrs.each { |k, v| g.set_attribute("TCIVS", k, v) }',
       '  g.set_attribute("TCIVS", "底高", z0.to_s); g.set_attribute("TCIVS", "頂高", z1.to_s)',
       '  g',
       'end',
       'def cyl(e, r, z0, h, m, seg = 16)',
       '  c = e.add_circle(Geom::Point3d.new(0, 0, z0.cm), Z_AXIS, r.cm, seg); f = e.add_face(c)',
       '  f.reverse! if f.normal.z < 0; f.pushpull(h.cm); e.grep(Sketchup::Face).each { |x| x.material = m }',
       'end',
       'def ball(e, r, zc, m, sq = 1.0)',
       '  g = e.add_group; ge = g.entities; ctr = Geom::Point3d.new(0, 0, 0)',
       '  path = ge.add_circle(ctr, Z_AXIS, (r * 1.2).cm, 24); prof = ge.add_face(ge.add_circle(ctr, X_AXIS, r.cm, 24))',
       '  prof.followme(path); ge.erase_entities(path.select(&:valid?)); ge.grep(Sketchup::Face).each { |x| x.material = m }',
       '  g.transform!(Geom::Transformation.translation([0, 0, zc.cm]) * Geom::Transformation.scaling(1, 1, sq))',
       'end',
       'def cone(e, r, z0, h, m)',
       '  g = e.add_group; ge = g.entities',
       '  path = ge.add_circle(Geom::Point3d.new(0, 0, z0.cm), Z_AXIS, r.cm, 24)',
       '  prof = ge.add_face([Geom::Point3d.new(0, 0, z0.cm), Geom::Point3d.new(r.cm, 0, z0.cm), Geom::Point3d.new(0, 0, (z0 + h).cm)])',
       '  prof.followme(path); ge.erase_entities(path.select(&:valid?)); ge.grep(Sketchup::Face).each { |x| x.material = m }',
       'end',
       ]
for k, (r, g, b) in MAT.items():
    rb.append(f'mat("{k}", {r}, {g}, {b}, {ALPHA.get(k, 1.0)})')
TAGS = sorted({i[1] for i in ITEMS} | {o[3] for o in OBJS} |
              {'00_參考底圖_配置1PDF影像', '00_參考底圖_配置1PDF線稿', '00_參考底圖_設計dxf實測線', '11_配置1_停車格標線',
               '13_配置1_車位編號', '80_概念圖_有頂球場(位置未定)'} |
              ({'08_現況_地形(A1-02實測高程)', '00_參考底圖_A1-02現況實測線', '00_參考底圖_A1-02註記與高程點'} if SURVEY_DXF else set()))
for t in TAGS:
    rb.append(f'tag("{t}")')
rb += ['ROOT = ENTS.add_group; ROOT.name = "臺中高工停車場_配置1"; R = ROOT.entities', 'MT = model.materials']
iu, iv = uv(FRAME[0], FRAME[3])
rb += ['# ---- 參考底圖（可隱藏）：PDF 影像',
       'begin',
       '  png = File.join(File.dirname(__FILE__), "配置1_底圖.png")',
       '  if File.exist?(png)',
       '    ig = R.add_group; ig.name = "參考底圖_配置1PDF影像"; ig.layer = tag("00_參考底圖_配置1PDF影像")',
       f'    ig.entities.add_image(png, pt({iu:.1f}, {-iv:.1f}, -10), {IMG_W:.1f}.cm); ig.locked = true',
       '  else',
       '    puts "找不到 配置1_底圖.png，略過影像底圖"',
       '  end',
       'rescue => err',
       '  puts "影像底圖略過：#{err}"',
       'end']


def ref_block(name, tg, lines, z):
    out = [f'g = R.add_group; g.name = "{name}"; g.layer = tag("{tg}"); ge = g.entities', 'dl = [']
    for ps in lines:
        r = [(round(u, 1), round(-v, 1)) for u, v in ps]
        r = [p for i, p in enumerate(r) if i == 0 or math.dist(p, r[i - 1]) >= 0.3]
        if len(r) > 1:
            out.append(flat(r) + ',')
    out += [']', f'dl.each {{ |a| q = pts(a, {z}); begin; (q.length > 2 ? ge.add_curve(q) : ge.add_line(q[0], q[1])); rescue; end }}', 'g.locked = true']
    return out


# ---- 參考線稿另存為獨立腳本（線條數多，合在主腳本易使 SketchUp 當機；需要時再載入）
EXTRA = {}
REF_HEAD = ['# encoding: UTF-8', '# 參考線稿（gen_skp_layout1.py 產生）：請先載入 tcivs_配置1.rb 或開啟 tcivs_配置1.skp，再於 Ruby 主控台 load 本檔',
            'model = Sketchup.active_model', 'model.start_operation("載入參考線稿", true)',
            'def pt(x, y, z) Geom::Point3d.new(x.cm, y.cm, z.cm) end',
            'def tag(n) m = Sketchup.active_model; m.layers[n] || m.layers.add(n) end',
            'def pts(a, h) (0...a.length / 2).map { |i| pt(a[2 * i], a[2 * i + 1], h) } end',
            'def pts3(a) (0...a.length / 3).map { |i| pt(a[3 * i], a[3 * i + 1], a[3 * i + 2]) } end',
            'R = model.active_entities']


def ref_file(fname, tg, body):
    EXTRA[fname] = REF_HEAD + body + [f'model.layers["{tg}"].visible = true', 'model.commit_operation',
                                      f'puts "{fname} 載入完成（標籤 {tg}）"']


ref_file('參考線稿_配置1PDF.rb', '00_參考底圖_配置1PDF線稿', ['# 配置1 PDF 原圖全部向量線（曲線保留為 curve）'] +
         ref_block('參考底圖_配置1PDF線稿', '00_參考底圖_配置1PDF線稿', [o['pts'] for o in REF], -8))
ref_file('參考線稿_設計dxf實測線.rb', '00_參考底圖_設計dxf實測線', ref_block('參考底圖_設計dxf實測線', '00_參考底圖_設計dxf實測線', SURVEY, -9))
if SURVEY_DXF:
    body = ['# A1-02 現況實測圖 3D 線（z＝實測高程換算；弧線以曲線保留）',
            'g = R.add_group; g.name = "參考底圖_A1-02現況實測線"; g.layer = tag("00_參考底圖_A1-02現況實測線"); ge = g.entities', 'dl = [']
    for ps in SV['lines']:
        r = [(round(u, 1), round(-v, 1), z) for u, v, z in ps]
        r = [q for i, q in enumerate(r) if i == 0 or math.dist(q, r[i - 1]) >= 0.3]
        if len(r) > 1:
            body.append('[' + ','.join(f'{a},{b},{c}' for a, b, c in r) + '],')
    body += [']', 'dl.each { |a| q = pts3(a); begin; (q.length > 2 ? ge.add_curve(q) : ge.add_line(q[0], q[1])); rescue; end }', 'g.locked = true']
    ref_file('參考線稿_A1-02現況實測線.rb', '00_參考底圖_A1-02現況實測線', body)
for fn, L in EXTRA.items():
    open(os.path.join(OUT, fn), 'w', encoding='utf-8').write('\n'.join(L))
if SURVEY_DXF:
    rb += ['g = R.add_group; g.name = "參考底圖_A1-02註記與高程點"; g.layer = tag("00_參考底圖_A1-02註記與高程點"); ge = g.entities']
    for t, u, v, z in SV['texts']:
        rb.append(f'ge.add_text("{t}", pt({u:.1f}, {-v:.1f}, {z}))')
    rb.append('g.locked = true')
    TV, TF = SV['terrain']
    rb += [f'# ---- 現況地形（A1-02 高程點＋等高線內插，網格 400 cm；模型 z=0 ＝ 高程 {SV["datum"]:.2f} m）',
           'TV = [' + ','.join(f'{u:.0f},{-v:.0f},{z:.0f}' for u, v, z in TV) + ']',
           'TF = [' + ','.join(f'{a},{b},{c}' for a, b, c in TF) + ']',
           'g = R.add_group; g.name = "現況地形(A1-02實測高程)"; g.layer = tag("08_現況_地形(A1-02實測高程)")',
           f'g.set_attribute("TCIVS", "高程基準", "模型 z=0 ＝ 高程 {SV["datum"]:.2f} m（實測 B.M ±0 ＝ 46.76 m）")',
           'mesh = Geom::PolygonMesh.new(TV.length / 3, TF.length / 3)',
           '(0...TV.length / 3).each { |i| mesh.add_point(pt(TV[3 * i], TV[3 * i + 1], TV[3 * i + 2])) }',
           '(0...TF.length / 3).each { |i| mesh.add_polygon(TF[3 * i], TF[3 * i + 1], TF[3 * i + 2]) }',
           'g.entities.add_faces_from_mesh(mesh, 12, MT["現況地形"], MT["現況地形"])']
rb.append('# ---- 物件（每項為獨立群組）')
for name, tg, p, z0, z1, m, attrs in ITEMS:
    holes = '[' + ','.join(flat(ring(r.coords)) for r in p.interiors if len(ring(r.coords)) >= 3) + ']'
    at_ = '{' + ', '.join(f'"{k}" => "{v}"' for k, v in attrs.items()) + '}'
    q = lambda z: f'"{z}"' if isinstance(z, str) else z
    rb.append(f'slab(R, "{name}", "{tg}", {flat(ring(p.exterior.coords))}, {holes}, {q(z0)}, {q(z1)}, MT["{m}"], {at_})')
rb.append('mk = R.add_group; mk.name = "停車格標線"; mk.layer = tag("11_配置1_停車格標線")')
for i, p in enumerate(MARKS):
    rb.append(f'slab(mk.entities, "標線{i + 1}", "11_配置1_停車格標線", {flat(ring(p.exterior.coords))}, [], 1, 1, MT["白色標線"])')
for i, (a, b, W, L) in enumerate(NETS):
    rb += [f'ng = R.add_group; ng.name = "排球場{i + 1}_球網與網柱"; ng.layer = tag("02_現況_排球場"); ng.set_attribute("TCIVS", "備註", "網位於球場長邊中點，柱距邊線 100 cm（推估）")',
           f'[[{a[0]:.1f}, {-a[1]:.1f}], [{b[0]:.1f}, {-b[1]:.1f}]].each {{ |x, y| pg = ng.entities.add_group; pg.name = "網柱"; cyl(pg.entities, P["網柱徑"] / 2.0, 0, P["球網高"] + 12, MT["網柱"]); pg.transform!(Geom::Transformation.translation([x.cm, y.cm, 0])) }}',
           f'nf = ng.entities.add_group; nf.name = "球網"; f = nf.entities.add_face([pt({a[0]:.1f}, {-a[1]:.1f}, P["球網高"] - 100), pt({b[0]:.1f}, {-b[1]:.1f}, P["球網高"] - 100), pt({b[0]:.1f}, {-b[1]:.1f}, P["球網高"]), pt({a[0]:.1f}, {-a[1]:.1f}, P["球網高"])]); f.material = MT["球網"]; f.back_material = MT["球網"]']
rb += ['DEFS = model.definitions', 'def comp(name) d = DEFS[name]; return [d, false] if d; [DEFS.add(name), true] end']
TREEDEF = {'喬木A': ('喬木A樹冠', 0.55), '喬木B': ('喬木B樹冠', 0.6), '小喬木C': ('小喬木C樹冠', 0.6), '特殊喬木D': ('特殊喬木D樹冠', 0.6)}
for k, (m, trunk) in TREEDEF.items():
    r = SYMDIA[k] / 2
    rb.append(f'd, n = comp("{k}"); if n then t = d.entities.add_group; t.name = "樹幹"; cyl(t.entities, {max(8, r * 0.08):.0f}, 0, P["{k}高"] * {trunk}, MT["樹幹"]); '
              f'c = d.entities.add_group; c.name = "樹冠"; ball(c.entities, {r:.0f}, P["{k}高"] - {r * 0.8:.0f}, MT["{m}"], [P["{k}高"] * {1 - trunk:.2f} / {r * 1.8:.0f}, 1.0].min); '
              f'd.set_attribute("TCIVS", "冠幅", "{SYMDIA[k]} cm（圖面量測）"); d.set_attribute("TCIVS", "樹高", "#{{P["{k}高"]}} cm（推估）"); d.set_attribute("TCIVS", "樹種", "待確認（配置1 未標註）") end')
for k in ('灌木E', '灌木F'):
    r = SYMDIA[k] / 2
    rb.append(f'd, n = comp("{k}"); if n then c = d.entities.add_group; c.name = "灌木"; ball(c.entities, {r:.0f}, P["{k}高"] / 2.0, MT["{k}"], P["{k}高"] / {r * 2:.0f}.0); '
              f'd.set_attribute("TCIVS", "冠幅", "{SYMDIA[k]} cm（圖面量測）"); d.set_attribute("TCIVS", "樹種", "待確認") end')
rb += ['d, n = comp("柏科"); if n then t = d.entities.add_group; cyl(t.entities, 12, 0, 80, MT["樹幹"]); cone(d.entities, 130, 60, P["柏科高"] - 60, MT["柏科"]); d.set_attribute("TCIVS", "來源", "設計.dxf TREE_P12＋實測（配置1 未繪）") end',
       'd, n = comp("球場燈"); if n then t = d.entities.add_group; cyl(t.entities, 12, 0, 1000, MT["球場燈桿"]); h = d.entities.add_group; f = h.entities.add_face([pt(-60,-20,1000),pt(60,-20,1000),pt(60,40,1000),pt(-60,40,1000)]); f.reverse! if f.normal.z < 0; f.pushpull(25.cm); h.entities.grep(Sketchup::Face).each { |x| x.material = MT["燈具"] }; d.set_attribute("TCIVS", "備註", "前版建議案，非配置1 原圖") end']
SVT = {'實測樹木' + c for c, *_ in SV['trees']}
for k in sorted(SVT):
    rb.append(f'd, n = comp("{k}"); if n then t = d.entities.add_group; t.name = "樹幹"; cyl(t.entities, 15, 0, P["實測樹木高"] * 0.5, MT["樹幹"]); '
              f'c = d.entities.add_group; c.name = "樹冠"; ball(c.entities, P["實測樹木冠幅"] / 2.0, P["實測樹木高"] - P["實測樹木冠幅"] * 0.4, MT["實測樹冠"], [P["實測樹木高"] * 0.5 / (P["實測樹木冠幅"] * 0.9), 1.0].min); '
              f'd.set_attribute("TCIVS", "來源", "A1-02 現況實測圖 96920{k[-1]} 獨立樹符號（位置實測）"); d.set_attribute("TCIVS", "樹高冠幅", "推估") end')
cnt = defaultdict(int)
for k, u, v, tg in OBJS:
    cnt[k] += 1
    rb.append(f'i = R.add_instance(DEFS["{k}"], Geom::Transformation.new(pt({u:.1f}, {-v:.1f}, 0))); i.name = "{k}-{cnt[k]:02d}"; i.layer = tag("{tg}")')
rb.append('tg = R.add_group; tg.layer = tag("13_配置1_車位編號"); tg.name = "車位編號"')
for s, u, v in labels:
    rb.append(f'x = tg.entities.add_group; x.name = "編號{s}"; x.entities.add_3d_text("{s}", TextAlignCenter, "DFKai-SB", false, false, 60.cm, 0.0, 0.0, true, 0.0); '
              f'x.transform!(Geom::Transformation.new(pt({u - 40:.0f}, {-v - 30:.0f}, 2)))')
rb.append('tg.entities.grep(Sketchup::Group).each { |x| x.entities.grep(Sketchup::Face).each { |f| f.material = MT["白色標線"] } }')
for nm, dx, dy, ls in CONC:
    rb.append(f'g = R.add_group; g.name = "概念圖_{nm}（位置未定）"; g.layer = tag("80_概念圖_有頂球場(位置未定)"); ge = g.entities')
    rb.append('dl = [' + ','.join(flat([(round(dx + x, 1), round(dy + y, 1)) for x, y in ps]) for ps in ls) + ']')
    rb.append('dl.each { |a| q = pts(a, 0); begin; (q.length > 2 ? ge.add_curve(q) : ge.add_line(q[0], q[1])); rescue; end }')
rb += [f'(model.layers["{t}"].visible = false) if model.layers["{t}"]' for t in sorted(HIDDEN)]
rb += ['model.commit_operation',
       'model.active_view.zoom_extents',
       '# 自動存成 .skp（與本腳本同資料夾）',
       'begin',
       '  skp = File.join(File.dirname(File.expand_path(__FILE__)), "tcivs_配置1.skp")',
       '  model.save(skp) if model.path.to_s.empty?',
       '  puts "已存檔：#{skp}"',
       'rescue => err',
       '  puts "自動存檔略過：#{err}"',
       'end',
       f'UI.messagebox("配置1 模型完成：汽車位 {len(stalls)}＋無障礙 {len(ada)} 格；喬木 {sum(1 for o in OBJS if o[3] == "32_配置1_喬木")} 株、灌木 {sum(1 for o in OBJS if o[3] == "33_配置1_灌木")} 株{f"；現況實測建物 {len(SV['bld'])} 棟、樹木 {len(SV['trees'])} 株" if SURVEY_DXF else ""}。已自動存成 tcivs_配置1.skp")']
open(os.path.join(OUT, 'tcivs_配置1.rb'), 'w', encoding='utf-8').write('\n'.join(rb))

# =============================================================== 10. COLLADA（備用）
tris = {}


def push(tag, mat, V, Fc):
    vs, fs = tris.setdefault((tag, mat), ([], []))
    o = len(vs); vs += V; fs += [(a + o, b + o, c + o) for a, b, c in Fc]


def poly_mesh(p, z0, z1):
    rings = [ring(p.exterior.coords)] + [ring(r.coords) for r in p.interiors if len(ring(r.coords)) >= 3]
    fl = np.array([c for r in rings for c in r], dtype=np.float64)
    ends = np.cumsum([len(r) for r in rings]).astype(np.uint32)
    ix = earcut.triangulate_float64(fl, ends).reshape(-1, 3)
    V = [(x, y, z1) for x, y in fl]; Fc = [tuple(int(a) for a in t) for t in ix]
    if z1 > z0:
        for r in rings:
            for (ax, ay), (bx, by) in zip(r, r[1:] + r[:1]):
                k = len(V); V += [(ax, ay, z0), (bx, by, z0), (bx, by, z1), (ax, ay, z1)]
                Fc += [(k, k + 1, k + 2), (k, k + 2, k + 3)]
    return V, Fc


zv = lambda z: PV[z] if isinstance(z, str) else z
for name, tg, p, z0, z1, m, attrs in ITEMS:
    push(tg, m, *poly_mesh(p, zv(z0), zv(z1)))
for p in MARKS:
    push('11_配置1_停車格標線', '白色標線', *poly_mesh(p, 1, 1))


def cylinder(cx, cy, r, z0, h, seg=12):
    V, Fc = [], []
    for i in range(seg):
        a = 2 * math.pi * i / seg
        V += [(cx + r * math.cos(a), cy + r * math.sin(a), z0), (cx + r * math.cos(a), cy + r * math.sin(a), z0 + h)]
    for i in range(seg):
        j = (i + 1) % seg; Fc += [(2 * i, 2 * j, 2 * j + 1), (2 * i, 2 * j + 1, 2 * i + 1)]
    return V, Fc


def ellipsoid(cx, cy, cz, r, rz, nu=14, nv=8):
    V, Fc = [], []
    for j in range(nv + 1):
        t = math.pi * j / nv
        for i in range(nu):
            a = 2 * math.pi * i / nu
            V.append((cx + r * math.sin(t) * math.cos(a), cy + r * math.sin(t) * math.sin(a), cz + rz * math.cos(t)))
    for j in range(nv):
        for i in range(nu):
            a, b = j * nu + i, j * nu + (i + 1) % nu; Fc += [(a, a + nu, b + nu), (a, b + nu, b)]
    return V, Fc


def cone(cx, cy, z0, r, h, seg=16):
    V = [(cx + r * math.cos(2 * math.pi * i / seg), cy + r * math.sin(2 * math.pi * i / seg), z0) for i in range(seg)] + [(cx, cy, z0 + h)]
    return V, [(i, (i + 1) % seg, seg) for i in range(seg)]


for k, u, v, tg in OBJS:
    x, y = u, -v
    if k in TREEDEF:
        r = SYMDIA[k] / 2; H = PV[f'{k}高']; tr = H * TREEDEF[k][1]
        push(tg, '樹幹', *cylinder(x, y, max(8, r * 0.08), 0, tr))
        push(tg, TREEDEF[k][0], *ellipsoid(x, y, H - r * 0.8, r, min(r, (H - tr) / 1.8)))
    elif k in ('灌木E', '灌木F'):
        r = SYMDIA[k] / 2; H = PV[f'{k}高']; push(tg, k, *ellipsoid(x, y, H / 2, r, H / 2))
    elif k == '柏科':
        push(tg, '樹幹', *cylinder(x, y, 12, 0, 80)); push(tg, '柏科', *cone(x, y, 60, 130, PV['柏科高'] - 60))
    elif k.startswith('實測樹木'):
        H, Wc = PV['實測樹木高'], PV['實測樹木冠幅']
        push(tg, '樹幹', *cylinder(x, y, 15, 0, H * 0.5)); push(tg, '實測樹冠', *ellipsoid(x, y, H - Wc * 0.4, Wc / 2, min(Wc / 2, H * 0.5 / 1.8)))
    elif k == '球場燈':
        push(tg, '球場燈桿', *cylinder(x, y, 12, 0, 1000)); push(tg, '燈具', *poly_mesh(box(x - 60, y - 20, x + 60, y + 40), 1000, 1025))
if SV['terrain']:
    TV, TF = SV['terrain']
    push('08_現況_地形(A1-02實測高程)', '現況地形', [(u, -v, z) for u, v, z in TV], [(a - 1, b - 1, c - 1) for a, b, c in TF])
for a, b, W, L in NETS:
    for q in (a, b):
        push('02_現況_排球場', '網柱', *cylinder(q[0], -q[1], 5, 0, PV['球網高'] + 12))
    H = PV['球網高']
    push('02_現況_排球場', '球網', [(a[0], -a[1], H - 100), (b[0], -b[1], H - 100), (b[0], -b[1], H), (a[0], -a[1], H)], [(0, 1, 2), (0, 2, 3), (0, 2, 1), (0, 3, 2)])


def esc(s):
    return s.replace('&', '&amp;').replace('<', '&lt;')


mats = sorted({m for _, m in tris}); mid = {m: f'm{i}' for i, m in enumerate(mats)}
x = ['<?xml version="1.0" encoding="utf-8"?>', '<COLLADA xmlns="http://www.collada.org/2005/11/COLLADASchema" version="1.4.1">',
     '<asset><contributor><authoring_tool>gen_skp_layout1.py</authoring_tool></contributor><unit meter="0.01" name="centimeter"/><up_axis>Z_UP</up_axis></asset>',
     '<library_effects>']
for m in mats:
    r, g, b = MAT[m]
    x.append(f'<effect id="{mid[m]}-fx"><profile_COMMON><technique sid="t"><lambert><diffuse><color>{r / 255:.3f} {g / 255:.3f} {b / 255:.3f} 1</color></diffuse>'
             f'<transparency><float>{ALPHA.get(m, 1.0)}</float></transparency></lambert></technique></profile_COMMON></effect>')
x.append('</library_effects><library_materials>')
for m in mats:
    x.append(f'<material id="{mid[m]}" name="{esc(m)}"><instance_effect url="#{mid[m]}-fx"/></material>')
x.append('</library_materials><library_geometries>')
gid = {}
for i, ((t, m), (V, Fc)) in enumerate(tris.items()):
    g = f'g{i}'; gid[(t, m)] = g
    x.append(f'<geometry id="{g}" name="{esc(t)}_{esc(m)}"><mesh><source id="{g}-p"><float_array id="{g}-pa" count="{len(V) * 3}">'
             + ' '.join(f'{a:.1f} {b:.1f} {c:.1f}' for a, b, c in V) +
             f'</float_array><technique_common><accessor source="#{g}-pa" count="{len(V)}" stride="3"><param name="X" type="float"/><param name="Y" type="float"/><param name="Z" type="float"/></accessor></technique_common></source>'
             f'<vertices id="{g}-v"><input semantic="POSITION" source="#{g}-p"/></vertices><triangles material="mat" count="{len(Fc)}"><input semantic="VERTEX" source="#{g}-v" offset="0"/><p>'
             + ' '.join(f'{a} {b} {c}' for a, b, c in Fc) + '</p></triangles></mesh></geometry>')
x.append('</library_geometries><library_visual_scenes><visual_scene id="scene" name="臺中高工停車場_配置1">')
for ti, t in enumerate(sorted({t for t, _ in tris})):
    x.append(f'<node id="n{ti}" name="{esc(t)}">')
    for (tt, m), g in gid.items():
        if tt == t:
            x.append(f'<instance_geometry url="#{g}"><bind_material><technique_common><instance_material symbol="mat" target="#{mid[m]}"/></technique_common></bind_material></instance_geometry>')
    x.append('</node>')
x.append('</visual_scene></library_visual_scenes><scene><instance_visual_scene url="#scene"/></scene></COLLADA>')
open(os.path.join(OUT, 'tcivs_配置1.dae'), 'w', encoding='utf-8').write('\n'.join(x))

# =============================================================== 11. 推估尺寸／判讀清單
area = lambda g: round(g.area / 1e4, 1)
symcnt = defaultdict(int)
for k, *_ in SYM:
    symcnt[k] += 1
REPORT = {
    '對位': {'比例_cm_per_pt': round(A, 4), '方法': '4 面排球場中心對位至設計.dxf', '估計誤差': '約 ±10 cm'},
    '數量': {'汽車位': len(stalls), '無障礙車位': len(ada), '符號': dict(symcnt), '柏科(設計dxf)': len(CYP), '排球場': len(ENV['排球場'])},
    '面積_m2': {k: area(v) for k, v in F.items()},
    '環境_m2': {k: (area(unary_union(v)) if isinstance(v, list) else area(v)) for k, v in ENV.items()},
    '排球場量測_cm': [{'寬': n[3], '長': n[2]} for n in NETS],
    '符號位置': [(k, round(u), round(v)) for k, u, v in SYM],
    '參數': {k: {'值': v, '說明': n} for k, (v, n) in PARAM.items()},
    '柏科與車位最近距離_cm': [(round(t[0]), round(t[1]), round(min(Point(t).distance(box(*s)) for s in stalls + ada))) for t in CYP],
    '物件數': len(ITEMS), 'PDF線稿物件數': len(REF), '實測線數': len(SURVEY),
}
if SURVEY_DXF:
    REPORT['A1-02現況實測圖'] = {
        '對位': '平移 (+87426.7, +11.0) 至設計.dxf；WALL 範圍線 6 頂點差 ≤2 cm',
        '高程基準': f'模型 z=0 ＝ 高程 {SV["datum"]:.2f} m；B.M ±0 ＝ 46.76 m',
        '建物': SV['bld'],
        '樹木': [dict(類別=c, u=round(u), v=round(v), 地面z_cm=z, 與配置1喬木符號重疊=ov, 位於基地內=ins) for c, u, v, z, ov, ins in SV['trees']],
        '實測線數': len(SV['lines']), '註記數': len(SV['texts']), '地形網格三角形數': len(SV['terrain'][1]),
    }
json.dump(REPORT, open(os.path.join(OUT, '推估尺寸與判讀清單.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

# =============================================================== 12. 預覽
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager as fm
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
from matplotlib.patches import PathPatch, Circle
from matplotlib.path import Path as MPath
fm.fontManager.addfont('/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc')
plt.rcParams['font.family'] = 'WenQuanYi Zen Hei'
ttl = f'臺中高工停車場「配置1」可編輯 3D 模型｜汽車位 {len(stalls)}＋無障礙 {len(ada)}｜含周邊排球場、水溝' + ('、A1-02 實測建物與樹木' if SURVEY_DXF else '、建物')
fig, ax = plt.subplots(figsize=(26, 20))
for o in REF:
    ax.plot([p[0] for p in o['pts']], [p[1] for p in o['pts']], lw=0.15, color='0.55', zorder=0)
for name, tg, p, z0, z1, m, attrs in sorted(ITEMS, key=lambda q: zv(q[4])):
    if tg in HIDDEN:
        continue
    r, g, b = MAT[m]
    verts, codes = [], []
    for rg in [p.exterior] + list(p.interiors):
        cs = list(rg.coords); verts += cs; codes += [MPath.MOVETO] + [MPath.LINETO] * (len(cs) - 2) + [MPath.CLOSEPOLY]
    ax.add_patch(PathPatch(MPath(verts, codes), fc=(r / 255, g / 255, b / 255, 0.35 if tg.startswith('01') else 1), ec=(0, 0, 0, 0.3), lw=0.2))
for p in MARKS:
    ax.fill(*p.exterior.xy, color='w')
for k, u, v, tg in OBJS:
    if tg in HIDDEN:
        continue
    col = {'柏科': '#285f37', '灌木E': '#5a964a', '灌木F': '#6e8c3c', '特殊喬木D': '#c87896'}.get(k, '#556f4b' if k.startswith('實測') else '#3f7f3f')
    ax.add_patch(Circle((u, v), PV['實測樹木冠幅'] / 2 if k.startswith('實測') else SYMDIA.get(k, 260) / 2, fc=col, ec='k', lw=0.3, alpha=0.85))
for a, b, W, L in NETS:
    ax.plot([a[0], b[0]], [a[1], b[1]], color='w', lw=1.5)
for s, u, v in labels:
    ax.text(u, v, s, ha='center', va='center', fontsize=5)
ax.set_xlim(FU0, FU1); ax.set_ylim(FV1, FV0); ax.set_aspect('equal'); ax.set_axis_off(); ax.set_title(ttl + '（俯視）', fontsize=18)
fig.savefig(os.path.join(OUT, '預覽_俯視.png'), dpi=90, bbox_inches='tight'); plt.close(fig)

fig = plt.figure(figsize=(24, 15)); ax = fig.add_subplot(111, projection='3d')
allp, allc = [], []
for (t, m), (V, Fc) in tris.items():
    if t.startswith('01_') or t in HIDDEN:
        continue
    r, g, b = MAT[m]; Va = np.array(V)
    for f_ in Fc:
        allp.append(Va[list(f_)]); allc.append((r / 255, g / 255, b / 255, ALPHA.get(m, 1.0)))
ax.add_collection3d(Poly3DCollection(allp, facecolors=allc, edgecolor='none', zsort='max'))
ax.set_xlim(FU0, FU1); ax.set_ylim(-FV1, -FV0); ax.set_zlim(0, 2500)
ax.set_box_aspect((FU1 - FU0, FV1 - FV0, 2500), zoom=1.3); ax.view_init(elev=40, azim=-60); ax.set_axis_off(); ax.set_title(ttl, fontsize=16)
fig.savefig(os.path.join(OUT, '預覽_鳥瞰.png'), dpi=85, bbox_inches='tight'); plt.close(fig)
print(json.dumps(REPORT['數量'], ensure_ascii=False), len(ITEMS), 'items', len(REF), 'ref', len(SURVEY), 'survey')
