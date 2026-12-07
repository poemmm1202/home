# -*- coding: utf-8 -*-
"""
臺中高工 原機械大樓拆除基地 停車場 條件式規劃
產生：00 疊圖分析圖、方案A/B/C 配置平面圖（DXF，單位 cm，1:1）
用法：python3 gen_plans.py <現況.dxf> <設計.dxf> <輸出資料夾>
"""
import sys, math, os
import ezdxf
from ezdxf import bbox as ebbox
from ezdxf.enums import TextEntityAlignment as TA

SURVEY, DESIGN, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
os.makedirs(OUT, exist_ok=True)

# ---------------------------------------------------------------- 基本資料
DX_SURVEY = 87615.7          # 現況.dxf → 設計.dxf 座標平移量（以 B.M 及基地線比對）
X0, Y0 = 248711.0, -191382.0  # 局部座標原點：基地西北角（u 向東、v 向南，單位 cm）
CTX = (245500, -197600, 264800, -186600)   # 參考底圖擷取範圍
FRAME = (245000, -201800, 268600, -185600)  # 圖框範圍

def P(u, v):
    return (X0 + u, Y0 - v)

def UV(x, y):
    return (x - X0, Y0 - y)

ddoc = ezdxf.readfile(DESIGN)
dmsp = ddoc.modelspace()
sdoc = ezdxf.readfile(SURVEY)
smsp = sdoc.modelspace()

SITE = None
for e in dmsp.query('LWPOLYLINE[layer=="AD"]'):
    SITE = [(x, y) for x, y, *_ in e.get_points()]
SITE_OLD = SITE
BOUNDARY = os.environ.get('BOUNDARY_DXF')     # 業主提供之新範圍線（WALL 圖層，現況座標）
if BOUNDARY:
    for e in ezdxf.readfile(BOUNDARY).modelspace().query('LWPOLYLINE[layer=="WALL"]'):
        SITE = [(x + DX_SURVEY, y) for x, y, *_ in e.get_points()]
    if SITE[0] == SITE[-1]:
        SITE = SITE[:-1]
    X0 = min(x for x, y in SITE)          # 局部座標原點移至新範圍西緣
SITE_SURVEY = None
for e in smsp.query('LWPOLYLINE[layer=="基地線"]'):
    SITE_SURVEY = [(x + DX_SURVEY, y) for x, y, *_ in e.get_points()]
TREES = sorted([(c.dxf.center.x, c.dxf.center.y) for c in dmsp.query('CIRCLE')
                if c.dxf.color == 3 and c.dxf.layer == '0.15'])
assert SITE and len(TREES) == 8
OLD_BLDG = None
for e in smsp.query('LWPOLYLINE[layer=="93110"]'):
    pts = [(x + DX_SURVEY, y) for x, y, *_ in e.get_points()]
    if any(abs(x - 249216) < 5 and abs(y + 191382) < 5 for x, y in pts):
        OLD_BLDG = pts
COURTS = []
for e in smsp.query('LWPOLYLINE[layer=="93552"]'):
    pts = [(x + DX_SURVEY, y) for x, y, *_ in e.get_points()]
    xs = [p[0] for p in pts]; ys = [p[1] for p in pts]
    if 254000 < min(xs) < 262000 and -191500 < min(ys) < -188000 and 800 < max(xs) - min(xs) < 1100:
        COURTS.append(pts)
CREEK = [(256718, -195209), (258872, -194287), (260491, -193558), (260954, -193328),
         (261387, -193133), (262951, -192473)]

TREE_UV = [UV(*t) for t in TREES]
TPZ_R = 200          # 樹木保護區半徑（推估值，待胸徑實測後修正）
TREE_ZONE = (min(u for u, v in TREE_UV) - TPZ_R, max(u for u, v in TREE_UV) + TPZ_R)
V_TPZ = min(v for u, v in TREE_UV) - TPZ_R   # 保護區北緣 v

def chamfer_u(v):
    """基地在深度 v 處最東側之 u 值（以範圍線求交）"""
    y = Y0 - v
    xs = []
    n = len(SITE)
    for i in range(n):
        (x1, y1), (x2, y2) = SITE[i], SITE[(i + 1) % n]
        if (y1 - y) * (y2 - y) <= 0 and y1 != y2:
            xs.append(x1 + (y - y1) / (y2 - y1) * (x2 - x1))
    return max(xs) - X0 if xs else 0

# ---------------------------------------------------------------- 圖層
LAYERS = [
    ('00-基地-設計界線', 4, 'CONTINUOUS', 50),
    ('00-基地-實測界線比對', 6, 'DASHED', 25),
    ('01-既有-參考底圖', 8, 'CONTINUOUS', 0),
    ('01-既有-高程點', 9, 'CONTINUOUS', 0),
    ('01-既有-保留柏科', 3, 'CONTINUOUS', 35),
    ('01-既有-樹木保護區', 3, 'DASHED', 18),
    ('01-既有-原建物輪廓(拆除)', 8, 'DASHED', 18),
    ('01-既有-球場', 5, 'CONTINUOUS', 25),
    ('01-既有-溝渠', 150, 'CONTINUOUS', 35),
    ('02-分析-業主構想(非現況)', 40, 'DASHED', 13),
    ('02-分析-地勢排水', 1, 'CONTINUOUS', 35),
    ('02-分析-動線', 30, 'CONTINUOUS', 35),
    ('02-分析-限制', 1, 'DASHED', 25),
    ('02-分析-說明', 7, 'CONTINUOUS', 0),
    ('10-交通-車位-一般', 7, 'CONTINUOUS', 25),
    ('10-交通-車位-訪客', 2, 'CONTINUOUS', 25),
    ('10-交通-車位-無障礙', 5, 'CONTINUOUS', 25),
    ('10-交通-車位-機車', 6, 'CONTINUOUS', 18),
    ('10-交通-車位編號', 7, 'CONTINUOUS', 0),
    ('10-交通-車道邊線', 7, 'CONTINUOUS', 35),
    ('10-交通-行車方向', 1, 'CONTINUOUS', 25),
    ('10-交通-迴車區', 1, 'CONTINUOUS', 18),
    ('10-交通-車擋', 8, 'CONTINUOUS', 13),
    ('10-交通-出入口', 1, 'CONTINUOUS', 50),
    ('20-人行-步道', 32, 'CONTINUOUS', 25),
    ('20-人行-穿越線', 7, 'CONTINUOUS', 18),
    ('30-景觀-草坪', 82, 'CONTINUOUS', 0),
    ('30-景觀-灌木植栽', 94, 'CONTINUOUS', 18),
    ('30-景觀-雨水花園', 140, 'CONTINUOUS', 25),
    ('30-景觀-矮牆', 33, 'CONTINUOUS', 35),
    ('40-鋪面-透水瀝青', 252, 'CONTINUOUS', 0),
    ('40-鋪面-植草磚', 62, 'CONTINUOUS', 0),
    ('40-鋪面-透水磚', 42, 'CONTINUOUS', 0),
    ('40-鋪面-碎石步道', 33, 'CONTINUOUS', 18),
    ('50-排水-線型截水溝', 150, 'CONTINUOUS', 35),
    ('50-排水-集水井', 150, 'CONTINUOUS', 35),
    ('50-排水-坡向', 150, 'CONTINUOUS', 18),
    ('60-設施-路燈', 2, 'CONTINUOUS', 25),
    ('60-設施-監視器', 1, 'CONTINUOUS', 25),
    ('60-設施-菱形網', 6, 'CONTINUOUS', 50),
    ('60-設施-球場照明(基地外建議)', 2, 'DASHED', 25),
    ('80-標註-尺寸', 7, 'CONTINUOUS', 0),
    ('80-標註-文字', 7, 'CONTINUOUS', 0),
    ('90-圖框', 7, 'CONTINUOUS', 50),
    ('90-圖例', 7, 'CONTINUOUS', 0),
]

def new_doc():
    doc = ezdxf.new('R2018', setup=True)
    doc.header['$INSUNITS'] = 5          # 公分
    doc.header['$MEASUREMENT'] = 1
    doc.header['$LTSCALE'] = 50
    doc.styles.new('中文', dxfattribs={'font': 'msjh.ttc'})
    for n, c, lt, lw in LAYERS:
        lay = doc.layers.add(n, color=c)
        if lt != 'CONTINUOUS':
            lay.dxf.linetype = lt
        if lw:
            lay.dxf.lineweight = lw
    ds = doc.dimstyles.new('公分標註')
    ds.dxf.dimtxt = 55; ds.dxf.dimasz = 40; ds.dxf.dimexe = 25; ds.dxf.dimexo = 25
    ds.dxf.dimgap = 12; ds.dxf.dimdec = 0; ds.dxf.dimtxsty = '中文'; ds.dxf.dimtad = 1
    ds.dxf.dimblk = 'ARCHTICK'; ds.dxf.dimclrd = 7; ds.dxf.dimclre = 7; ds.dxf.dimclrt = 7
    return doc

