# -*- coding: utf-8 -*-
"""
臺中高工停車場「配置1」（YU新拆圖--配置1.pdf）→ SketchUp 3D 模型
  - 停車格、車道、步道、喬木位置：由 PDF 向量圖讀取，以 4 面球場對位到設計.dxf 座標（比例約 1:505）
  - 柏科 8 株：設計.dxf（7 株）＋實測第 8 株
  - 植栽建議、球場照明、路燈／CCTV：本程式依設計原則加入（建議案）
輸出：
  tcivs_layout1.rb  SketchUp Ruby 腳本（Ruby 主控台 load 後建立原生模型，含標籤、材質、元件、車位編號）
  tcivs_layout1.dae COLLADA（SketchUp 可直接「檔案→匯入」）
  預覽 PNG
用法：python3 gen_skp_layout1.py <配置1.pdf> <設計.dxf> <輸出資料夾>
"""
import sys, os, json, math
import pdfplumber, ezdxf
import numpy as np
import mapbox_earcut as earcut
from shapely.geometry import Polygon, box, Point, LineString, MultiPolygon
from shapely.ops import unary_union

PDF, DXF, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
os.makedirs(OUT, exist_ok=True)
X0, Y0 = 248900.0, -191382.0

# ---------------------------------------------------------------- PDF 對位（4 面球場中心）
pg = pdfplumber.open(PDF).pages[0]
courts_pdf = []
for cv in pg.curves:
    xs = [p[0] for p in cv['pts']]; ys = [p[1] for p in cv['pts']]
    if 45 < max(xs) - min(xs) < 60 and 90 < max(ys) - min(ys) < 115 and len(xs) == 5:
        courts_pdf.append((min(xs), min(ys), max(xs), max(ys)))
courts_pdf.sort()
assert len(courts_pdf) == 4, courts_pdf
P = np.array([(c[0] + c[2]) / 2 for c in courts_pdf])
Wc = np.array([255853, 257154, 258454, 259780.5])          # 設計座標球場中心 X
A, B = np.polyfit(P, Wc, 1)
C = -189827 + A * np.mean([(c[1] + c[3]) / 2 for c in courts_pdf])


def uv(x, y):
    X, Y = A * x + B, -A * y + C
    return (X - X0, Y0 - Y)


# ---------------------------------------------------------------- 設計.dxf：範圍線、柏科
src = ezdxf.readfile(DXF).modelspace()
SITE = None
for e in src.query('LWPOLYLINE[layer=="AD"]'):
    SITE = Polygon([(p[0] - X0, Y0 - p[1]) for p in e.get_points()]).buffer(0)
CYP = sorted((e.dxf.insert.x - X0, Y0 - e.dxf.insert.y) for e in src.query('INSERT[name=="TREE_P12"]')) + [(8563.0, 1929.0)]

# ---------------------------------------------------------------- PDF：停車格
stalls, ada = [], []
for r in pg.rects:
    (u0, v0), (u1, v1) = uv(r['x0'], r['top']), uv(r['x1'], r['bottom'])
    u0, u1 = sorted((u0, u1)); v0, v1 = sorted((v0, v1))
    w, h = u1 - u0, v1 - v0
    if 590 < h < 620 and r.get('linewidth', 0) >= 0.7:
        if 240 < w < 260:
            stalls.append((u0, v0, u1, v1))
        elif 340 < w < 360:
            ada.append((u0, v0, u1, v1))
stalls.sort(key=lambda s: (round(s[1], -2), s[0])); ada.sort()
ROWS = {}
for s in stalls:
    ROWS.setdefault(round(s[1], -2), []).append(s)

# PDF：配置1 繪製之喬木（位置依圖面判讀，±0.5 m）
TREES_W = [(-170, v) for v in (-1360, -860, -300, 215, 725)] + [(-185, 1175), (-170, 1615)]
TREES_E = [(8420, 630), (8980, 460), (8420, 1190), (8420, 1700), (10400, 1970), (10920, 1940),
           (12400, -1160), (14850, -1960), (12730, -1920), (12920, -2200), (13160, -2420), (12630, 660), (9520, 1500)]
SMALL_E = [(10470, 770), (11410, 1380), (12260, -410), (12480, -2590), (13720, -2810), (14040, 410)]
BOLLARD = [(12230, -2250), (14140, -2200), (12240, 100), (13980, 160), (14720, 370)]