# ---------------------------------------------------------------- 繪圖工具
class Pen:
    def __init__(self, doc):
        self.doc = doc
        self.m = doc.modelspace()

    def pl(self, pts, layer, closed=False, **kw):
        return self.m.add_lwpolyline(pts, close=closed, dxfattribs={'layer': layer, **kw})

    def rect(self, u1, v1, u2, v2, layer, **kw):
        return self.pl([P(u1, v1), P(u2, v1), P(u2, v2), P(u1, v2)], layer, True, **kw)

    def line(self, a, b, layer, **kw):
        return self.m.add_line(a, b, dxfattribs={'layer': layer, **kw})

    def circle(self, c, r, layer, **kw):
        return self.m.add_circle(c, r, dxfattribs={'layer': layer, **kw})

    def text(self, s, at, h=60, layer='80-標註-文字', align=TA.MIDDLE_CENTER, rot=0, **kw):
        t = self.m.add_text(s, height=h, rotation=rot,
                            dxfattribs={'layer': layer, 'style': '中文', **kw})
        t.set_placement(at, align=align)
        return t

    def mtext(self, s, at, h=55, width=None, layer='80-標註-文字', **kw):
        mt = self.m.add_mtext(s, dxfattribs={'layer': layer, 'style': '中文', 'char_height': h, **kw})
        mt.dxf.insert = at
        mt.dxf.attachment_point = 1
        if width:
            mt.dxf.width = width
        return mt

    def hatch(self, pts, layer, pattern='SOLID', scale=1.0, angle=0, color=None):
        h = self.m.add_hatch(color=color if color is not None else 256, dxfattribs={'layer': layer})
        if pattern == 'SOLID':
            h.set_solid_fill(color=color if color is not None else 256)
        else:
            h.set_pattern_fill(pattern, scale=scale, angle=angle, color=color if color is not None else 256)
        h.paths.add_polyline_path(pts, is_closed=True)
        return h

    def hatch_rect(self, u1, v1, u2, v2, layer, **kw):
        return self.hatch([P(u1, v1), P(u2, v1), P(u2, v2), P(u1, v2)], layer, **kw)

    def dim(self, p1, p2, base, angle=0, text='<>'):
        d = self.m.add_linear_dim(base=base, p1=p1, p2=p2, angle=angle, dimstyle='公分標註',
                                  text=text, dxfattribs={'layer': '80-標註-尺寸'})
        d.render()

    def arrow(self, a, b, layer, head=120, width=None):
        self.line(a, b, layer)
        ang = math.atan2(b[1] - a[1], b[0] - a[0])
        for s in (+1, -1):
            q = (b[0] - head * math.cos(ang + s * 0.4), b[1] - head * math.sin(ang + s * 0.4))
            self.line(b, q, layer)

    def flow_arrow(self, u, v, direction, layer='10-交通-行車方向', L=500):
        """direction: 'E','W'。實心箭頭"""
        s = 1 if direction == 'E' else -1
        a = P(u - s * L / 2, v); b = P(u + s * L / 2, v)
        shaft = [P(u - s * L / 2, v - 25), P(u + s * (L / 2 - 150), v - 25),
                 P(u + s * (L / 2 - 150), v - 70), P(u + s * L / 2, v),
                 P(u + s * (L / 2 - 150), v + 70), P(u + s * (L / 2 - 150), v + 25),
                 P(u - s * L / 2, v + 25)]
        self.hatch(shaft, layer, color=1)
        self.pl(shaft, layer, closed=True)

pen = None  # 由各圖設定

# ---------------------------------------------------------------- 參考底圖
def clone_entity(m, e, layer, dx):
    t = e.dxftype()
    a = {'layer': layer}
    try:
        if t == 'LINE':
            m.add_line((e.dxf.start.x + dx, e.dxf.start.y), (e.dxf.end.x + dx, e.dxf.end.y), dxfattribs=a)
        elif t == 'LWPOLYLINE':
            pts = [(x + dx, y, s, ee, b) for x, y, s, ee, b in e.get_points('xyseb')]
            m.add_lwpolyline(pts, format='xyseb', close=e.closed, dxfattribs=a)
        elif t == 'POLYLINE':
            pts = [(v.dxf.location.x + dx, v.dxf.location.y) for v in e.vertices]
            if len(pts) > 1:
                m.add_lwpolyline(pts, close=e.is_closed, dxfattribs=a)
        elif t == 'ARC':
            m.add_arc((e.dxf.center.x + dx, e.dxf.center.y), e.dxf.radius, e.dxf.start_angle,
                      e.dxf.end_angle, dxfattribs=a)
        elif t == 'CIRCLE':
            m.add_circle((e.dxf.center.x + dx, e.dxf.center.y), e.dxf.radius, dxfattribs=a)
        elif t == 'TEXT':
            ins = e.dxf.align_point if (e.dxf.halign or e.dxf.valign) and e.dxf.hasattr('align_point') else e.dxf.insert
            tt = m.add_text(e.dxf.text, height=e.dxf.height, rotation=e.dxf.rotation,
                            dxfattribs={**a, 'style': '中文'})
            tt.dxf.insert = (ins.x + dx, ins.y)
            if e.dxf.halign or e.dxf.valign:
                tt.dxf.halign = e.dxf.halign; tt.dxf.valign = e.dxf.valign
                tt.dxf.align_point = (ins.x + dx, ins.y)
        elif t == 'MTEXT':
            pass
    except Exception:
        pass

def inside_site_box(bb):
    return (bb.extmin.x > 248650 and bb.extmax.x < 261250 and bb.extmin.y > -193600 and bb.extmax.y < -191330)

def draw_context(doc, exclude_site=True, demo_layer=None):
    m = doc.modelspace()
    x1, y1, x2, y2 = CTX
    for e in smsp:
        t = e.dxftype()
        if t in ('HATCH', 'DIMENSION', 'LEADER', 'MTEXT', 'SPLINE', 'ELLIPSE'):
            continue
        if e.dxf.layer in ('基地線', 'A_GRID', 'AREA', 'A_AREA', 'f-text', 'HATCH'):
            continue
        try:
            bb = ebbox.extents([e], fast=True)
        except Exception:
            continue
        if not bb.has_data:
            continue
        ex1, ey1, ex2, ey2 = bb.extmin.x + DX_SURVEY, bb.extmin.y, bb.extmax.x + DX_SURVEY, bb.extmax.y
        if ex2 < x1 or ex1 > x2 or ey2 < y1 or ey1 > y2:
            continue
        if ex1 < x1 - 2000 or ex2 > x2 + 2000 or ey1 < y1 - 2000 or ey2 > y2 + 2000:
            continue   # 跨越整張圖的長線（座標網、行政界）略過
        sb = ebbox.BoundingBox([(ex1, ey1), (ex2, ey2)])
        is_el0 = e.dxf.layer in ('98120', '98111', '98112')
        demo = False
        if exclude_site and inside_site_box(sb):
            if demo_layer is None:
                continue
            demo = not is_el0   # 基地內原建物等現況，另以「原建物輪廓」表示
        is_el = e.dxf.layer in ('98120', '98111', '98112')
        layer = '01-既有-高程點' if is_el else ('01-既有-參考底圖' if not demo else demo_layer)
        if t == 'INSERT':
            try:
                for v in e.virtual_entities():
                    clone_entity(m, v, layer, DX_SURVEY)
            except Exception:
                pass
        else:
            clone_entity(m, e, layer, DX_SURVEY)

def draw_common(pen, scheme_title, old_design=False):
    m = pen.m
    # 基地界線
    pen.pl(SITE, '00-基地-設計界線', closed=True)
    # 柏科與保護區
    for i, (x, y) in enumerate(TREES, 1):
        pen.circle((x, y), 150, '01-既有-保留柏科')
        pen.circle((x, y), 25, '01-既有-保留柏科')
        pen.circle((x, y), TPZ_R, '01-既有-樹木保護區')
        pen.text(f'T{i}', (x, y + 175), h=45, layer='01-既有-保留柏科')
    # 球場
    for c in COURTS:
        pen.pl(c, '01-既有-球場', closed=True)
    cx = sum(p[0] for c in COURTS for p in c) / (len(COURTS) * len(COURTS[0]))
    pen.text('既有排球場（基地外）', (cx, -189830), h=90, layer='01-既有-球場')
    pen.pl(CREEK, '01-既有-溝渠')
    pen.text('既有排水溝渠（水利設施，退縮距離待確認）', (258600, -194700), h=60,
             layer='01-既有-溝渠', rot=22)