# PDF：東側步道（中心線判讀，W200）及中央草坪活動區（菱形草坪）
MEANDER = [(8000, 2080), (8800, 2070), (9300, 1990), (9700, 1760), (10000, 1560), (10300, 1290), (10600, 1090),
           (11000, 990), (11500, 960), (11900, 920), (12200, 760), (12400, 450), (12530, 150), (12650, -150),
           (12800, -650), (12950, -1150), (13150, -1650), (13400, -2080), (13750, -2420), (14050, -2720),
           (14350, -3030), (14600, -3330)]
LOOP_E = [(12650, -150), (12800, 300), (13000, 520), (13250, 570), (13600, 440), (14000, 120), (14300, -400),
          (14550, -1000), (14640, -1600), (14530, -2050), (14300, -2380), (14000, -2620), (13900, -2640)]
KITE = None
for cv in pg.curves:
    if len(cv['pts']) == 5 and cv.get('linewidth', 0) >= 0.7:
        pts = [uv(*p) for p in cv['pts']]
        g = Polygon(pts)
        if g.area > 1e6:
            KITE = g


def chaikin(pts, n=3):
    for _ in range(n):
        q = [pts[0]]
        for a, b in zip(pts[:-1], pts[1:]):
            q += [(0.75 * a[0] + 0.25 * b[0], 0.75 * a[1] + 0.25 * b[1]), (0.25 * a[0] + 0.75 * b[0], 0.25 * a[1] + 0.75 * b[1])]
        q.append(pts[-1])
        pts = q
    return pts


PATH_E = unary_union([LineString(chaikin(MEANDER)).buffer(100, cap_style=2, join_style=1),
                      LineString(chaikin(LOOP_E)).buffer(100, cap_style=2, join_style=1)]).intersection(SITE)

# ---------------------------------------------------------------- 區塊（局部 u 東、v 南；cm）
arc = [(7104 + 896 * math.cos(t), 1517 - 896 * math.sin(t)) for t in np.linspace(math.pi / 2, 0, 12)]
TURN = Polygon([(7104, 621)] + arc + [(8000, 1979), (7397, 1979), (7397, 1517), (7104, 1224)])
LANE = box(93, 621, 7104, 1224)
DRIVE = box(1150, -737, 2362, 621)
PAVE = unary_union([LANE, TURN, DRIVE])
EXIST_RD = box(-380, -1970, 6300, -737)                 # 既有校內道路（範圍外，推估）
STALL_G = unary_union([box(*s) for s in stalls + ada])
WALK = box(-369, 1979, 8000, 2161)                       # 南側人字鋪磚步道
PL_W = box(-380, -1449, 93, 1829)                        # 西側喬木植栽帶
PL_N = unary_union([box(93, -132, 1150, 18), box(2362, -132, 5994, 18)])
PL_S = unary_union([box(93, 1829, 7397, 1979), Polygon([(7104, 1224), (7397, 1517), (7397, 1829), (7104, 1829)])])
EAST = SITE.difference(box(-1000, -200, 8000, 3000)).difference(box(-1000, -4000, 6000, 3000))
COURTS = [Polygon([uv(c[0], c[1]), uv(c[2], c[1]), uv(c[2], c[3]), uv(c[0], c[3])]) for c in courts_pdf]

# 植栽建議（全日照、好維護；不新植喬木）
SPEC = {
    'S1': ('七里香', 4, (62, 120, 60), 80), 'S2': ('矮仙丹', 9, (196, 72, 60), 40), 'S3': ('黃金露花', 9, (200, 190, 60), 50),
    'S4': ('細葉雪茄花', 16, (150, 90, 170), 30), 'S6': ('草海桐', 4, (90, 140, 90), 60),
    'G1': ('蔓花生', 25, (120, 170, 70), 10), 'G2': ('越橘葉蔓榕', 16, (70, 130, 80), 10), 'L1': ('臺北草', 0, (140, 190, 90), 0),
}
cyp_buf = unary_union([Point(t).buffer(150, 24) for t in CYP])
ZONES = [
    ('S1', PL_W.intersection(box(-380, -1449, -230, 1829)), '西側綠籬（遮蔽校內道路）'),
    ('G1', PL_W.difference(box(-380, -1449, -230, 1829)), '喬木下地被'),
    ('S2', PL_N, '車位間矮灌木（不擋視線 H40）'),
    ('G2', PL_S.intersection(cyp_buf), '柏科樹下免開挖手植'),
    ('S4', PL_S.difference(cyp_buf), '南側植栽帶'),
]
s6 = SITE.exterior.intersection(box(8800, 1900, 15000, 2300).union(Polygon([(11591, 2176), (14173, 954), (14466, 262), (14700, 400), (14400, 1200), (11600, 2300)])))
S6_BAND = s6.buffer(160, cap_style=2).intersection(EAST).difference(PATH_E.buffer(30))
ZONES.append(('S6', S6_BAND, '沿溝渠側耐旱灌木帶'))
beds = unary_union([Point(8000 + 150, 1820).buffer(180, 16), Point(12650, -150).buffer(160, 16)]).intersection(EAST).difference(PATH_E)
ZONES.append(('S3', beds, '步道入口重點花台'))
lawn = EAST.difference(PATH_E).difference(S6_BAND).difference(beds)
ZONES.append(('L1', lawn, '草坪（含中央草坪活動區）'))

# 設施
COURT_LIGHT = [(6290, -350), (7604, -350), (8911, -350), (10218, -350), (11530, -350)]
FENCE = [(6200, -600), (11650, -600)]
LAMPS = [(1200, 1904), (3600, 1904), (6000, 1904), (3000, -57), (5000, -57), (1000, -57), (7700, 1300)]
CCTV = [(1200, 1904), (6000, 1904), (1000, -57), (7700, 1300)]

# ---------------------------------------------------------------- 場景：稜柱（polygon, z0, z1, 材質, 標籤）
MAT = {
    '瀝青車道': ((70, 70, 72), 1.0), '既有道路': ((150, 150, 150), 1.0), '停車格植草磚': ((150, 175, 120), 1.0),
    '無障礙車位': ((60, 110, 190), 1.0), '白色標線': ((245, 245, 245), 1.0), '人字鋪磚': ((176, 120, 90), 1.0),
    '碎石步道': ((205, 190, 160), 1.0), '緣石': ((200, 200, 195), 1.0), '球場': ((70, 120, 160), 1.0),
    '樹幹': ((100, 75, 50), 1.0), '喬木樹冠': ((80, 140, 70), 1.0), '柏科': ((40, 95, 55), 1.0),
    '燈桿': ((90, 90, 95), 1.0), '燈具': ((255, 240, 170), 1.0), '監視器': ((30, 30, 30), 1.0),
    '菱形網': ((150, 160, 150), 0.35), '基地地面': ((215, 210, 195), 1.0), '中央草坪活動區': ((120, 180, 80), 1.0),
}
for k, (n, d, col, h) in SPEC.items():
    MAT[f'{k}{n}'] = (col, 1.0)

prisms = []


def add(g, z0, z1, mat, tag):
    for p in ([g] if isinstance(g, Polygon) else list(getattr(g, 'geoms', []))):
        if isinstance(p, Polygon) and p.area > 100:
            p = p.simplify(3)
            if isinstance(p, Polygon):
                p = Polygon(p.exterior, [r for r in p.interiors if Polygon(r).area > 2000])
            if p.is_valid and p.area > 100:
                prisms.append((p, z0, z1, mat, tag))


add(SITE.buffer(800).difference(SITE).intersection(box(-1500, -4000, 16500, 3200)), -5, -5, '基地地面', '01-現況-周邊')
add(EXIST_RD, -2, -2, '既有道路', '01-現況-既有道路')
for c in COURTS:
    add(c, -1, -1, '球場', '01-現況-球場')
add(PAVE.difference(STALL_G), 0, 0, '瀝青車道', '10-車道')
add(STALL_G.difference(unary_union([box(*s) for s in ada])), 1, 1, '停車格植草磚', '11-停車格')
for s in ada:
    add(box(*s), 1, 1, '無障礙車位', '12-無障礙車位')
# 標線（W10，白）
lines = []
for s in stalls + ada:
    u0, v0, u1, v1 = s
    lines += [box(u0, v0, u0 + 10, v1), box(u1 - 10, v0, u1, v1)]
for k in range(5):
    lines.append(box(5940 - k * 600, 918, 6240 - k * 600, 928))           # 車道中心虛線
add(unary_union(lines), 2, 2, '白色標線', '11-停車格標線')
add(WALK, 3, 3, '人字鋪磚', '20-步道')
add(PATH_E, 3, 3, '碎石步道', '20-步道')
# 緣石（W15 H15）：植栽帶外緣
curb = unary_union([g.boundary.buffer(8, cap_style=2) for g in (PL_W, PL_N, PL_S)]).difference(DRIVE)
add(curb, 0, 15, '緣石', '40-緣石')
for k, g, note in ZONES:
    n, d, col, h = SPEC[k]
    add(g.difference(curb), 0, max(h, 2), f'{k}{n}', '30-植栽-灌木地被' if k != 'L1' else '30-植栽-草坪')