# ---------------------------------------------------------------- 圖框、指北、比例尺、圖例
def frame(pen, title, sub, legend_items, table_rows, notes, notes_title='說明（條件式規劃）'):
    x1, y1, x2, y2 = FRAME
    pen.pl([(x1, y1), (x2, y1), (x2, y2), (x1, y2)], '90-圖框', closed=True)
    pen.pl([(x1 + 150, y1 + 150), (x2 - 150, y1 + 150), (x2 - 150, y2 - 150), (x1 + 150, y2 - 150)],
           '90-圖框', closed=True)
    # 下方資訊列分隔
    ybar = -197900
    pen.line((x1 + 150, ybar), (x2 - 150, ybar), '90-圖框')
    pen.text(title, (x1 + 500, y2 - 550), h=220, layer='90-圖框', align=TA.LEFT)
    pen.text(sub, (x1 + 500, y2 - 900), h=90, layer='90-圖框', align=TA.LEFT)
    # 指北針（推定）
    nx, ny = x2 - 1650, y2 - 1500
    pen.circle((nx, ny), 450, '90-圖框')
    pen.hatch([(nx, ny + 430), (nx + 150, ny - 250), (nx, ny - 120)], '90-圖框', color=7)
    pen.pl([(nx, ny + 430), (nx + 150, ny - 250), (nx, ny - 120), (nx - 150, ny - 250)], '90-圖框', closed=True)
    pen.text('N', (nx, ny + 600), h=160, layer='90-圖框')
    pen.text('（依校區平面圖及航照推定，待確認）', (nx, ny - 600), h=55, layer='90-圖框')
    # 比例尺
    sx, sy = x2 - 2900, y2 - 3600
    for i, L in enumerate([0, 500, 1000, 2000]):
        pen.line((sx + L, sy), (sx + L, sy + 80), '90-圖框')
        pen.text(f'{L // 100}', (sx + L, sy + 160), h=60, layer='90-圖框')
    for a, b, fill in [(0, 500, True), (500, 1000, False), (1000, 2000, True)]:
        pts = [(sx + a, sy), (sx + b, sy), (sx + b, sy + 50), (sx + a, sy + 50)]
        pen.pl(pts, '90-圖框', closed=True)
        if fill:
            pen.hatch(pts, '90-圖框', color=7)
    pen.text('m', (sx + 2150, sy + 30), h=60, layer='90-圖框')
    pen.text('比例尺 1:250（A1）／1:500（A3）  單位：cm', (sx + 1000, sy - 150), h=55, layer='90-圖框')

    # 圖例
    lx, ly = x1 + 500, ybar - 350
    pen.text('圖例', (lx, ly), h=90, layer='90-圖例', align=TA.LEFT)
    col_w = 3200
    for i, (name, kind, layer, extra) in enumerate(legend_items):
        cx = lx + (i // 7) * col_w
        cy = ly - 350 - (i % 7) * 300
        box = [(cx, cy - 90), (cx + 400, cy - 90), (cx + 400, cy + 90), (cx, cy + 90)]
        if kind == 'hatch':
            pen.hatch(box, layer, **extra); pen.pl(box, layer, closed=True)
        elif kind == 'box':
            pen.pl(box, layer, closed=True)
        elif kind == 'line':
            pen.line((cx, cy), (cx + 400, cy), layer)
        elif kind == 'circle':
            pen.circle((cx + 200, cy), 80, layer)
        elif kind == 'dot':
            pen.circle((cx + 200, cy), 45, layer); pen.hatch([(cx+170, cy-30),(cx+230,cy-30),(cx+230,cy+30),(cx+170,cy+30)], layer)
        pen.text(name, (cx + 520, cy), h=60, layer='90-圖例', align=TA.MIDDLE_LEFT)

    # 統計表
    tx, ty = x1 + 10600, ybar - 350
    pen.text('數量統計', (tx, ty), h=90, layer='90-圖例', align=TA.LEFT)
    for i, (k, v) in enumerate(table_rows):
        yy = ty - 330 - i * 250
        pen.line((tx, yy - 125), (tx + 3600, yy - 125), '90-圖例')
        pen.text(k, (tx + 50, yy), h=60, layer='90-圖例', align=TA.MIDDLE_LEFT)
        pen.text(v, (tx + 3550, yy), h=60, layer='90-圖例', align=TA.MIDDLE_RIGHT)
    # 註記
    nx2 = x1 + 14700
    pen.text(notes_title, (nx2, ty), h=90, layer='90-圖例', align=TA.LEFT)
    if callable(notes):
        notes(nx2, ty - 250)
    else:
        pen.mtext('\\P'.join(notes), (nx2, ty - 200), h=52, width=8300, layer='90-圖例')

# ---------------------------------------------------------------- 車位繪製
class Stalls:
    def __init__(self, pen):
        self.pen = pen
        self.n = 0
        self.count = {'一般': 0, '訪客': 0, '無障礙': 0, '機車': 0}

    def _num(self, label, at, h=45):
        self.pen.text(label, at, h=h, layer='10-交通-車位編號')

    def row90(self, u_start, n, v_front, depth, facing, kinds=None, width=250, stop=True):
        """垂直停車列。facing='S' 表示車頭朝南（車位在車道北側，v_front 為車位南緣）。
        kinds: 長度 n 的 list，元素 '一般'/'訪客'/'無障礙'"""
        u = u_start
        for i in range(n):
            k = kinds[i] if kinds else '一般'
            w = 350 if k == '無障礙' else width
            if facing == 'S':
                v1, v2 = v_front - depth, v_front
                vstop = v1 + 80
            else:
                v1, v2 = v_front, v_front + depth
                vstop = v2 - 80
            layer = {'一般': '10-交通-車位-一般', '訪客': '10-交通-車位-訪客', '無障礙': '10-交通-車位-無障礙'}[k]
            self.pen.rect(u, v1, u + w, v2, layer)
            self.n += 1
            self.count[k] += 1
            if k == '無障礙':
                # 下車區斜線（150 寬）
                us = u + w - 150 if facing == 'S' else u
                self.pen.rect(us, v1, us + 150, v2, layer)
                for j in range(0, int(depth), 60):
                    a = P(us, v1 + j); b = P(us + 150, min(v2, v1 + j + 150))
                    self.pen.line(a, b, layer)
                self.pen.text('無障礙', P(u + (w - 150) / 2, (v1 + v2) / 2 - 90), h=45, layer=layer)
            if k == '訪客':
                self.pen.text('訪', P(u + w / 2, (v1 + v2) / 2 - 90), h=60, layer=layer)
            if stop:
                self.pen.rect(u + 50, vstop - 8, u + (w if k != '無障礙' else w - 150) - 50, vstop + 8, '10-交通-車擋')
            self._num(f'{self.n:02d}', P(u + (w - (150 if k == '無障礙' else 0)) / 2,
                                          (v1 + v2) / 2 + (60 if k in ('無障礙', '訪客') else 0)))
            u += w
        return u

    def row60(self, u_start, n, v_aisle, side, kinds=None, L=694, W=250):
        """60 度斜角停車（東行單向）。side='N' 車位在車道北側；v_aisle 為車道邊緣。"""
        du = W / math.sin(math.radians(60))       # 沿車道寬 288.7
        dv = L * math.sin(math.radians(60))       # 列深 601
        off = L * math.cos(math.radians(60))      # 347
        u = u_start
        for i in range(n):
            k = kinds[i] if kinds else '一般'
            layer = {'一般': '10-交通-車位-一般', '訪客': '10-交通-車位-訪客'}[k]
            if side == 'N':
                pts = [P(u, v_aisle), P(u + du, v_aisle), P(u + du + off, v_aisle - dv), P(u + off, v_aisle - dv)]
                c = P(u + du / 2 + off / 2, v_aisle - dv / 2)
            else:
                pts = [P(u, v_aisle), P(u + du, v_aisle), P(u + du + off, v_aisle + dv), P(u + off, v_aisle + dv)]
                c = P(u + du / 2 + off / 2, v_aisle + dv / 2)
            self.pen.pl(pts, layer, closed=True)
            self.n += 1; self.count[k] += 1
            self._num(f'{self.n:02d}', c)
            if k == '訪客':
                self.pen.text('訪', (c[0], c[1] - 110), h=55, layer=layer)
            u += du
        return u

    def moto(self, u_start, n, v_front, depth=200, w=100, facing='N'):
        u = u_start
        for i in range(n):
            v1, v2 = (v_front, v_front + depth) if facing == 'N' else (v_front - depth, v_front)
            self.pen.rect(u, v1, u + w, v2, '10-交通-車位-機車')
            self.count['機車'] += 1
            u += w
        self.pen.text(f'機車 {n} 格（M01–M{n:02d}）', P((u_start + u) / 2, (v1 + v2) / 2), h=55,
                      layer='10-交通-車位-機車')
        return u

# ---------------------------------------------------------------- 設施符號
def lamp(pen, u, v, tag):
    c = P(u, v)
    pen.circle(c, 45, '60-設施-路燈')
    pen.line((c[0] - 70, c[1]), (c[0] + 70, c[1]), '60-設施-路燈')
    pen.line((c[0], c[1] - 70), (c[0], c[1] + 70), '60-設施-路燈')
    pen.text(tag, (c[0] + 90, c[1] + 90), h=45, layer='60-設施-路燈', align=TA.LEFT)

def cctv(pen, u, v, ang_deg, tag):
    c = P(u, v)
    a = math.radians(ang_deg)
    tri = [c, (c[0] + 450 * math.cos(a - 0.45), c[1] + 450 * math.sin(a - 0.45)),
           (c[0] + 450 * math.cos(a + 0.45), c[1] + 450 * math.sin(a + 0.45))]
    pen.pl(tri, '60-設施-監視器', closed=True)
    pen.circle(c, 35, '60-設施-監視器')
    pen.text(tag, (c[0] - 90, c[1] - 110), h=45, layer='60-設施-監視器', align=TA.RIGHT)

def fence(pen, u1, u2, v, gaps=()):
    """菱形網：gaps = [(ua,ub),...] 開口"""
    segs = []
    cur = u1
    for a, b in sorted(gaps):
        segs.append((cur, a)); cur = b
    segs.append((cur, u2))
    for a, b in segs:
        pen.line(P(a, v), P(b, v), '60-設施-菱形網')
        u = a
        while u <= b:
            pen.rect(u - 10, v - 10, u + 10, v + 10, '60-設施-菱形網')
            u += 250

def court_lights(pen):
    """球場照明建議：沿各球場長邊（東西兩側）之間隙，每條 2 處，避開端線後方"""
    xs = []
    cs = sorted(COURTS, key=lambda c: min(p[0] for p in c))
    xs.append(min(p[0] for p in cs[0]) - 180)
    for a, b in zip(cs, cs[1:]):
        xs.append((max(p[0] for p in a) + min(p[0] for p in b)) / 2)
    xs.append(max(p[0] for p in cs[-1]) + 180)
    ytop = max(p[1] for p in cs[0]); ybot = min(p[1] for p in cs[0])
    k = 0
    for x in xs:
        for y in (ytop - (ytop - ybot) * 0.25, ytop - (ytop - ybot) * 0.75):
            k += 1
            pen.circle((x, y), 60, '60-設施-球場照明(基地外建議)')
            pen.text(f'SL{k}', (x + 80, y), h=45, layer='60-設施-球場照明(基地外建議)', align=TA.MIDDLE_LEFT)
    pen.text('球場照明建議：沿球場長邊設 10 處（基地外，可先檢討既有燈桿），燈具投向場內避免眩光',
             (sum(xs) / len(xs), ytop + 250), h=55, layer='60-設施-球場照明(基地外建議)')
    return k

def drain_pit(pen, u, v, tag='集水井'):
    pen.rect(u - 50, v - 50, u + 50, v + 50, '50-排水-集水井')
    pen.line(P(u - 50, v - 50), P(u + 50, v + 50), '50-排水-集水井')
    pen.line(P(u - 50, v + 50), P(u + 50, v - 50), '50-排水-集水井')
    pen.text(tag, P(u, v - 120), h=50, layer='50-排水-集水井')

def slope_arrow(pen, u, v, txt='i≥0.5%'):
    pen.arrow(P(u - 400, v), P(u + 400, v), '50-排水-坡向', head=90)
    pen.text(txt, P(u, v - 80), h=45, layer='50-排水-坡向')

def gravel_path(pen, poly_uv, label_at=None, label=None):
    """碎石步道 W180（可替代為飛石步道）"""
    pts = [P(u, v) for u, v in poly_uv]
    pen.hatch(pts, '40-鋪面-碎石步道', pattern='AR-SAND', scale=4, color=33)
    pen.pl(pts, '20-人行-步道', closed=True)
    if label_at:
        pen.text(label or '碎石步道 W1.8m（可替代：飛石步道，石板 60×40 間距 60）', P(*label_at), h=48,
                 layer='20-人行-步道')

def vdim(pen, u, v1, v2, off=-300):
    pen.dim(P(u, v1), P(u, v2), base=P(u + off, v1), angle=90)

def hdim(pen, u1, u2, v, off=300):
    pen.dim(P(u1, v), P(u2, v), base=P(u1, v - off), angle=0)

# =================================================================
# 00 疊圖分析圖
# =================================================================
def build_analysis():
    doc = new_doc(); pen = Pen(doc)
    A_SITE = abs(sum(x1 * y2 - x2 * y1 for (x1, y1), (x2, y2) in zip(SITE, SITE[1:] + SITE[:1]))) / 2 / 1e4
    draw_context(doc, exclude_site=True)
    draw_common(pen, '')
    pen.pl(SITE_SURVEY, '00-基地-實測界線比對', closed=True)
    pen.pl(OLD_BLDG, '01-既有-原建物輪廓(拆除)', closed=True)
    pen.text('原機械大樓 4R 輪廓（已／將拆除；拆除後地坪高程未知）', P(4300, 700), h=80,
             layer='01-既有-原建物輪廓(拆除)')
    # 業主構想配置（設計後預計位置，非現況）
    for e in dmsp.query('LWPOLYLINE[layer=="0.15"]'):
        if e.dxf.color == 40:
            pts = [(x, y) for x, y, *_ in e.get_points()]
            pen.pl(pts, '02-分析-業主構想(非現況)', closed=e.closed)
    pen.text('業主構想配置（設計後預計位置，非現況停車格）：單排 25 格 250×600', P(4000, 1450), h=60, layer='02-分析-業主構想(非現況)')
    # 深度分析
    u = 2200
    vdim(pen, u, 0, 2165, off=-350)
    vdim(pen, 6300, 0, V_TPZ, off=-350)
    vdim(pen, 6300, V_TPZ, 2160, off=-350)
    hdim(pen, 0, 12448, 0, off=-650)
    pen.text('北側邊界與球場南緣距離約 640', ((255402 + 260253) / 2, -191060), h=55, layer='02-分析-限制')
    # 樹木保護區帶
    pen.rect(TREE_ZONE[0], V_TPZ, TREE_ZONE[1], 2160, '02-分析-限制')
    pen.text('柏科保護帶：v≥%d 不得開挖、不得設車位' % V_TPZ, P((TREE_ZONE[0] + TREE_ZONE[1]) / 2, 2050 + 200),
             h=55, layer='02-分析-限制')
    # 地勢
    pen.arrow(P(800, 1100), P(11000, 1100), '02-分析-地勢排水', head=250)
    pen.text('地勢西高東低：既有點高程 45.27~45.63（西）→ 45.25／44.93（東），坡度約 0.3%~0.5%，需重新整地',
             P(5900, 1000), h=60, layer='02-分析-地勢排水')
    pen.circle(P(11700, 600), 250, '02-分析-地勢排水')
    pen.text('推定低點（鄰球場東南）→ 建議集水', P(11700, 250), h=55, layer='02-分析-地勢排水')
    # 動線
    pen.arrow(P(-1500, 1100), P(-50, 1100), '02-分析-動線', head=200)
    pen.text('主要出入口（西側校內道路）', P(-800, 900), h=55, layer='02-分析-動線')
    pen.arrow(P(12500, 800), P(13600, 800), '02-分析-動線', head=200)
    pen.text('東側出口／緊急出口（待確認）', P(13100, 600), h=55, layer='02-分析-動線')
    pen.arrow(P(9000, -1200), P(9000, -100), '02-分析-動線', head=200)
    pen.text('球場人流進出', P(9600, -700), h=55, layer='02-分析-動線')
    # 斜切邊、溝渠
    pen.text('東南斜切邊鄰溝渠：需護欄／車擋，不得設集水直排', P(11600, 2500), h=55, layer='02-分析-限制')
    pen.text('新範圍線（業主提供）與原基地線比對：西緣東移約 190cm、東北擴大（汙水處理設施保留，圍牆及其餘建物拆除）', P(12000, 1900 + 900),
             h=50, layer='00-基地-實測界線比對')
    notes = [
        f'【已知事實】新範圍線面積約 {A_SITE:,.0f} m²；條狀區為原機械大樓（4R），東北延伸區原為汙水處理設施及附屬建物（1B、1R），圍牆、1B、1R 拆除，汙水處理設施本體保留。',
        '【已知事實】8 棵柏科位置經業主確認正確（南緣東半段，間距 5.2~6.0 m）；圖中車位為業主構想，非現況。',
        '【合理推估】樹木保護半徑暫以 200 cm 計（胸徑未知，誤差 ±100 cm）。',
        '【合理推估】高程取自 1/1000 地形圖點位、為拆除前資料，誤差可能達 ±10~30 cm。',
        '【待確認】拆除後地坪高程、既有排水幹線位置與管底高程、地下管線。',
        '【待確認】水利用地允許使用項目；燈桿、監視器、菱形網是否屬「臨時物件」。',
        '【待確認】東側能否開設出口（拆除後可作消防次出入口）；汙水設施拆除後之管線遷改；圖面指北方向；大王椰子是否保留。',
        '【衝突】「只種灌木」與「增加遮蔭」無法同時達成，請業主決定。',
        '【設計條件】停車角度禁用 45°、60°（僅 90° 垂直或平行）；汽車位上限 68 格；草坪步道限飛石或碎石 W180。',
    ]
    frame(pen, '臺中高工停車場  00 疊圖分析圖', '現況實測（A1-02）＋設計草案疊合｜條件式規劃前置分析｜繪製日期 2026.12',
          [('新範圍線（業主提供）', 'line', '00-基地-設計界線', {}),
           ('原基地線（比對）', 'line', '00-基地-實測界線比對', {}),
           ('原建物輪廓（拆除）', 'line', '01-既有-原建物輪廓(拆除)', {}),
           ('保留柏科（不可移動）', 'circle', '01-既有-保留柏科', {}),
           ('樹木保護區 R=200（推估）', 'circle', '01-既有-樹木保護區', {}),
           ('業主構想配置（非現況）', 'box', '02-分析-業主構想(非現況)', {}),
           ('既有溝渠', 'line', '01-既有-溝渠', {}),
           ('地勢／排水分析', 'line', '02-分析-地勢排水', {}),
           ('動線分析', 'line', '02-分析-動線', {}),
           ('限制條件', 'line', '02-分析-限制', {}),
           ('既有高程點', 'dot', '01-既有-高程點', {}),
           ('參考底圖（現況實測平移套疊）', 'line', '01-既有-參考底圖', {})],
          [('基地面積（新範圍線）', f'約 {A_SITE:,.0f} m²'), ('基地深度（南北）', '2,165 cm'),
           ('柏科保護帶北緣', f'v = {V_TPZ:.0f} cm'), ('可用深度（保護帶以北）', f'{V_TPZ:.0f} cm'),
           ('業主構想車位（非現況）', '25 格'), ('套疊平移量', 'ΔX = +87,615.7 cm')],
          notes)
    doc.saveas(os.path.join(OUT, '00_疊圖分析圖.dxf'))
    return doc

# =================================================================
# 方案 A：容量優先 — 雙排垂直停車、雙向車道
# =================================================================
def paving_base(pen, poly_uv, layer, pattern, scale, color=None):
    pen.hatch([P(u, v) for u, v in poly_uv], layer, pattern=pattern, scale=scale, color=color)

def south_strip(pen, v_north, with_wall=True, jog=None):
    """南側柏科植栽帶（灌木）＋矮牆。jog=(u_end, v) 表示 u<u_end 段北緣改為 v"""
    if jog:
        pts = [(0, jog[1]), (jog[0], jog[1]), (jog[0], v_north), (chamfer_u(v_north), v_north)]
    else:
        pts = [(0, v_north), (chamfer_u(v_north), v_north)]
    # 沿斜切邊與南緣
    pts += [UV(261159, -192948)] if v_north < UV(261159, -192948)[1] else []
    pts += [UV(260491, -193558), UV(248711, -193547)]
    pts_xy = [P(u, v) for u, v in pts]
    pen.hatch(pts_xy, '30-景觀-灌木植栽', pattern='GRASS', scale=6, color=94)
    pen.pl(pts_xy, '30-景觀-灌木植栽', closed=True)
    if with_wall:
        # 新設植栽槽矮牆：沿植栽帶北緣，柏科保護區範圍改為「不開挖預鑄緣石」
        u = 0
        pen.pl([P(u, v + 15) for u, v in pts[:-2]], '30-景觀-矮牆')
        pen.text('新設植栽槽矮牆 W20 H45（洗石子＋預鑄花磚嵌板，延續既有花磚語彙）；柏科保護區段改不開挖預鑄緣石',
                 P(2500, v_north + 300), h=48, layer='30-景觀-矮牆', align=TA.LEFT)

def build_A():
    doc = new_doc(); pen = Pen(doc); S = Stalls(pen)
    draw_context(doc); draw_common(pen, 'A')
    v_n0, v_n1 = 50, 600            # 北排 550
    v_a0, v_a1 = 600, 1150          # 車道 550 雙向
    v_s1 = 1700                     # 南排 550（至保護帶北緣）
    u0, u_end = 600, 9300
    u_tr = 10700                    # 迴車區東界，以東為景觀區
    # 鋪面
    paving_base(pen, [(0, v_a0), (u_tr, v_a0), (u_tr, v_a1 + 550), (0, v_a1 + 550)],
                '40-鋪面-透水瀝青', 'DOTS', 12, color=252)
    pen.hatch_rect(u0, v_n0, u_end, v_n1, '40-鋪面-植草磚', pattern='NET', scale=16, color=62)
    pen.hatch_rect(u0, v_a1, u_end, v_s1, '40-鋪面-植草磚', pattern='NET', scale=16, color=62)
    # 北排（車頭朝南）：訪客 6 格在入口附近
    kinds_n = ['訪客'] * 6 + ['一般'] * 28
    end_n = S.row90(u0, 34, v_n1, 550, 'S', kinds_n)
    # 南排（車頭朝北）：無障礙 2 格（600 深，位於無柏科之西段）
    S.row90(u0, 2, v_a1, 600, 'N', ['無障礙', '無障礙'])
    end_s = S.row90(u0 + 700, 32, v_a1, 550, 'N')
    # 車道邊線、方向
    pen.line(P(0, v_a0), P(u_tr, v_a0), '10-交通-車道邊線')
    pen.line(P(0, v_a1), P(u_tr, v_a1), '10-交通-車道邊線')
    for u in (2000, 5000, 7800):
        pen.flow_arrow(u, v_a0 + 140, 'W'); pen.flow_arrow(u + 600, v_a1 - 140, 'E')
    # 迴車區＋緊急出口
    pen.rect(u_end + 100, v_n0, u_tr, v_s1, '10-交通-迴車區')
    pen.hatch_rect(u_end + 100, v_n0, u_tr, v_a0 - 50, '10-交通-迴車區', pattern='ANSI31', scale=25, color=1)
    pen.hatch_rect(u_end + 100, v_a1 + 50, u_tr, v_s1, '10-交通-迴車區', pattern='ANSI31', scale=25, color=1)
    pen.text('迴車區 14×16.5m（禁停標線）', P((u_end + u_tr) / 2 + 50, 300), h=55, layer='10-交通-迴車區')
    # 東端景觀區：草坪＋雨水花園＋碎石步道（鄰球場低點）
    land = [(u_tr, v_n0), (12448, v_n0), UV(261159, -192948), (chamfer_u(v_s1), v_s1), (u_tr, v_s1)]
    pen.hatch([P(u, v) for u, v in land], '30-景觀-草坪', pattern='GRASS', scale=8, color=82)
    pen.pl([P(u, v) for u, v in land], '30-景觀-草坪', closed=True)
    rg = [(u_tr + 200, 150), (11550, 150), (11550, 1050), (u_tr + 200, 1050)]
    pen.hatch([P(u, v) for u, v in rg], '30-景觀-雨水花園', pattern='GRAVEL', scale=8, color=140)
    pen.pl([P(u, v) for u, v in rg], '30-景觀-雨水花園', closed=True)
    pen.text('雨水花園 約 8.5×9m', P((u_tr + 11550) / 2 + 100, 600), h=50, layer='30-景觀-雨水花園')
    gravel_path(pen, [(u_tr, 1250), (11700, 1250), (11700, 0), (11880, 0), (11880, 1430), (u_tr, 1430)],
                label_at=(11300, 1600), label='碎石步道 W1.8m（可替代飛石）')
    pen.text('東端景觀區（草坪）', P(12000, 1300 - 900), h=50, layer='30-景觀-草坪', rot=90)
    pen.pl([P(5, v_a0), P(5, v_a1)], '10-交通-出入口')
    pen.text('主出入口（雙向 5.5m）', P(-700, 870), h=60, layer='10-交通-出入口')
    pen.flow_arrow(-600, v_a0 + 140, 'W', L=600); pen.flow_arrow(-600, v_a1 - 140, 'E', L=600)
    # 人行：入口穿越線 + 標線型人行道（車道北側 120）
    for k in range(6):
        pen.rect(150 + k * 0, v_a0 + k * 90, 450, v_a0 + k * 90 + 45, '20-人行-穿越線')
    pen.text('行人穿越線', P(300, v_a1 + 300), h=45, layer='20-人行-穿越線')
    # 北側邊帶、菱形網
    pen.hatch_rect(0, 0, 12448, v_n0, '30-景觀-灌木植栽', pattern='SOLID', color=94)
    fence(pen, 6400, 12300, 25, gaps=[(11700, 11880)])
    pen.text('菱形網 H=4.0m（鄰球場段，配重式基座，L≈57m，步道處設門）', P(9300, -150), h=55, layer='60-設施-菱形網')
    # 南側植栽帶
    south_strip(pen, v_s1, jog=(u0 + 700, v_s1 + 50))
    # 排水
    pen.line(P(600, 70), P(u_tr + 200, 70), '50-排水-線型截水溝')
    pen.text('線型截水溝 W30（沿北緣，西→東導入雨水花園）', P(3000, -120), h=48, layer='50-排水-線型截水溝')
    drain_pit(pen, 11400, 950, '溢流井→接既有排水（待確認）')
    for u in (2500, 6500, 10000):
        slope_arrow(pen, u, 900)
    # 路燈：南帶（避開保護區）＋北緣（與菱形網立柱整合）
    lamps = [(1300, 1900), (3800, 1900), (9700, 1900), (6500, 25), (9000, 25), (11500, 25), (4000, 25)]
    for i, (u, v) in enumerate(lamps, 1):
        lamp(pen, u, v, f'L{i}')
    cams = [(300, 1900, 30, 'C1 入口車牌辨識'), (4000, 25, -60, 'C2'), (6500, 25, -150, 'C3'),
            (9700, 1900, 60, 'C4'), (11500, 25, -120, 'C5'), (12100, 1500, 150, 'C6 溝渠側')]
    for u, v, a, t in cams:
        cctv(pen, u, v, a, t)
    nsl = court_lights(pen)
    # 尺寸
    vdim(pen, -200, 0, v_n0, off=-250); vdim(pen, -200, v_n0, v_n1, off=-250)
    vdim(pen, -200, v_a0, v_a1, off=-250); vdim(pen, -200, v_a1, v_s1, off=-250)
    vdim(pen, -200, v_s1, 2165, off=-250)
    hdim(pen, u0, u0 + 250, v_n0, off=200); hdim(pen, u0, u0 + 350, v_s1 + 50, off=-250)
    c = S.count
    total = c['一般'] + c['訪客'] + c['無障礙']
    rows = [('汽車一般車位（250×550）', f"{c['一般']} 格"), ('訪客車位', f"{c['訪客']} 格"),
            ('無障礙車位（350×600）', f"{c['無障礙']} 格"), ('汽車合計', f'{total} 格'),
            ('機車車位', '0 格'), ('路燈／監視器', f'{len(lamps)} 處／{len(cams)} 處'),
            ('菱形網', '約 57 m'), ('球場照明（基地外建議）', f'{nsl} 處')]
    notes = ['設計理念：雙排垂直停車＋雙向車道，以最短長度達成上限 68 格，東端餘地改為景觀與滯洪。',
             '車道 5.5 m 雙向；車位 250×550（依建築技術規則停車位最小尺寸，條次待查證）。',
             '北側球場旁僅留 50 cm 邊帶；草坪集中於東端（鄰球場低點），以碎石步道連接球場。',
             '僅西側單一出入口，東端設 14 m 迴車區；消防車無法貫穿，救災需求待確認。',
             '人車未分流：行人需走車道，僅入口設穿越線 → 安全性為三案最低。',
             '排水：整地為西→東縱坡≥0.5%，北緣截水溝→東端雨水花園→溢流井（鄰球場）。',
             '路燈 L 柱兼掛監視器 C；燈桿、菱形網採配重式基座以符合「臨時物件」原則（待確認）。',
             '鋪面：車道透水瀝青、車位植草磚；成本級距：中。']
    frame(pen, '臺中高工停車場  方案A 容量優先', '條件式規劃｜雙排垂直停車＋雙向車道｜單位 cm｜1:1 繪製',
          LEGEND_COMMON, rows, notes)
    doc.saveas(os.path.join(OUT, '方案A_容量優先.dxf'))
    return S.count, len(lamps), len(cams)

# =================================================================
# 方案 B：人車分流優先 — 北側獨立步道、60° 斜角單向停車
# =================================================================
def build_B():
    doc = new_doc(); pen = Pen(doc); S = Stalls(pen)
    draw_context(doc); draw_common(pen, 'B')
    v_w0, v_w1 = 50, 250            # 北側人行步道 200
    v_p1 = 350                      # 分隔植栽 100
    v_a0 = 350 + 601                # 北排 60° 列深 601
    v_a1 = v_a0 + 400               # 單向車道 4.0 m（兼消防通道淨寬）
    u0, u_end = 700, 11400
    # 鋪面
    pen.hatch_rect(0, v_a0, 12448, v_a1, '40-鋪面-透水瀝青', pattern='DOTS', scale=12, color=252)
    pen.hatch_rect(0, v_w0, 12300, v_w1, '40-鋪面-透水磚', pattern='BRICK', scale=6, color=42)
    pen.rect(0, v_w0, 12300, v_w1, '20-人行-步道')
    pen.text('北側人行步道 W2.0m（透水磚，與車行完全分離）', P(3000, 150), h=55, layer='20-人行-步道')
    pen.hatch_rect(0, v_w1, 12300, v_p1, '30-景觀-灌木植栽', pattern='GRASS', scale=5, color=94)
    pen.rect(0, v_w1, 12300, v_p1, '30-景觀-灌木植栽')
    # 北排 60°
    cw_mid = (TREE_ZONE[0] + TREE_ZONE[1]) / 2
    n1 = int((cw_mid - 150 - 347 - u0) // 288.7)
    S.row60(u0, n1, v_a0, 'N', ['訪客'] * 6 + ['一般'] * (n1 - 6))
    n2 = int((u_end - (cw_mid + 150)) // 288.7)
    S.row60(cw_mid + 150, n2, v_a0, 'N')
    # 南排：西段無障礙 2 格（90°）＋ 60° 斜角；中段柏科區不設車位；東段 60°
    S.row90(u0, 2, v_a1, 600, 'N', ['無障礙', '無障礙'])
    sw_end = TREE_ZONE[0] - 120 - 347
    n_sw = int((sw_end - (u0 + 700)) // 288.7)
    S.row60(u0 + 700, n_sw, v_a1, 'S')
    se_start = TREE_ZONE[1] + 50
    n_se = int((u_end - se_start) // 288.7)
    S.row60(se_start, n_se, v_a1, 'S')
    # 中段：步道＋灌木
    pen.hatch_rect(TREE_ZONE[0] - 100, v_a1, TREE_ZONE[1] + 50, v_a1 + 180, '40-鋪面-透水磚', pattern='BRICK', scale=6, color=42)
    pen.rect(TREE_ZONE[0] - 100, v_a1, TREE_ZONE[1] + 50, v_a1 + 180, '20-人行-步道')
    pen.text('柏科段人行步道 W1.8m（架高透水鋪面、不開挖）', P((TREE_ZONE[0] + TREE_ZONE[1]) / 2, v_a1 + 90), h=45, layer='20-人行-步道')
    # 車道
    pen.line(P(0, v_a0), P(12448, v_a0), '10-交通-車道邊線')
    pen.line(P(0, v_a1), P(12448, v_a1), '10-交通-車道邊線')
    for u in (1500, 4500, 7500, 10500):
        pen.flow_arrow(u, (v_a0 + v_a1) / 2, 'E')
    pen.text('單向車道 W4.0m（兼消防車通行淨寬）', P(6000, (v_a0 + v_a1) / 2 - 130), h=50, layer='10-交通-行車方向')
    pen.pl([P(5, v_a0), P(5, v_a1)], '10-交通-出入口')
    pen.text('入口（單向進）', P(-700, v_a0 - 150), h=60, layer='10-交通-出入口')
    pen.flow_arrow(-600, (v_a0 + v_a1) / 2, 'E', L=600)
    pen.pl([P(12443, v_a0), P(12443, v_a1)], '10-交通-出入口')
    pen.flow_arrow(12900, (v_a0 + v_a1) / 2, 'E', L=600)
    pen.text('東側出口（本案前提；若不可開設，須改雙向 5.5m 並減少約 10 格）', P(12000, -350), h=50, layer='10-交通-出入口')
    # 穿越線：西入口、柏科段中央、東端
    for uc in (350, (TREE_ZONE[0] + TREE_ZONE[1]) / 2, 11900):
        # 斑馬線（垂直跨越北排停車帶間的通道與車道）
        pen.rect(uc - 150, v_p1, uc + 150, v_a1, '20-人行-穿越線')
        for k in range(int((v_a1 - v_p1) // 100)):
            pen.rect(uc - 150, v_p1 + k * 100 + 20, uc + 150, v_p1 + k * 100 + 70, '20-人行-穿越線')
    pen.text('人行穿越通道（凸起式、標線）', P(350 + 900, v_a1 + 700), h=48, layer='20-人行-穿越線')
    # 植栽：南側
    south_strip(pen, v_a1 + 180 if False else v_a1 + 601)
    pen.hatch_rect(TREE_ZONE[0] - 100, v_a1 + 180, TREE_ZONE[1] + 50, v_a1 + 601, '30-景觀-灌木植栽', pattern='GRASS', scale=6, color=94)
    # 菱形網
    fence(pen, 6400, 12300, 25)
    pen.text('菱形網 H=4.0m（球場側，步道外側）', P(9300, -150), h=55, layer='60-設施-菱形網')
    # 排水
    pen.line(P(0, v_a0 + 15), P(12300, v_a0 + 15), '50-排水-線型截水溝')
    pen.text('線型截水溝 W30（車道北緣）', P(2500, v_a0 + 120), h=45, layer='50-排水-線型截水溝')
    drain_pit(pen, 12300, v_a0 - 200, '集水井→接既有排水（待確認）')
    for u in (3000, 8000):
        slope_arrow(pen, u, v_a1 - 60)
    lamps = [(1200, v_p1 - 50), (3700, v_p1 - 50), (6200, v_p1 - 50), (8700, v_p1 - 50), (11200, v_p1 - 50),
             (2500, v_a1 + 640), ((TREE_ZONE[0] + TREE_ZONE[1]) / 2, v_a1 + 90 + 0), (10200, v_a1 + 640)]
    for i, (u, v) in enumerate(lamps, 1):
        lamp(pen, u, v, f'L{i}')
    cams = [(200, v_p1 - 50, -20, 'C1 入口車牌辨識'), (3700, v_p1 - 50, -60, 'C2'), (6200, v_p1 - 50, -120, 'C3'),
            (8700, v_p1 - 50, -60, 'C4'), (11200, v_p1 - 50, -20, 'C5 出口'), (10200, v_a1 + 640, 150, 'C6 溝渠側')]
    for u, v, a, t in cams:
        cctv(pen, u, v, a, t)
    nsl = court_lights(pen)
    vdim(pen, -200, 0, v_w0, off=-250); vdim(pen, -200, v_w0, v_w1, off=-250)
    vdim(pen, -200, v_w1, v_p1, off=-250); vdim(pen, -200, v_p1, v_a0, off=-250)
    vdim(pen, -200, v_a0, v_a1, off=-250); vdim(pen, -200, v_a1, v_a1 + 601, off=-250)
    hdim(pen, u0, u0 + 288.7, v_a0, off=-150)
    c = S.count; total = c['一般'] + c['訪客'] + c['無障礙']
    rows = [('汽車一般車位（60°，250×550）', f"{c['一般']} 格"), ('訪客車位', f"{c['訪客']} 格"),
            ('無障礙車位（350×600）', f"{c['無障礙']} 格"), ('汽車合計', f'{total} 格'),
            ('機車車位', '0 格'), ('路燈／監視器', f'{len(lamps)} 處／{len(cams)} 處'),
            ('人行步道', '北側 W2.0 約 123 m＋柏科段 W1.8'), ('球場照明（基地外建議）', f'{nsl} 處')]
    notes = ['設計理念：行人與車輛完全分層——北側獨立步道連接西側道路與球場，車輛西進東出單向循環。',
             '60° 斜角停車＋單向 4.0 m 車道：進出不需倒車迴轉，視線佳；車道淨寬同時滿足消防車通行。',
             '柏科段不設車位，改為架高透水步道＋灌木帶，保護根系並提供南側人行連接。',
             '本案前提為東側可開設出口；若不可行，須改雙向車道並增設迴車區（車位減約 10 格）。',
             '排水：車道北緣截水溝→東端集水井（鄰球場東南角）。',
             '鋪面：步道透水磚、車道透水瀝青；成本級距：中高（步道、凸起穿越道）。']
    frame(pen, '臺中高工停車場  方案B 人車分流優先', '條件式規劃｜60° 斜角單向停車＋北側獨立步道｜單位 cm｜1:1 繪製',
          LEGEND_COMMON, rows, notes)
    doc.saveas(os.path.join(OUT, '方案B_人車分流優先.dxf'))
    return S.count, len(lamps), len(cams)

# =================================================================
# 方案 C：景觀整合優先 — 北側草坪步道＋雨水花園、單排垂直停車＋植栽島
# =================================================================
def build_C():
    doc = new_doc(); pen = Pen(doc); S = Stalls(pen)
    draw_context(doc); draw_common(pen, 'C')
    v_l1 = 600                      # 北側草坪 600
    v_r1 = 1150                     # 單排車位 550
    v_a1 = 1700                     # 雙向車道 550
    # 草坪
    pen.hatch_rect(0, 0, 10150, v_l1 - 60, '30-景觀-草坪', pattern='GRASS', scale=8, color=82)
    pen.rect(0, 0, 12448, v_l1, '30-景觀-草坪')
    pen.text('球場旁草坪（可穿越，臺北草／地毯草）', P(2600, 120), h=60, layer='30-景觀-草坪')
    # 蜿蜒步道（踏石／透水步道 W1.5）
    import numpy as np
    us = np.linspace(0, 10000, 50)
    mid = [(u, 290 + 120 * math.sin(u / 1500.0)) for u in us]
    gravel_path(pen, [(u, v - 90) for u, v in mid] + [(u, v + 90) for u, v in reversed(mid)],
                label_at=(6200, 560), label='草坪穿越碎石步道 W1.8m（曲線；可替代飛石步道）')
    ue, ve = mid[-1]
    gravel_path(pen, [(ue - 90, ve), (ue + 90, ve), (ue + 90, 0), (ue - 90, 0)])
    # 雨水花園（東北低點、鄰球場）
    rg = [P(10200, 60), P(12350, 60), P(12350, 520), P(10200, 520)]
    pen.hatch(rg, '30-景觀-雨水花園', pattern='GRAVEL', scale=8, color=140)
    pen.pl(rg, '30-景觀-雨水花園', closed=True)
    pen.text('雨水花園 約 21.5×4.6m（低點滯洪＋溢流井）', P(11270, 290), h=50, layer='30-景觀-雨水花園')
    drain_pit(pen, 12250, 450, '溢流井→接既有排水（待確認）')
    # 生態草溝：沿車位北緣
    pen.line(P(1450, v_l1 - 30), P(10200, v_l1 - 30), '50-排水-線型截水溝')
    pen.text('植生草溝（車位北緣，西→東導入雨水花園）', P(3000, v_l1 - 120), h=45, layer='50-排水-線型截水溝')
    # 單排車位（車頭朝北，從車道進）+ 植栽島 每 8 格
    u = 700
    # 無障礙需 600 長：向北多占 50（草溝前）
    u = S.row90(u, 2, v_r1, 600, 'S', ['無障礙', '無障礙'])
    islands = []
    def island(u):
        pen.hatch_rect(u, v_l1, u + 250, v_r1, '30-景觀-灌木植栽', pattern='GRASS', scale=5, color=94)
        pen.rect(u, v_l1, u + 250, v_r1, '30-景觀-矮牆')
        islands.append(u)
        return u + 250
    u = island(u)
    groups = [['訪客'] * 4 + ['一般'] * 4, ['一般'] * 8, ['一般'] * 8, ['一般'] * 8]
    for g in groups:
        ua = u
        u = S.row90(u, len(g), v_r1, 550, 'S', g)
        pen.hatch_rect(ua, v_l1, u, v_r1, '40-鋪面-植草磚', pattern='NET', scale=16, color=62)
        u = island(u)
    ua = u
    u = S.row90(u, 2, v_r1, 550, 'S')
    pen.hatch_rect(ua, v_l1, u, v_r1, '40-鋪面-植草磚', pattern='NET', scale=16, color=62)
    pen.text('植栽島 W2.5（灌木＋臨時大型樹缽可選，供遮蔭）', P(islands[2] + 125, v_l1 - 220), h=45, layer='30-景觀-灌木植栽')
    # 車道
    pen.hatch_rect(0, v_r1, 12300, v_a1, '40-鋪面-透水瀝青', pattern='DOTS', scale=12, color=252)
    pen.line(P(0, v_r1), P(12300, v_r1), '10-交通-車道邊線')
    pen.line(P(0, v_a1), P(12300, v_a1), '10-交通-車道邊線')
    for k, uu in enumerate((2000, 5500, 9000)):
        pen.flow_arrow(uu, v_r1 + 140, 'W'); pen.flow_arrow(uu + 600, v_a1 - 140, 'E')
    pen.pl([P(5, v_r1), P(5, v_a1)], '10-交通-出入口')
    pen.text('主出入口（雙向 5.5m）', P(-700, v_r1 - 150), h=60, layer='10-交通-出入口')
    pen.flow_arrow(-600, v_r1 + 140, 'W', L=600); pen.flow_arrow(-600, v_a1 - 140, 'E', L=600)
    # 迴車區
    pen.rect(u + 150, v_l1, 12300, v_a1, '10-交通-迴車區')
    pen.hatch_rect(u + 150, v_l1, 12300, v_r1, '10-交通-迴車區', pattern='ANSI31', scale=25, color=1)
    pen.text('迴車區', P((u + 12300) / 2 + 75, 880), h=55, layer='10-交通-迴車區')
    # 機車：南側西段（無柏科）
    pen.hatch_rect(700, v_a1, 4300, v_a1 + 200, '40-鋪面-植草磚', pattern='NET', scale=10, color=62)
    S.moto(700, 36, v_a1)
    south_strip(pen, v_a1 + 200)
    pen.hatch_rect(4300, v_a1, chamfer_u(v_a1) - 50, v_a1 + 200, '30-景觀-灌木植栽', pattern='GRASS', scale=6, color=94)
    # 菱形網：設於草坪與車位之間（球場段），預留步道開口
    gaps = [(7400, 7580), (9700, 9880)]
    fence(pen, 6400, 10200, v_l1 - 60, gaps=gaps)
    pen.text('菱形網 H=3.0m（草坪與車位之間，保護車輛；L≈38m）', P(8300, v_l1 - 230), h=48, layer='60-設施-菱形網')
    # 路燈：植栽島內＋庭園燈
    lamps = [(islands[i] + 125, (v_l1 + v_r1) / 2) for i in range(len(islands))]
    lamps += [(12000, v_a1 + 150)]
    for i, (uu, vv) in enumerate(lamps, 1):
        lamp(pen, uu, vv, f'L{i}')
    bollards = [(800 + i * 1200, 290 + 120 * math.sin((800 + i * 1200) / 1500.0) - 140) for i in range(8)]
    for i, (uu, vv) in enumerate(bollards, 1):
        pen.circle(P(uu, vv), 30, '60-設施-路燈')
    pen.text('步道庭園燈 H0.9m × 8', P(1500, -150), h=48, layer='60-設施-路燈')
    cams = [(islands[0] + 125, (v_l1 + v_r1) / 2, 160, 'C1 入口車牌辨識'), (islands[1] + 125, (v_l1 + v_r1) / 2, -30, 'C2'),
            (islands[3] + 125, (v_l1 + v_r1) / 2, -150, 'C3'), (islands[4] + 125, (v_l1 + v_r1) / 2, -30, 'C4'),
            (12000, v_a1 + 150, 120, 'C5 溝渠側')]
    for uu, vv, a, t in cams:
        cctv(pen, uu, vv, a, t)
    nsl = court_lights(pen)
    vdim(pen, -200, 0, v_l1, off=-250); vdim(pen, -200, v_l1, v_r1, off=-250)
    vdim(pen, -200, v_r1, v_a1, off=-250); vdim(pen, -200, v_a1, 2165, off=-250)
    hdim(pen, islands[1], islands[1] + 250, v_r1, off=-200)
    c = S.count; total = c['一般'] + c['訪客'] + c['無障礙']
    rows = [('汽車一般車位（250×550）', f"{c['一般']} 格"), ('訪客車位', f"{c['訪客']} 格"),
            ('無障礙車位（350×600）', f"{c['無障礙']} 格"), ('汽車合計', f'{total} 格'),
            ('機車車位（100×200）', f"{c['機車']} 格"), ('路燈／庭園燈／監視器', f'{len(lamps)}／8／{len(cams)} 處'),
            ('草坪／雨水花園', '約 640 m²／約 99 m²'), ('球場照明（基地外建議）', f'{nsl} 處')]
    notes = ['設計理念：以北側 6 m 草坪＋曲線步道延伸球場活動空間，停車退居南側，景觀與滯洪優先。',
             '單排垂直停車＋每 8 格植栽島（灌木；如業主同意可加臨時大型樹缽提供遮蔭）。',
             '雨水：車位植草磚滲透→植生草溝→東北低點雨水花園→溢流井，完全符合「排水設於球場附近」。',
             '菱形網移至草坪與車位之間：保護車輛，草坪仍屬球場側活動空間。',
             '南側西段設機車位；柏科段全區保留灌木帶，不開挖。',
             '代價：汽車位為三案最少；成本級距：中高（草坪、雨水花園），維護需求最高（割草、雨水花園清淤）。']
    frame(pen, '臺中高工停車場  方案C 景觀整合優先', '條件式規劃｜單排垂直停車＋草坪步道＋雨水花園｜單位 cm｜1:1 繪製',
          LEGEND_COMMON, rows, notes)
    doc.saveas(os.path.join(OUT, '方案C_景觀整合優先.dxf'))
    return S.count, len(lamps), len(cams)

LEGEND_COMMON = [
    ('設計界線', 'line', '00-基地-設計界線', {}),
    ('保留柏科（不可移動）', 'circle', '01-既有-保留柏科', {}),
    ('樹木保護區 R=200（推估）', 'circle', '01-既有-樹木保護區', {}),
    ('一般車位', 'box', '10-交通-車位-一般', {}),
    ('訪客車位', 'box', '10-交通-車位-訪客', {}),
    ('無障礙車位', 'box', '10-交通-車位-無障礙', {}),
    ('機車車位', 'box', '10-交通-車位-機車', {}),
    ('透水瀝青（車道）', 'hatch', '40-鋪面-透水瀝青', {'pattern': 'DOTS', 'scale': 12, 'color': 252}),
    ('植草磚（車位）', 'hatch', '40-鋪面-植草磚', {'pattern': 'NET', 'scale': 12, 'color': 62}),
    ('透水磚（步道）', 'hatch', '40-鋪面-透水磚', {'pattern': 'BRICK', 'scale': 6, 'color': 42}),
    ('碎石步道 W180（可替代飛石）', 'hatch', '40-鋪面-碎石步道', {'pattern': 'AR-SAND', 'scale': 4, 'color': 33}),
    ('灌木植栽', 'hatch', '30-景觀-灌木植栽', {'pattern': 'GRASS', 'scale': 6, 'color': 94}),
    ('草坪／雨水花園', 'hatch', '30-景觀-草坪', {'pattern': 'GRASS', 'scale': 8, 'color': 82}),
    ('菱形網', 'line', '60-設施-菱形網', {}),
    ('線型截水溝／草溝', 'line', '50-排水-線型截水溝', {}),
    ('路燈 L', 'circle', '60-設施-路燈', {}),
    ('監視器 C（掛於燈桿）', 'circle', '60-設施-監視器', {}),
    ('球場照明 SL（基地外建議）', 'circle', '60-設施-球場照明(基地外建議)', {}),
    ('迴車區', 'box', '10-交通-迴車區', {}),
    ('原建物／參考底圖', 'line', '01-既有-參考底圖', {}),
]

if __name__ == '__main__':
    build_analysis()
    res = {'A': build_A(), 'B': build_B(), 'C': build_C()}
    for k, (c, nl, nc) in res.items():
        print(k, c, '汽車合計', c['一般'] + c['訪客'] + c['無障礙'], '路燈', nl, '監視器', nc)
        assert c['一般'] + c['訪客'] + c['無障礙'] <= 68, '超過汽車位上限 68 格'