if KITE is not None:
    add(KITE.intersection(lawn), 1, 1, '中央草坪活動區', '30-植栽-草坪')

# ---------------------------------------------------------------- 物件（元件）
objs = []          # (kind, u, v, rot)
for t in TREES_W + TREES_E:
    objs.append(('喬木', t[0], t[1], 0, '31-喬木（配置1圖面）'))
for t in SMALL_E:
    objs.append(('小喬木', t[0], t[1], 0, '31-喬木（配置1圖面）'))
for t in CYP:
    objs.append(('柏科', t[0], t[1], 0, '32-柏科保留'))
for p in COURT_LIGHT:
    objs.append(('球場燈', p[0], p[1], 0, '50-球場照明'))
for p in LAMPS:
    objs.append(('路燈', p[0], p[1], 0, '50-路燈'))
for p in CCTV:
    objs.append(('監視器', p[0], p[1], 0, '50-監視器'))
for p in BOLLARD:
    objs.append(('庭園燈', p[0], p[1], 0, '50-路燈'))

# 停車格編號
labels = []
n = 0
for key in sorted(ROWS):
    for s in sorted(ROWS[key]):
        n += 1
        labels.append((str(n), (s[0] + s[2]) / 2, (s[1] + s[3]) / 2))
for i, s in enumerate(ada):
    labels.append((f'無{i + 1}', (s[0] + s[2]) / 2 - 50, (s[1] + s[3]) / 2))
N_STALL, N_ADA = len(stalls), len(ada)

# ---------------------------------------------------------------- Ruby 腳本
def rb_pts(coords, z):
    out, last = [], None
    for u, v in coords[:-1]:
        q = (round(u, 1), round(-v, 1))
        if last and abs(q[0] - last[0]) < 1 and abs(q[1] - last[1]) < 1:
            continue
        out.append(q); last = q
    if len(out) > 2 and abs(out[0][0] - out[-1][0]) < 1 and abs(out[0][1] - out[-1][1]) < 1:
        out.pop()
    return '[' + ','.join(f'[{a},{b},{z}]' for a, b in out) + ']'


rb = ['# encoding: UTF-8',
      '# 臺中高工停車場「配置1」3D 模型（由 gen_skp_layout1.py 產生）',
      '# 使用：SketchUp → 視窗 → Ruby 主控台，輸入  load "C:/路徑/tcivs_layout1.rb"  後按 Enter，完成後另存 .skp',
      'model = Sketchup.active_model',
      'model.start_operation("配置1 模型", true)',
      'ents = model.active_entities',
      'def cm(a) a.map { |p| Geom::Point3d.new(p[0].cm, p[1].cm, p[2].cm) } end',
      'def tag(model, n) model.layers[n] || model.layers.add(n) end',
      'def mat(model, n, r, g, b, a) m = model.materials[n] || model.materials.add(n); m.color = Sketchup::Color.new(r, g, b); m.alpha = a; m end',
      'def prism(ents, outer, holes, h, m, t)',
      '  g = ents.add_group; g.layer = t; e = g.entities',
      '  begin',
      '    f = e.add_face(cm(outer))',
      '    holes.each { |hp| hf = e.add_face(cm(hp)); hf.erase! if hf && hf.valid? }',
      '    f = e.grep(Sketchup::Face).max_by(&:area)',
      '    if f',
      '      f.reverse! if f.normal.z < 0',
      '      f.pushpull(h.cm) if h > 0',
      '    end',
      '    e.grep(Sketchup::Face).each { |x| x.material = m }',
      '  rescue => err',
      '    puts "略過一個面：#{err}"',
      '  end',
      '  g',
      'end',
      ]
for k, ((r, g, b), a) in MAT.items():
    rb.append(f'M_{abs(hash(k)) % 10**8} = mat(model, "{k}", {r}, {g}, {b}, {a})')
tags = sorted({p[4] for p in prisms} | {o[4] for o in objs} | {'60-車位編號', '50-菱形網'})
for t in tags:
    rb.append(f'tag(model, "{t}")')
rb.append('root = ents.add_group; root.name = "臺中高工停車場_配置1"; R = root.entities')
for p, z0, z1, m, t in prisms:
    holes = '[' + ','.join(h for h in (rb_pts(list(r.coords), z0) for r in p.interiors) if h.count('],[') >= 2) + ']'
    rb.append(f'prism(R, {rb_pts(list(p.exterior.coords), z0)}, {holes}, {z1 - z0}, M_{abs(hash(m)) % 10**8}, model.layers["{t}"])')
# 元件定義
rb += [
    'defs = model.definitions',
    'def cyl(e, r, z0, h, m, seg = 12)',
    '  c = e.add_circle(Geom::Point3d.new(0, 0, z0.cm), Z_AXIS, r.cm, seg); f = e.add_face(c)',
    '  f.reverse! if f.normal.z < 0; f.pushpull(h.cm); e.grep(Sketchup::Face).each { |x| x.material = m if x.material.nil? }',
    'end',
    'def sphere(e, r, z, m)',
    '  ctr = Geom::Point3d.new(0, 0, z.cm)',
    '  path = e.add_circle(ctr, Z_AXIS, (r * 1.05).cm, 16)',
    '  prof = e.add_face(e.add_circle(ctr, X_AXIS, r.cm, 16))',
    '  prof.followme(path); e.erase_entities(path.select(&:valid?))',
    '  e.grep(Sketchup::Face).each { |x| x.material = m if x.material.nil? }',
    'end',
    'def cone(e, r, z0, h, m)',
    '  path = e.add_circle(Geom::Point3d.new(0, 0, z0.cm), Z_AXIS, r.cm, 16)',
    '  prof = e.add_face([Geom::Point3d.new(0, 0, z0.cm), Geom::Point3d.new(r.cm, 0, z0.cm), Geom::Point3d.new(0, 0, (z0 + h).cm)])',
    '  prof.followme(path); e.erase_entities(path.select(&:valid?))',
    '  e.grep(Sketchup::Face).each { |x| x.material = m if x.material.nil? }',
    'end',
    'def comp(defs, name) d = defs[name]; return [d, false] if d; [defs.add(name), true] end',
    'mt = model.materials',
    'd, n = comp(defs, "喬木"); if n then g = d.entities.add_group; cyl(g.entities, 15, 0, 250, mt["樹幹"]); g2 = d.entities.add_group; sphere(g2.entities, 230, 450, mt["喬木樹冠"]) end',
    'd, n = comp(defs, "小喬木"); if n then g = d.entities.add_group; cyl(g.entities, 10, 0, 180, mt["樹幹"]); g2 = d.entities.add_group; sphere(g2.entities, 130, 300, mt["喬木樹冠"]) end',
    'd, n = comp(defs, "柏科"); if n then g = d.entities.add_group; cyl(g.entities, 12, 0, 80, mt["樹幹"]); g2 = d.entities.add_group; cone(g2.entities, 130, 60, 650, mt["柏科"]) end',
    'd, n = comp(defs, "球場燈"); if n then g = d.entities.add_group; cyl(g.entities, 12, 0, 1000, mt["燈桿"]); h = d.entities.add_group; f = h.entities.add_face(cm([[-60,-20,1000],[60,-20,1000],[60,40,1000],[-60,40,1000]])); f.reverse! if f.normal.z < 0; f.pushpull(25.cm); h.entities.grep(Sketchup::Face).each { |x| x.material = mt["燈具"] } end',
    'd, n = comp(defs, "路燈"); if n then g = d.entities.add_group; cyl(g.entities, 7, 0, 600, mt["燈桿"]); h = d.entities.add_group; f = h.entities.add_face(cm([[-25,-25,600],[25,-25,600],[25,25,600],[-25,25,600]])); f.reverse! if f.normal.z < 0; f.pushpull(15.cm); h.entities.grep(Sketchup::Face).each { |x| x.material = mt["燈具"] } end',
    'd, n = comp(defs, "庭園燈"); if n then g = d.entities.add_group; cyl(g.entities, 8, 0, 100, mt["燈桿"]); h = d.entities.add_group; cyl(h.entities, 12, 100, 15, mt["燈具"]) end',
    'd, n = comp(defs, "監視器"); if n then g = d.entities.add_group; f = g.entities.add_face(cm([[0,-10,450],[35,-10,450],[35,10,450],[0,10,450]])); f.reverse! if f.normal.z < 0; f.pushpull(18.cm); g.entities.grep(Sketchup::Face).each { |x| x.material = mt["監視器"] } end',
]
for kind, u, v, rot, t in objs:
    rb.append(f'i = R.add_instance(defs["{kind}"], Geom::Transformation.new(Geom::Point3d.new({u:.0f}.cm, {-v:.0f}.cm, 0))); i.layer = model.layers["{t}"]')
# 菱形網（H400）
(fu0, fv0), (fu1, fv1) = FENCE
rb.append(f'g = prism(R, [[{fu0},{-fv0},0],[{fu1},{-fv0},0],[{fu1},{-fv0 - 3},0],[{fu0},{-fv0 - 3},0]], [], 400, mt["菱形網"], model.layers["50-菱形網"])')
# 車位編號（3D 文字，平放地面）
rb.append('tg = R.add_group; tg.layer = model.layers["60-車位編號"]; tg.name = "車位編號"')
for s, u, v in labels:
    rb.append(f'x = tg.entities.add_group; x.entities.add_3d_text("{s}", TextAlignCenter, "DFKai-SB", false, false, 60.cm, 0.0, 0.0, true, 0.0); '
              f'x.transform!(Geom::Transformation.new(Geom::Point3d.new({u - 40:.0f}.cm, {-v - 30:.0f}.cm, 3.cm)))')
rb += ['tg.entities.grep(Sketchup::Group).each { |x| x.entities.grep(Sketchup::Face).each { |f| f.material = mt["白色標線"] } }',
       'model.commit_operation',
       'Sketchup.active_model.active_view.zoom_extents',
       f'UI.messagebox("配置1 模型完成：汽車位 {N_STALL} 格＋無障礙 {N_ADA} 格。請另存為 .skp")']
open(os.path.join(OUT, 'tcivs_layout1.rb'), 'w', encoding='utf-8').write('\n'.join(rb))

# ---------------------------------------------------------------- COLLADA
tris = {}          # (tag, mat) -> (verts, idx)


def push(tag, mat, V, F):
    vs, fs = tris.setdefault((tag, mat), ([], []))
    o = len(vs)
    vs += V
    fs += [(a + o, b + o, c + o) for a, b, c in F]


def poly_mesh(p, z0, z1):
    rings = [list(p.exterior.coords)[:-1]] + [list(r.coords)[:-1] for r in p.interiors]
    flat = np.array([c for r in rings for c in r], dtype=np.float64)
    ends = np.cumsum([len(r) for r in rings]).astype(np.uint32)
    idx = earcut.triangulate_float64(flat, ends).reshape(-1, 3)
    V = [(x, -y, z1) for x, y in flat]
    F = [tuple(t) for t in idx]
    if z1 > z0:   # 側面
        for r in rings:
            for (ax, ay), (bx, by) in zip(r, r[1:] + r[:1]):
                k = len(V)
                V += [(ax, -ay, z0), (bx, -by, z0), (bx, -by, z1), (ax, -ay, z1)]
                F += [(k, k + 1, k + 2), (k, k + 2, k + 3)]
    return V, F


for p, z0, z1, m, t in prisms:
    V, F = poly_mesh(p, z0, z1)
    push(t, m, V, F)
lines_fence = box(FENCE[0][0], FENCE[0][1], FENCE[1][0], FENCE[0][1] + 3)
V, F = poly_mesh(lines_fence, 0, 400); push('50-菱形網', '菱形網', V, F)


def cylinder(cx, cy, r, z0, h, seg=12):
    V, F = [], []
    for i in range(seg):
        a = 2 * math.pi * i / seg
        V += [(cx + r * math.cos(a), cy + r * math.sin(a), z0), (cx + r * math.cos(a), cy + r * math.sin(a), z0 + h)]
    for i in range(seg):
        j = (i + 1) % seg
        F += [(2 * i, 2 * j, 2 * j + 1), (2 * i, 2 * j + 1, 2 * i + 1)]
    k = len(V); V.append((cx, cy, z0 + h))
    F += [(2 * i + 1, 2 * ((i + 1) % seg) + 1, k) for i in range(seg)]
    return V, F


def sphere(cx, cy, cz, r, nu=12, nv=7):
    V, F = [], []
    for j in range(nv + 1):
        t = math.pi * j / nv
        for i in range(nu):
            a = 2 * math.pi * i / nu
            V.append((cx + r * math.sin(t) * math.cos(a), cy + r * math.sin(t) * math.sin(a), cz + r * math.cos(t)))
    for j in range(nv):
        for i in range(nu):
            a, b = j * nu + i, j * nu + (i + 1) % nu
            F += [(a, a + nu, b + nu), (a, b + nu, b)]
    return V, F


def cone(cx, cy, z0, r, h, seg=14):
    V = [(cx + r * math.cos(2 * math.pi * i / seg), cy + r * math.sin(2 * math.pi * i / seg), z0) for i in range(seg)] + [(cx, cy, z0 + h)]
    return V, [(i, (i + 1) % seg, seg) for i in range(seg)]


def boxm(cx, cy, z0, w, d, h):
    return poly_mesh(box(cx - w / 2, -cy - d / 2, cx + w / 2, -cy + d / 2), z0, z0 + h)


for kind, u, v, rot, t in objs:
    x, y = u, -v
    if kind in ('喬木', '小喬木'):
        r, th = (230, 250) if kind == '喬木' else (130, 180)
        push(t, '樹幹', *cylinder(x, y, 15, 0, th)); push(t, '喬木樹冠', *sphere(x, y, th + r * 0.85, r))
    elif kind == '柏科':
        push(t, '樹幹', *cylinder(x, y, 12, 0, 80)); push(t, '柏科', *cone(x, y, 60, 130, 650))
    elif kind == '球場燈':
        push(t, '燈桿', *cylinder(x, y, 12, 0, 1000)); push(t, '燈具', *poly_mesh(box(x - 60, -(y + 40), x + 60, -(y - 20)), 1000, 1025))
    elif kind == '路燈':
        push(t, '燈桿', *cylinder(x, y, 7, 0, 600)); push(t, '燈具', *poly_mesh(box(x - 25, -(y + 25), x + 25, -(y - 25)), 600, 615))
    elif kind == '庭園燈':
        push(t, '燈桿', *cylinder(x, y, 8, 0, 100)); push(t, '燈具', *cylinder(x, y, 12, 100, 15))
    elif kind == '監視器':
        push(t, '監視器', *poly_mesh(box(x, -(y + 10), x + 35, -(y - 10)), 450, 468))


def esc(s):
    return s.replace('&', '&amp;').replace('<', '&lt;')


mats = sorted({m for _, m in tris})
x = ['<?xml version="1.0" encoding="utf-8"?>',
     '<COLLADA xmlns="http://www.collada.org/2005/11/COLLADASchema" version="1.4.1">',
     '<asset><contributor><authoring_tool>gen_skp_layout1.py</authoring_tool></contributor>'
     '<unit meter="0.01" name="centimeter"/><up_axis>Z_UP</up_axis></asset>', '<library_effects>']
mid = {m: f'm{i}' for i, m in enumerate(mats)}
for m in mats:
    (r, g, b), a = MAT[m]
    x.append(f'<effect id="{mid[m]}-fx"><profile_COMMON><technique sid="t"><lambert>'
             f'<diffuse><color>{r / 255:.3f} {g / 255:.3f} {b / 255:.3f} 1</color></diffuse>'
             f'<transparency><float>{a}</float></transparency></lambert></technique></profile_COMMON></effect>')
x.append('</library_effects><library_materials>')
for m in mats:
    x.append(f'<material id="{mid[m]}" name="{esc(m)}"><instance_effect url="#{mid[m]}-fx"/></material>')
x.append('</library_materials><library_geometries>')
gid = {}
for i, ((t, m), (V, F)) in enumerate(tris.items()):
    g = f'g{i}'; gid[(t, m)] = g
    pos = ' '.join(f'{a:.1f} {b:.1f} {c:.1f}' for a, b, c in V)
    idx = ' '.join(f'{a} {b} {c}' for a, b, c in F)
    x.append(f'<geometry id="{g}" name="{esc(t)}_{esc(m)}"><mesh>'
             f'<source id="{g}-p"><float_array id="{g}-pa" count="{len(V) * 3}">{pos}</float_array>'
             f'<technique_common><accessor source="#{g}-pa" count="{len(V)}" stride="3"><param name="X" type="float"/><param name="Y" type="float"/><param name="Z" type="float"/></accessor></technique_common></source>'
             f'<vertices id="{g}-v"><input semantic="POSITION" source="#{g}-p"/></vertices>'
             f'<triangles material="mat" count="{len(F)}"><input semantic="VERTEX" source="#{g}-v" offset="0"/><p>{idx}</p></triangles>'
             f'</mesh></geometry>')
x.append('</library_geometries><library_visual_scenes><visual_scene id="scene" name="臺中高工停車場_配置1">')
for t in sorted({t for t, _ in tris}):
    x.append(f'<node id="n{abs(hash(t)) % 10**8}" name="{esc(t)}">')
    for (tt, m), g in gid.items():
        if tt == t:
            x.append(f'<instance_geometry url="#{g}"><bind_material><technique_common>'
                     f'<instance_material symbol="mat" target="#{mid[m]}"/></technique_common></bind_material></instance_geometry>')
    x.append('</node>')
x.append('</visual_scene></library_visual_scenes><scene><instance_visual_scene url="#scene"/></scene></COLLADA>')
open(os.path.join(OUT, 'tcivs_layout1.dae'), 'w', encoding='utf-8').write('\n'.join(x))

# ---------------------------------------------------------------- 數量表（植栽建議）
rows = []
for k, g, note in ZONES:
    n_, d, col, h = SPEC[k]
    a = g.difference(curb).area / 1e4
    rows.append((k, n_, note, round(a, 1), '以m²計' if d == 0 else math.ceil(a * d)))
json.dump({'stalls': N_STALL, 'ada': N_ADA, 'rows': {str(k): len(v) for k, v in ROWS.items()}, 'planting': rows,
           'court_lights': COURT_LIGHT, 'lamps': LAMPS, 'scale': A, 'tpz_conflict': [
               (round(t[0]), round(t[1]), round(min(Point(t).distance(box(*s)) for s in stalls))) for t in CYP]},
          open(os.path.join(OUT, 'summary.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

# ---------------------------------------------------------------- 預覽（軸測）
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager as fm
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
fm.fontManager.addfont('/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc')
plt.rcParams['font.family'] = 'WenQuanYi Zen Hei'
from matplotlib.patches import Polygon as MPoly, Circle, PathPatch
from matplotlib.path import Path as MPath
ttl = f'臺中高工停車場「配置1」3D 模型｜汽車位 {N_STALL}＋無障礙 {N_ADA}｜球場照明 5 座（H10m）'
# 鳥瞰：單一集合、逐面深度排序
fig = plt.figure(figsize=(22, 12))
ax = fig.add_subplot(111, projection='3d')
allp, allc = [], []
for (t, m), (V, F) in tris.items():
    if t == '01-現況-周邊':
        continue
    (r, g, b), a = MAT[m]
    Va = np.array(V)
    for f in F:
        allp.append(Va[list(f)]); allc.append((r / 255, g / 255, b / 255, a))
ax.add_collection3d(Poly3DCollection(allp, facecolors=allc, edgecolor='none', zsort='max'))
ax.set_xlim(-800, 15800); ax.set_ylim(-3600 - 4000, 2400 + 4000); ax.set_zlim(0, 2000)
ax.set_box_aspect((16600, 14000, 2000), zoom=1.35); ax.view_init(elev=38, azim=-62); ax.set_axis_off()
ax.set_title(ttl, fontsize=16)
fig.savefig(os.path.join(OUT, '預覽_鳥瞰.png'), dpi=90, bbox_inches='tight'); plt.close(fig)
# 俯視：依高程順序繪 2D
fig, ax = plt.subplots(figsize=(24, 10))
for p_, z0, z1, m, t in sorted(prisms, key=lambda q: q[2]):
    (r, g, b), a = MAT[m]
    verts, codes = [], []
    for ring in [p_.exterior] + list(p_.interiors):
        cs = [(x_, -y_) for x_, y_ in ring.coords]
        verts += cs; codes += [MPath.MOVETO] + [MPath.LINETO] * (len(cs) - 2) + [MPath.CLOSEPOLY]
    ax.add_patch(PathPatch(MPath(verts, codes), fc=(r / 255, g / 255, b / 255, a), ec='none'))
ax.plot([FENCE[0][0], FENCE[1][0]], [-FENCE[0][1]] * 2, color='0.4', lw=1.5)
sty = {'喬木': (230, '#4f8c46'), '小喬木': (130, '#6aa35a'), '柏科': (130, '#285f37'), '球場燈': (90, '#f2c200'),
       '路燈': (60, '#f2c200'), '庭園燈': (40, '#f2c200'), '監視器': (35, '#222222')}
for kind, u, v, rot, t in objs:
    r, col = sty[kind]
    ax.add_patch(Circle((u, -v), r, fc=col, ec='k', lw=0.3, alpha=0.9, zorder=5))
for s_, u, v in labels:
    ax.text(u, -v, s_, ha='center', va='center', fontsize=5, color='k', zorder=6)
ax.set_xlim(-800, 15800); ax.set_ylim(-2400, 3600); ax.set_aspect('equal'); ax.set_axis_off()
ax.set_title(ttl + '（俯視）', fontsize=16)
fig.savefig(os.path.join(OUT, '預覽_俯視.png'), dpi=110, bbox_inches='tight'); plt.close(fig)
print('stalls', N_STALL, 'ada', N_ADA, {k: len(v) for k, v in ROWS.items()})
