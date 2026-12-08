# -*- coding: utf-8 -*-
"""
臺中高工停車場（原機械大樓拆除基地）—— 方案甲／乙／丙 產圖程式
  甲：東西一軸＋末端迴車（雙向 6.0 m 主軸，南北兩排 90° 垂直停車，車道末端禁停迴車格）
  乙：南北分區・單向環道（北線東行 6.0 m＋南線西行 4.0 m，中央碎石步道分隔帶，東端小客車迴轉區）
  丙：平行停車綠帶街道（雙向 5.5 m 街道，兩側平行停車＋灌木凸緣，東端圓形迴車）
底圖：業主「設計.dxf」——範圍線＝AD 圖層、柏科＝TREE_P12 圖塊、汙水設施＝93796／93130 圖層。
單位 cm、1:1；出圖 A2 1:300。
用法：python3 gen_jyb.py <設計.dxf> <輸出資料夾>
"""
import sys, os, math
import ezdxf
from ezdxf import colors
from ezdxf.enums import TextEntityAlignment
from shapely.geometry import Polygon, box, Point, LineString, MultiPolygon
from shapely.ops import unary_union

SRC, OUT = sys.argv[1], sys.argv[2]
os.makedirs(OUT, exist_ok=True)

# ------------------------------------------------------------ 座標
X0, Y0 = 248900.0, -191382.0        # 局部原點：u 向東、v 向南（cm）
def W(u, v):                         # 局部 → 世界
    return (X0 + u, Y0 - v)
def L(x, y):                         # 世界 → 局部
    return (x - X0, Y0 - y)

src = ezdxf.readfile(SRC)
smsp = src.modelspace()

SITE_W = None
for e in smsp.query('LWPOLYLINE[layer=="AD"]'):
    SITE_W = [(p[0], p[1]) for p in e.get_points()]
SITE = Polygon([L(*p) for p in SITE_W]).buffer(0)

# 柏科：設計.dxf 7 株（TREE_P12）＋實測第 8 株（設計圖未繪，依實測補，待確認）
TREES = sorted(L(e.dxf.insert.x, e.dxf.insert.y) for e in smsp.query('INSERT[name=="TREE_P12"]'))
TREE8 = (8563.0, 1929.0)
TREES_ALL = TREES + [TREE8]
TPZ_R = 200
TPZ = unary_union([Point(t).buffer(TPZ_R, 64) for t in TREES_ALL])
TPZ_N = min(v for u, v in TREES_ALL) - TPZ_R            # 保護範圍北緣
TZ_U0 = min(u for u, v in TREES_ALL) - TPZ_R            # 柏科段西端
TZ_U1 = max(u for u, v in TREES_ALL) + TPZ_R            # 柏科段東端

# 汙水處理設施（保留）
FAC = []
for lay in ('93796', '93130'):
    for e in smsp.query(f'LWPOLYLINE[layer=="{lay}"]'):
        pts = [L(p[0], p[1]) for p in e.get_points()]
        if all(12300 < u < 14200 and -2300 < v < 0 for u, v in pts):
            FAC.append(Polygon(pts).buffer(0))
FAC_U = unary_union(FAC)
fb = FAC_U.bounds
CLR = 150
FAC_ENV = box(fb[0] - CLR, fb[1] - CLR, fb[2] + CLR, fb[3] + CLR)   # 維修淨空 1.5 m 外緣＝菱形網

UE = 11950          # 條狀區東端（範圍線轉北處）；以東為東北擴大區：不停車、不進車
CAR_ZONE = SITE.intersection(box(-1000, -100, UE, 3000))
NE_ZONE = SITE.difference(box(-1000, -100, UE, 3000))
STORM = (12305, 462)            # 設計.dxf 既有陰井（接校區雨水系統，待確認）
COURT_U = (6500, 11353)         # 球場東西範圍（北側界外）

def south_v(u):
    """範圍線在 u 處之南緣 v"""
    ln = LineString([(u, -4000), (u, 4000)]).intersection(SITE)
    if ln.is_empty:
        return 0
    return max(c[1] for g in getattr(ln, 'geoms', [ln]) for c in g.coords)

# ------------------------------------------------------------ 植栽規格（全日照、好維護；僅灌木、地被、草坪）
SPEC = {
    # 代號: (名稱, 學名, 規格, 株/m²(0=以m²計), 顏色, 樣式, 比例, 日照)
    'S1': ('七里香', 'Murraya paniculata', 'H80 W40 綠籬', 4, 94, 'GRASS', 7, '全日照'),
    'S2': ('矮仙丹', 'Ixora × williamsii', 'H40 W30', 9, 30, 'GRASS', 5, '全日照'),
    'S3': ('黃金露花', 'Duranta erecta ‘Golden’', 'H50 W30', 9, 50, 'GRASS', 5, '全日照'),
    'S4': ('細葉雪茄花', 'Cuphea hyssopifolia', 'H30 W20', 16, 212, 'GRASS', 4, '全日照'),
    'S5': ('鵝掌藤', 'Schefflera arboricola', 'H70 W40', 6, 92, 'GRASS', 6, '全日照～半日照'),
    'S6': ('草海桐', 'Scaevola taccada', 'H60 W40', 4, 132, 'GRASS', 6, '全日照、耐旱'),
    'G1': ('蔓花生', 'Arachis pintoi', '3吋盆', 25, 112, 'DOTS', 14, '全日照'),
    'G2': ('越橘葉蔓榕', 'Ficus vaccinioides', '3吋盆', 16, 104, 'DOTS', 14, '半日照（柏科樹下）'),
    'L1': ('臺北草（草坪）', 'Zoysia matrella', '草毯', 0, 82, 'GRASS', 10, '全日照、耐踐踏'),
}

# ------------------------------------------------------------ 圖層
LAYERS = [
    ('00-範圍-基地範圍線', 1, 'DASHDOT', 50),
    ('01-現況-參考底圖', 8, 'Continuous', 0),
    ('01-現況-保留柏科', 3, 'Continuous', 35),
    ('01-現況-樹木保護範圍', 3, 'DASHED', 18),
    ('01-現況-汙水設施保留', 6, 'Continuous', 35),
    ('01-現況-設施維修淨空', 6, 'DASHED', 18),
    ('02-拆除-既有構造物', 9, 'DASHED', 13),
    ('10-車道-邊線', 7, 'Continuous', 35),
    ('10-車道-中心線', 2, 'CENTER', 18),
    ('10-車道-行車方向', 1, 'Continuous', 25),
    ('10-車道-消防救災動線', 1, 'DASHED', 35),
    ('11-停車-一般車位', 7, 'Continuous', 25),
    ('11-停車-無障礙車位', 5, 'Continuous', 35),
    ('11-停車-車位編號', 7, 'Continuous', 13),
    ('11-停車-車擋', 8, 'Continuous', 13),
    ('20-鋪面-瀝青混凝土', 252, 'Continuous', 0),
    ('20-鋪面-透水鋪面', 33, 'Continuous', 0),
    ('20-鋪面-植草磚', 62, 'Continuous', 0),
    ('20-鋪面-碎石步道', 42, 'Continuous', 18),
    ('20-鋪面-飛石步道', 42, 'Continuous', 18),
    ('20-鋪面-標線', 2, 'Continuous', 18),
    ('30-植栽-範圍線', 94, 'Continuous', 18),
    ('30-植栽-灌木', 94, 'Continuous', 0),
    ('30-植栽-地被', 112, 'Continuous', 0),
    ('30-植栽-草坪', 82, 'Continuous', 0),
    ('30-植栽-標註', 94, 'Continuous', 13),
    ('40-構造-花台矮牆', 30, 'Continuous', 50),
    ('40-構造-緣石', 8, 'Continuous', 25),
    ('50-設施-菱形網', 4, 'Continuous', 35),
    ('50-設施-路燈', 2, 'Continuous', 25),
    ('50-設施-球場照明', 6, 'Continuous', 25),
    ('50-設施-監視器', 5, 'Continuous', 25),
    ('60-排水-集水井', 4, 'Continuous', 25),
    ('60-排水-截水溝', 4, 'Continuous', 25),
    ('60-排水-雨水管線', 4, 'DASHED2', 25),
    ('60-排水-洩水方向', 4, 'Continuous', 18),
    ('80-標註-尺寸', 3, 'Continuous', 13),
    ('80-標註-文字', 7, 'Continuous', 13),
    ('90-圖框', 7, 'Continuous', 50),
    ('90-圖例', 7, 'Continuous', 13),
    ('90-表格', 7, 'Continuous', 13),
    ('90-指北比例尺', 7, 'Continuous', 25),
]
STYLE = '標楷體'


class Pen:
    def __init__(self):
        self.doc = ezdxf.new('R2018', setup=True)
        self.doc.header['$INSUNITS'] = 5
        self.doc.header['$MEASUREMENT'] = 1
        self.doc.header['$LTSCALE'] = 30
        self.doc.styles.new(STYLE, dxfattribs={'font': 'kaiu.ttf'})
        for n, c, lt, lw in LAYERS:
            self.doc.layers.add(n, color=c, linetype=lt, lineweight=lw)
        ds = self.doc.dimstyles.new('標註-1比300')
        ds.dxf.dimtxsty = STYLE
        ds.dxf.dimtxt = 60
        ds.dxf.dimasz = 40
        ds.dxf.dimexo = 20
        ds.dxf.dimexe = 20
        ds.dxf.dimgap = 15
        ds.dxf.dimdec = 0
        ds.set_arrows(blk='ARCHTICK')
        ds.dxf.dimtad = 1
        ds.dxf.dimtih = 0
        ds.dxf.dimtoh = 0
        ds.dxf.dimclrt = 3
        self.m = self.doc.modelspace()

    # 基本圖元（輸入局部座標）
    def pl(self, pts, layer, closed=False, **kw):
        return self.m.add_lwpolyline([W(*p) for p in pts], close=closed, dxfattribs={'layer': layer, **kw})

    def line(self, a, b, layer, **kw):
        return self.m.add_line(W(*a), W(*b), dxfattribs={'layer': layer, **kw})

    def circle(self, c, r, layer, **kw):
        return self.m.add_circle(W(*c), r, dxfattribs={'layer': layer, **kw})

    def text(self, s, p, h=60, layer='80-標註-文字', align='MIDDLE_CENTER', rot=0, **kw):
        t = self.m.add_text(s, height=h, rotation=rot, dxfattribs={'layer': layer, 'style': STYLE, **kw})
        t.set_placement(W(*p), align=TextEntityAlignment[align])
        return t

    def wtext(self, s, xy, h=60, layer='80-標註-文字', align='MIDDLE_LEFT', **kw):
        t = self.m.add_text(s, height=h, dxfattribs={'layer': layer, 'style': STYLE, **kw})
        t.set_placement(xy, align=TextEntityAlignment[align])
        return t

    def geom_paths(self, g):
        polys = [g] if isinstance(g, Polygon) else [x for x in getattr(g, 'geoms', []) if isinstance(x, Polygon)]
        return [p for p in polys if p.area > 1]

    def hatch(self, g, layer, pattern='SOLID', scale=10, color=None, angle=0, outline=None):
        for p in self.geom_paths(g):
            h = self.m.add_hatch(color=color if color is not None else 256, dxfattribs={'layer': layer})
            if pattern == 'SOLID':
                h.set_solid_fill(color=color if color is not None else 256)
            else:
                h.set_pattern_fill(pattern, scale=scale, angle=angle, color=color if color is not None else 256)
            h.paths.add_polyline_path([W(*c) for c in list(p.exterior.coords)[:-1]], is_closed=True, flags=1)
            for r in p.interiors:
                h.paths.add_polyline_path([W(*c) for c in list(r.coords)[:-1]], is_closed=True, flags=16)
            if outline:
                self.pl(list(p.exterior.coords)[:-1], outline, closed=True)
                for r in p.interiors:
                    self.pl(list(r.coords)[:-1], outline, closed=True)

    def outline(self, g, layer):
        for p in self.geom_paths(g):
            self.pl(list(p.exterior.coords)[:-1], layer, closed=True)
            for r in p.interiors:
                self.pl(list(r.coords)[:-1], layer, closed=True)

    def dim(self, a, b, off, horizontal=True, text='<>'):
        """a,b 局部座標；horizontal=True 量 u 向；off 為尺寸線偏移（局部 v 或 u）"""
        if horizontal:
            base = W((a[0] + b[0]) / 2, off)
            d = self.m.add_linear_dim(base=base, p1=W(*a), p2=W(*b), angle=0, dimstyle='標註-1比300',
                                      text=text, dxfattribs={'layer': '80-標註-尺寸'})
        else:
            base = W(off, (a[1] + b[1]) / 2)
            d = self.m.add_linear_dim(base=base, p1=W(*a), p2=W(*b), angle=90, dimstyle='標註-1比300',
                                      text=text, dxfattribs={'layer': '80-標註-尺寸'})
        d.render()

    def arrow(self, a, b, layer='10-車道-行車方向', size=90):
        """行車方向箭頭 a→b（局部）"""
        ax, ay = W(*a); bx, by = W(*b)
        ang = math.atan2(by - ay, bx - ax)
        self.m.add_line((ax, ay), (bx, by), dxfattribs={'layer': layer})
        l, w = size * 1.6, size * 0.6
        p1 = (bx - l * math.cos(ang) + w * math.sin(ang), by - l * math.sin(ang) - w * math.cos(ang))
        p2 = (bx - l * math.cos(ang) - w * math.sin(ang), by - l * math.sin(ang) + w * math.cos(ang))
        h = self.m.add_hatch(color=1, dxfattribs={'layer': layer})
        h.paths.add_polyline_path([(bx, by), p1, p2], is_closed=True)


# ------------------------------------------------------------ 符號
def lamp(pen, c):            # 路燈 H6m LED，配重式免開挖基座
    pen.circle(c, 45, '50-設施-路燈'); pen.circle(c, 15, '50-設施-路燈')
    pen.line((c[0] - 60, c[1]), (c[0] + 60, c[1]), '50-設施-路燈'); pen.line((c[0], c[1] - 60), (c[0], c[1] + 60), '50-設施-路燈')

def court_light(pen, c):     # 球場照明 H10m
    pen.pl([(c[0] - 40, c[1] - 40), (c[0] + 40, c[1] - 40), (c[0] + 40, c[1] + 40), (c[0] - 40, c[1] + 40)], '50-設施-球場照明', closed=True)
    pen.line((c[0], c[1]), (c[0], c[1] - 140), '50-設施-球場照明')
    pen.pl([(c[0] - 70, c[1] - 140), (c[0] + 70, c[1] - 140)], '50-設施-球場照明')

def cctv(pen, c, ang=0):     # 監視器（掛燈桿或獨立桿）
    a = math.radians(ang)
    pts = [(0, -35), (70, -20), (70, 20), (0, 35)]
    pts = [(c[0] + x * math.cos(a) - y * math.sin(a), c[1] + x * math.sin(a) + y * math.cos(a)) for x, y in pts]
    pen.pl(pts, '50-設施-監視器', closed=True)
    pen.circle(c, 18, '50-設施-監視器')

def basin(pen, c):           # 集水井 60×60
    pen.pl([(c[0] - 40, c[1] - 40), (c[0] + 40, c[1] - 40), (c[0] + 40, c[1] + 40), (c[0] - 40, c[1] + 40)], '60-排水-集水井', closed=True)
    pen.line((c[0] - 40, c[1] - 40), (c[0] + 40, c[1] + 40), '60-排水-集水井')
    pen.line((c[0] - 40, c[1] + 40), (c[0] + 40, c[1] - 40), '60-排水-集水井')

def fence(pen, pts, gates=()):   # 菱形網：每 250 cm 一柱
    pen.pl(pts, '50-設施-菱形網')
    ls = LineString(pts)
    n = int(ls.length // 250)
    for i in range(n + 1):
        p = ls.interpolate(i * ls.length / max(n, 1))
        pen.circle((p.x, p.y), 10, '50-設施-菱形網')
    for g in gates:
        pen.text('門', g, h=45, layer='50-設施-菱形網')

def fall(pen, a, b):         # 洩水方向
    pen.arrow(a, b, layer='60-排水-洩水方向', size=35)


# ------------------------------------------------------------ 停車格
class Stalls:
    def __init__(self, pen):
        self.pen = pen
        self.n = 0
        self.ada = 0
        self.polys = []
        self.marks = []     # (u,v) 編號位置

    def row90(self, u0, u1, v_front, depth, facing, width=250, island_every=0, island_w=250, reserve=()):
        """垂直停車一列；facing='S'：車頭朝南（車道在北，前緣 v_front）；'N'：車道在南（前緣 v_front）
        回傳島區（中島）矩形列表"""
        islands = []
        u = u0
        k = 0
        while u + width <= u1 + 0.1:
            if island_every and k and k % island_every == 0:
                if u + island_w + width > u1 + 0.1:
                    break
                islands.append((u, u + island_w))
                u += island_w
            self._stall(u, u + width, v_front, depth, facing)
            u += width
            k += 1
        return islands

    def _stall(self, ua, ub, v_front, depth, facing, ada=False):
        pen = self.pen
        if facing == 'S':
            va, vb = v_front, v_front + depth
            stop = vb - 60
        else:
            va, vb = v_front - depth, v_front
            stop = va + 60
        lay = '11-停車-無障礙車位' if ada else '11-停車-一般車位'
        pen.pl([(ua, va), (ub, va), (ub, vb), (ua, vb)], lay, closed=True)
        pen.line((ua + 40, stop), (ub - 40, stop), '11-停車-車擋')
        self.polys.append(box(ua, va, ub, vb))
        if ada:
            self.ada += 1
            # 下車區 150（斜線）＋車位 200
            aisle = box(ub - 150, va, ub, vb)
            pen.hatch(aisle, '11-停車-無障礙車位', 'ANSI31', 8, color=5)
            pen.text(f'無{self.ada}', ((ua + ub - 150) / 2, (va + vb) / 2 - 60), h=55, layer='11-停車-車位編號', color=5)
            pen.text('無障礙', ((ua + ub - 150) / 2, (va + vb) / 2 + 60), h=45, layer='11-停車-無障礙車位')
        else:
            self.n += 1
            pen.text(str(self.n), ((ua + ub) / 2, (va + vb) / 2), h=55, layer='11-停車-車位編號')

    def ada_row(self, u0, v_front, facing, count=3, depth=600):
        for i in range(count):
            self._stall(u0 + 350 * i, u0 + 350 * (i + 1), v_front, depth, facing, ada=True)
        return u0 + 350 * count

    def ada_par(self, u0, v_curb, count=3, length=600, depth=350):
        """平行式無障礙車位（車道南側）：長 600、深 350，路緣側 150 為下車區"""
        pen = self.pen
        u = u0
        for i in range(count):
            va, vb = v_curb, v_curb + depth
            pen.pl([(u, va), (u + length, va), (u + length, vb), (u, vb)], '11-停車-無障礙車位', closed=True)
            pen.hatch(box(u, vb - 150, u + length, vb), '11-停車-無障礙車位', 'ANSI31', 8, color=5)
            self.polys.append(box(u, va, u + length, vb))
            self.ada += 1
            pen.text(f'無{self.ada}', (u + length / 2, va + 100), h=55, layer='11-停車-車位編號', color=5)
            u += length
        return u

    def row_par(self, u0, u1, v_curb, side, length=600, group=3, bump=200, depth=250):
        """平行停車一列；side='N'：停車帶在車道北側（v_curb＝路緣，車位 v_curb~v_curb+250）
        回傳凸緣（植栽）矩形"""
        pen = self.pen
        va, vb = (v_curb, v_curb + depth)
        bumps = []
        u = u0
        k = 0
        while u + length <= u1 + 0.1:
            if group and k and k % group == 0:
                if u + bump + length > u1 + 0.1:
                    break
                bumps.append((u, u + bump))
                u += bump
            pen.pl([(u, va), (u + length, va), (u + length, vb), (u, vb)], '11-停車-一般車位', closed=True)
            self.polys.append(box(u, va, u + length, vb))
            self.n += 1
            pen.text(str(self.n), (u + length / 2, (va + vb) / 2), h=55, layer='11-停車-車位編號')
            u += length
            k += 1
        return bumps, u


# ------------------------------------------------------------ 植栽分區
class Planting:
    def __init__(self, pen):
        self.pen = pen
        self.zones = []      # (code, geom)

    def add(self, code, geom, label=True, lpos=None, h=45):
        geom = geom.intersection(SITE)
        if geom.is_empty or geom.area < 5000:      # < 0.5 m² 不計
            return
        self.zones.append((code, geom))
        name, sci, spec, dens, col, pat, sc, sun = SPEC[code]
        lay = {'S': '30-植栽-灌木', 'G': '30-植栽-地被', 'L': '30-植栽-草坪'}[code[0]]
        self.pen.hatch(geom, lay, pat, sc, color=col, outline='30-植栽-範圍線')
        if label:
            for p in self.pen.geom_paths(geom):
                if p.area < 30000 and code[0] != 'L':
                    continue
                a = p.area / 1e4
                q = lpos if (lpos and p.contains(Point(lpos))) else p.representative_point().coords[0]
                n = '' if dens == 0 else f' {math.ceil(a * dens)}株'
                self.pen.text(f'{code} {name} {a:.1f}m²{n}', q, h=h, layer='30-植栽-標註')

    def table(self):
        agg = {}
        for c, g in self.zones:
            agg[c] = agg.get(c, 0) + g.area / 1e4
        rows = []
        for c in SPEC:
            if c in agg:
                name, sci, spec, dens, *_r, sun = SPEC[c]
                a = agg[c]
                rows.append((c, name, sci, spec, sun, f'{a:.1f}', '—' if dens == 0 else f'{dens}', '以m²計' if dens == 0 else f'{math.ceil(a * dens)}'))
        return rows


# ------------------------------------------------------------ 共用：底圖、範圍、柏科、汙水設施、圖框


def draw_context(pen):
    """參考底圖：設計.dxf 範圍外之既有線條（灰）"""
    xmin, xmax, ymin, ymax = 247300, 265500, -195300, -186500
    win = box(xmin, ymin, xmax, ymax)
    site_w = Polygon(SITE_W).buffer(-40)
    skip = {'AD', '植栽', '家具', 'A-無障礙車格', '0.15', '60-設施-菱形網', '水溝', 'HATCH', '計劃道路',
            'SYM', 'A_GRID', 'AREA', 'A_AREA', '93130', '93796', 'TOIL', 'W-五金'}
    for e in smsp.query('LINE LWPOLYLINE ARC CIRCLE'):
        if e.dxf.layer in skip:
            continue
        t = e.dxftype()
        try:
            if t == 'LINE':
                pts = [tuple(e.dxf.start)[:2], tuple(e.dxf.end)[:2]]
            elif t == 'LWPOLYLINE':
                pts = [(p[0], p[1]) for p in e.get_points()]
            else:
                c = e.dxf.center
                pts = [(c.x - e.dxf.radius, c.y - e.dxf.radius), (c.x + e.dxf.radius, c.y + e.dxf.radius)]
        except Exception:
            continue
        if len(pts) < 2:
            continue
        g = LineString(pts) if len(pts) > 1 else Point(pts[0])
        if not win.contains(g) or g.intersects(site_w):
            continue
        a = {'layer': '01-現況-參考底圖', 'color': 256}
        if t == 'LINE':
            pen.m.add_line(pts[0], pts[1], dxfattribs=a)
        elif t == 'LWPOLYLINE':
            pen.m.add_lwpolyline(pts, close=e.closed, dxfattribs=a)
        elif t == 'CIRCLE':
            pen.m.add_circle(e.dxf.center, e.dxf.radius, dxfattribs=a)
        else:
            pen.m.add_arc(e.dxf.center, e.dxf.radius, e.dxf.start_angle, e.dxf.end_angle, dxfattribs=a)
    pen.text('既有球場（範圍外）', (8900, -1500), h=80, layer='01-現況-參考底圖')
    pen.text('校內道路（西側唯一出入口）', (-1500, 1000), h=70, layer='01-現況-參考底圖', rot=90)
    pen.text('既有溝渠（不得直排）', (12900, 2350), h=60, layer='01-現況-參考底圖', rot=-25)


def draw_base(pen, title, sub):
    draw_context(pen)
    # 範圍線
    pen.pl([L(*p) for p in SITE_W], '00-範圍-基地範圍線', closed=True)
    # 拆除物（東北區 1B、1R 等）
    for e in smsp.query('LWPOLYLINE[layer=="93110"]'):
        pts = [L(p[0], p[1]) for p in e.get_points()]
        if all(11800 < u < 15500 and -3500 < v < 2300 for u, v in pts):
            pen.pl(pts, '02-拆除-既有構造物', closed=True)
            c = Polygon(pts).centroid
            pen.text('拆除', (c.x, c.y), h=45, layer='02-拆除-既有構造物')
    for e in smsp.query('LWPOLYLINE[layer=="93130"]'):
        pts = [L(p[0], p[1]) for p in e.get_points()]
        if all(11800 < u < 12400 and 0 < v < 800 for u, v in pts):
            pen.pl(pts, '02-拆除-既有構造物')
    # 汙水設施
    for f in FAC:
        pen.outline(f, '01-現況-汙水設施保留')
    pen.hatch(FAC_U, '01-現況-汙水設施保留', 'ANSI31', 20, color=6)
    pen.text('既有汙水處理設施（保留）', ((fb[0] + fb[2]) / 2, fb[1] - 330), h=60, layer='01-現況-汙水設施保留')
    pen.text('現作落葉堆肥區使用', ((fb[0] + fb[2]) / 2, fb[1] - 250), h=50, layer='01-現況-汙水設施保留')
    pen.outline(FAC_ENV, '01-現況-設施維修淨空')
    e = FAC_ENV.bounds
    fence(pen, [(e[0], e[1]), (e[2], e[1]), (e[2], e[3]), (e[0], e[3]), (e[0], e[1])],
          gates=[((e[0] + e[2]) / 2, e[3] + 60)])
    pen.text('菱形網 H1.8（維修淨空 1.5m 外緣）', (e[2] + 80, e[1] - 80), h=45, align='MIDDLE_LEFT', layer='50-設施-菱形網')
    pen.dim((e[0], fb[3]), (e[0], e[3]), e[0] - 120, horizontal=False)
    # 柏科＋保護範圍
    for i, t in enumerate(TREES_ALL):
        pen.circle(t, 150, '01-現況-保留柏科'); pen.circle(t, 25, '01-現況-保留柏科')
        pen.circle(t, TPZ_R, '01-現況-樹木保護範圍')
        pen.text(f'柏{i + 1}', (t[0], t[1] - 60), h=40, layer='01-現況-保留柏科')
    pen.text('柏8 依實測補繪（設計.dxf 未繪，待確認）', (TREE8[0] + 700, TREE8[1] + 120), h=40, layer='01-現況-保留柏科')
    # 圖框
    frame(pen, title, sub)


# 圖框 A2 1:300 → 17820 × 12600 cm
FX0, FY1 = X0 - 302 - 1500, Y0 + 3371 + 2100
FX1, FY0 = FX0 + 17820, FY1 - 12600


def frame(pen, title, sub):
    m = pen.m
    a = {'layer': '90-圖框'}
    m.add_lwpolyline([(FX0, FY0), (FX1, FY0), (FX1, FY1), (FX0, FY1)], close=True, dxfattribs=a)
    m.add_lwpolyline([(FX0 + 150, FY0 + 150), (FX1 - 150, FY0 + 150), (FX1 - 150, FY1 - 150), (FX0 + 150, FY1 - 150)], close=True, dxfattribs=a)
    pen.wtext(title, (FX0 + 400, FY1 - 500), h=280, layer='90-圖框')
    pen.wtext(sub, (FX0 + 400, FY1 - 880), h=110, layer='90-圖框')
    # 指北
    cx, cy = FX1 - 1100, FY1 - 900
    m.add_circle((cx, cy), 350, dxfattribs={'layer': '90-指北比例尺'})
    h = m.add_hatch(color=7, dxfattribs={'layer': '90-指北比例尺'})
    h.paths.add_polyline_path([(cx, cy + 330), (cx - 130, cy - 230), (cx, cy - 120)], is_closed=True)
    m.add_lwpolyline([(cx, cy + 330), (cx + 130, cy - 230), (cx, cy - 120)], close=True, dxfattribs={'layer': '90-指北比例尺'})
    pen.wtext('N', (cx, cy + 480), h=160, align='MIDDLE_CENTER', layer='90-指北比例尺')
    pen.wtext('指北依設計.dxf 座標（+Y＝北），待以地籍／實測確認', (cx, cy - 480), h=50, align='MIDDLE_CENTER', layer='90-指北比例尺')
    # 比例尺 0-5-10-20 m
    sx, sy = FX1 - 4300, FY1 - 1150
    for i, (a0, a1) in enumerate([(0, 500), (500, 1000), (1000, 2000)]):
        hh = m.add_hatch(color=7 if i % 2 == 0 else 254, dxfattribs={'layer': '90-指北比例尺'})
        hh.paths.add_polyline_path([(sx + a0, sy), (sx + a1, sy), (sx + a1, sy + 60), (sx + a0, sy + 60)], is_closed=True)
        m.add_lwpolyline([(sx + a0, sy), (sx + a1, sy), (sx + a1, sy + 60), (sx + a0, sy + 60)], close=True, dxfattribs={'layer': '90-指北比例尺'})
    for d, s in [(0, '0'), (500, '5'), (1000, '10'), (2000, '20 m')]:
        pen.wtext(s, (sx + d, sy + 150), h=60, align='MIDDLE_CENTER', layer='90-指北比例尺')
    pen.wtext('比例尺 1:300（A2）｜單位 cm｜1:1 繪製', (sx, sy - 120), h=55, layer='90-指北比例尺')


def table(pen, x, y, title, header, rows, widths, h=55, rowh=110):
    m = pen.m
    a = {'layer': '90-表格'}
    pen.wtext(title, (x, y + 90), h=80, layer='90-表格')
    tw = sum(widths)
    allrows = [header] + rows
    for i, r in enumerate(allrows):
        yy = y - i * rowh
        m.add_line((x, yy), (x + tw, yy), dxfattribs=a)
        xx = x
        for w, c in zip(widths, r):
            pen.wtext(str(c), (xx + 25, yy - rowh / 2), h=h, layer='90-表格')
            xx += w
    yb = y - len(allrows) * rowh
    m.add_line((x, yb), (x + tw, yb), dxfattribs=a)
    xx = x
    for w in widths + [0]:
        m.add_line((xx, y), (xx, yb), dxfattribs=a)
        xx += w
    return yb


def legend(pen, x, y):
    items = [
        ('hatch', '20-鋪面-瀝青混凝土', ('SOLID', 1, 253), '車道（瀝青混凝土，縱坡西→東 ≥0.5%）'),
        ('hatch', '20-鋪面-透水鋪面', ('ANSI37', 12, 33), '透水鋪面（柏科保護範圍內）'),
        ('hatch', '20-鋪面-植草磚', ('NET', 16, 62), '停車格（植草磚／透水磚）'),
        ('hatch', '20-鋪面-碎石步道', ('GRAVEL', 8, 42), '碎石步道 W180'),
        ('hatch', '20-鋪面-飛石步道', ('ANSI31', 20, 42), '飛石步道 W180（飛石 60×40，免開挖）'),
        ('hatch', '30-植栽-灌木', ('GRASS', 6, 94), '灌木（全日照種）'),
        ('hatch', '30-植栽-地被', ('DOTS', 14, 112), '地被'),
        ('hatch', '30-植栽-草坪', ('GRASS', 10, 82), '草坪（臺北草）'),
        ('line', '40-構造-花台矮牆', None, '花台矮牆（RC H45 W20，固定構造，基礎在保護範圍外）'),
        ('line', '50-設施-菱形網', None, '菱形網（球場南側 H4.0／設施 H1.8）'),
        ('line', '00-範圍-基地範圍線', None, '基地範圍線（設計.dxf AD 圖層）'),
        ('line', '01-現況-樹木保護範圍', None, '柏科保護範圍 R200'),
        ('line', '10-車道-消防救災動線', None, '消防救災動線'),
        ('line', '60-排水-雨水管線', None, '雨水管線（接校區既有雨水系統）'),
        ('sym', lamp, None, '路燈 H6m（配重式基座）'),
        ('sym', court_light, None, '球場照明 H10m（RC 基礎）'),
        ('sym', cctv, None, '監視器 CCTV'),
        ('sym', basin, None, '集水井 60×60'),
    ]
    pen.wtext('圖例', (x, y + 90), h=80, layer='90-圖例')
    for i, (k, lay, st, txt) in enumerate(items):
        col, row = divmod(i, 9)
        xx, yy = x + col * 3100, y - row * 165 - 80
        if k == 'hatch':
            pat, sc, c = st
            h = pen.m.add_hatch(color=c, dxfattribs={'layer': lay})
            if pat == 'SOLID':
                h.set_solid_fill(color=c)
            else:
                h.set_pattern_fill(pat, scale=sc, color=c)
            h.paths.add_polyline_path([(xx, yy - 50), (xx + 300, yy - 50), (xx + 300, yy + 50), (xx, yy + 50)], is_closed=True)
            pen.m.add_lwpolyline([(xx, yy - 50), (xx + 300, yy - 50), (xx + 300, yy + 50), (xx, yy + 50)], close=True, dxfattribs={'layer': '90-圖例'})
        elif k == 'line':
            pen.m.add_line((xx, yy), (xx + 300, yy), dxfattribs={'layer': lay})
        else:
            u, v = L(xx + 150, yy)
            lay(pen, (u, v))
        pen.wtext(txt, (xx + 380, yy), h=55, layer='90-圖例')


def finish(pen, name, stalls, planting, stats, notes):
    """表格、圖例、說明"""
    y0 = Y0 - 2176 - 1100          # 基地南緣下方
    # 車位統計
    tot = stalls.n + stalls.ada
    assert tot <= 68, f'汽車位 {tot} 超過 68 格上限'
    rows = [('一般車位', stats.get('一般規格', '250×550'), stalls.n),
            ('無障礙車位', '350×600（含下車區150）', stalls.ada),
            ('合計', '上限 68 格', tot)]
    yb = table(pen, FX0 + 400, y0, '車位統計', ('類別', '尺寸 cm', '格數'), rows, [700, 1500, 450])
    rows2 = [(k, v) for k, v in stats.items() if k != '一般規格']
    table(pen, FX0 + 400, yb - 350, '配置數據', ('項目', '內容'), rows2, [900, 1750])
    # 植栽表
    pr = planting.table()
    x2 = FX0 + 3400
    yb2 = table(pen, x2, y0, '植栽表（僅灌木／地被／草坪，不新植喬木）',
                ('代號', '種類', '學名', '規格', '日照', '面積m²', '株/m²', '株數'), pr,
                [330, 900, 1350, 800, 1100, 450, 400, 450], h=48, rowh=100)
    pen.wtext('株數＝面積×密度，無條件進位；柏科樹下（G2）免開挖、手植。', (x2, yb2 - 90), h=48, layer='90-表格')
    # 圖例
    legend(pen, x2, yb2 - 400)
    # 說明
    xn = FX0 + 9750
    pen.wtext('設計說明', (xn, y0 + 90), h=80, layer='80-標註-文字')
    for i, s in enumerate(notes):
        pen.wtext(f'{i + 1}. {s}', (xn, y0 - 80 - i * 105), h=50, layer='80-標註-文字')
    au = pen.doc.audit()
    assert not au.has_errors and not au.has_fixes, [f.message for f in au.errors + au.fixes]
    pen.doc.saveas(os.path.join(OUT, name + '.dxf'))


# ------------------------------------------------------------ 共用：東北景觀區
def ne_area(pen, PL, path_geom, path_kind='碎石'):
    """東北擴大區：不停車、不進車；碎石／飛石步道＋草坪＋灌木"""
    zone = NE_ZONE.difference(FAC_ENV)
    path = path_geom.intersection(zone)
    lay = '20-鋪面-碎石步道' if path_kind == '碎石' else '20-鋪面-飛石步道'
    if path_kind == '碎石':
        pen.hatch(path, lay, 'GRAVEL', 8, color=42, outline=lay)
    else:
        pen.outline(path, lay)
        stones(pen, path)
    rest = zone.difference(path)
    # 設施四周 1.2m 灌木遮蔽帶（七里香綠籬），其餘草坪
    hedge = FAC_ENV.buffer(120, join_style=2).difference(FAC_ENV).intersection(rest)
    PL.add('S1', hedge, h=40)
    PL.add('L1', rest.difference(hedge))
    return path


def stones(pen, g):
    """飛石：沿路徑面每 70 cm 置石 60×40（免開挖，置於碎石／草坪面）"""
    for p in pen.geom_paths(g):
        mrr = p.minimum_rotated_rectangle
        xs, ys = p.bounds[0], p.bounds[1]
        x1, y1 = p.bounds[2], p.bounds[3]
        step = 75
        horiz = (x1 - xs) >= (y1 - ys)
        if horiz:
            u = xs + 40
            while u < x1 - 40:
                col = LineString([(u, ys - 10), (u, y1 + 10)]).intersection(p)
                if not col.is_empty:
                    c = col.centroid
                    s = box(c.x - 25, c.y - 60, c.x + 25, c.y + 60)
                    if p.contains(s):
                        pen.hatch(s, '20-鋪面-飛石步道', 'SOLID', color=8, outline='20-鋪面-飛石步道')
                u += step
        else:
            v = ys + 40
            while v < y1 - 40:
                row = LineString([(xs - 10, v), (x1 + 10, v)]).intersection(p)
                if not row.is_empty:
                    c = row.centroid
                    s = box(c.x - 60, c.y - 25, c.x + 60, c.y + 25)
                    if p.contains(s):
                        pen.hatch(s, '20-鋪面-飛石步道', 'SOLID', color=8, outline='20-鋪面-飛石步道')
                v += step


def wall(pen, pts):
    """花台矮牆 W20 雙線"""
    ls = LineString(pts)
    g = ls.buffer(10, cap_style=2, join_style=2)
    pen.hatch(g, '40-構造-花台矮牆', 'SOLID', color=30, outline='40-構造-花台矮牆')
    return g


def north_fence(pen, v=20, u0=6100):
    pts = [(u0, v), (UE, v)]
    fence(pen, pts, gates=[(7600, v - 70), (10200, v - 70)])
    pen.text('球場南側菱形網 H4.0（RC 獨立基礎）', ((u0 + UE) / 2 + 900, v - 110), h=45, layer='50-設施-菱形網')


def court_lights(pen, v=70):
    for u in (6800, 8300, 9800, 11250):
        court_light(pen, (u, v))


def storm_line(pen, pts):
    pen.pl(pts, '60-排水-雨水管線')
    for p in pts[:-1]:
        basin(pen, p)
    pen.circle(STORM, 50, '60-排水-集水井'); pen.circle(STORM, 30, '60-排水-集水井')
    pen.text('接校區既有雨水人孔（位置依設計.dxf，待確認）', (STORM[0] + 80, STORM[1] + 120), h=40, align='MIDDLE_LEFT', layer='60-排水-雨水管線')


# ============================================================ 方案甲
def plan_jia():
    pen = Pen(); S = Stalls(pen); PL = Planting(pen)
    title = '臺中高工停車場　方案甲｜東西一軸＋末端迴車'
    draw_base(pen, title, '雙向 6.0m 主軸貫穿東西、南北兩排 90° 垂直停車；柏科段改為庭園；車道末端兩側設禁停迴車格（小客車三點迴轉）｜繪製 2026.12')
    VB = 100                   # 北側設施帶
    VN0, VN1 = VB, VB + 550    # 北排
    VL0, VL1 = VN1, VN1 + 600  # 車道
    VS0, VS1 = VL1, VL1 + 550  # 南排
    US = 150                   # 停車起點（西側入口緩衝）
    UP = UE - 150              # 車道末端（東側留 1.5m 綠帶）
    WS0, WS1 = TZ_U0 - 150, TZ_U1 + 150     # 柏科庭園範圍（4464 ~ 8913）
    # 無障礙 3 格（北排西端，深 600 向北占設施帶 50）
    u = S.ada_row(US, VL0, 'N', 3)
    pen.text('無障礙車位鄰入口', (US + 525, VB - 120), h=45)
    isl_n = S.row90(u + 100, UP - 300, VL0, 550, 'N', island_every=10)
    # 南排（西段、東段）
    isl_s1 = S.row90(US, WS0 - 50, VL1, 550, 'S', island_every=8)
    isl_s2 = S.row90(WS1 + 50, UP - 300, VL1, 550, 'S', island_every=8)
    # 鋪面
    lane = box(-302, VL0, UP, VL1)
    plaza = unary_union([box(UP - 300, VB, UP, VL0), box(UP - 300, VL1, UP, VS1)])
    stalls_g = unary_union(S.polys)
    pen.hatch(lane.union(plaza).intersection(SITE), '20-鋪面-瀝青混凝土', 'SOLID', color=253, outline='10-車道-邊線')
    pen.hatch(stalls_g, '20-鋪面-植草磚', 'NET', 16, color=62)
    pen.hatch(plaza, '20-鋪面-標線', 'ANSI31', 40, color=2, outline='20-鋪面-標線')
    for vv in ((VB + VL0) / 2, (VL1 + VS1) / 2):
        pen.text('禁停', (UP - 150, vv - 60), h=45, color=2); pen.text('迴車', (UP - 150, vv + 60), h=45, color=2)
    pen.text('車道末端：兩側禁停迴車格 3.0×5.5m（小客車三點迴轉）', (UP - 2300, VS1 + 150), h=45)
    # 中心線、方向
    pen.line((-302, (VL0 + VL1) / 2), (UP, (VL0 + VL1) / 2), '10-車道-中心線')
    for uu in (1500, 4200, 7000, 9700):
        pen.arrow((uu, VL0 + 150), (uu + 600, VL0 + 150))
        pen.arrow((uu + 600, VL1 - 150), (uu, VL1 - 150))
    pen.text('入口／出口（雙向）', (-150, (VL0 + VL1) / 2), h=50, rot=90)
    # 消防動線
    pen.pl([(-302, (VL0 + VL1) / 2 + 60), (UP - 100, (VL0 + VL1) / 2 + 60)], '10-車道-消防救災動線')
    pen.text('消防救災動線：車道淨寬 6.0m；消防車不在場內迴轉，由西側入口進入、倒車退出', (5800, (VL0 + VL1) / 2 + 160), h=45, color=1)
    # 柏科庭園：花台（北牆＋東西牆，南側開口不設牆）
    wv = TPZ_N - 30                          # 1719
    sv = south_v(WS0)
    pw = [(WS0 + 150, 2150), (WS0 + 150, wv), (WS1 - 150, wv), (WS1 - 150, 2150)]
    wg = wall(pen, pw)
    planter = box(WS0 + 160, wv + 10, WS1 - 160, 2200).intersection(SITE)
    PL.add('G2', planter.difference(unary_union([Point(t).buffer(150) for t in TREES_ALL])), lpos=(6700, 2080))
    pen.text('連續式柏科花台（矮牆 H45 坐牆，南側不設牆）', (6700, wv - 70), h=45, layer='40-構造-花台矮牆')
    # 庭園步道（碎石 W180）：沿花台北側＋南側沿界步道
    pv0, pv1 = VS0 + 150, VS0 + 330            # 1400 ~ 1580（庭園段）
    gp = box(WS0 - 50, pv0, WS1 + 50, pv1)
    sp_v0 = 1870
    sp1 = box(-302, sp_v0, WS0 + 130, sp_v0 + 180)
    sp2 = box(WS1 - 130, sp_v0, UP, sp_v0 + 180)
    c1 = box(WS0 - 50, pv0, WS0 + 130, sp_v0 + 180)
    c2 = box(WS1 - 130, pv0, WS1 + 50, sp_v0 + 180)
    path = unary_union([gp, sp1, sp2, c1, c2]).intersection(SITE).difference(stalls_g).difference(wg)
    pen.hatch(path, '20-鋪面-碎石步道', 'GRAVEL', 8, color=42, outline='20-鋪面-碎石步道')
    pen.text('碎石步道 W180（庭園段）', (6700, (pv0 + pv1) / 2), h=45)
    pen.text('南側沿界碎石步道 W180 → 西側出入口', (2200, sp_v0 + 90), h=45)
    # 植栽
    garden = box(WS0 - 50, VL1 + 50, WS1 + 50, wv - 10).difference(path)
    PL.add('L1', garden, lpos=(5600, VL1 + 100))
    # 北側設施帶：西段七里香綠籬，球場段地被（燈、網）
    PL.add('S1', box(-302, 0, 6100, VB).difference(stalls_g), h=35, lpos=(3500, 50))
    PL.add('G1', box(6100, 0, UP, VB).difference(stalls_g), label=False)
    for a, b in isl_n + isl_s1:
        v0, v1 = ((VB, VL0) if (a, b) in isl_n else (VL1, VS1))
        PL.add('S2', box(a, v0, b, v1), label=False)
    # 南排背側灌木帶
    PL.add('S4', box(US - 200, VS1, WS0 - 50, sp_v0).difference(path), lpos=(2200, VS1 + 30), h=35)
    PL.add('S4', box(WS1 + 50, VS1, UP, sp_v0).difference(path), label=False)
    PL.add('S6', box(-302, VB, US, VL0), label=False)
    PL.add('S6', box(-302, VL1, US, sp_v0), label=False)
    PL.add('S3', SITE.intersection(box(-302, sp_v0 + 180, UP, 2300)).difference(path), label=False)
    # 東端廣場南側三角綠地
    PL.add('S1', CAR_ZONE.intersection(box(UP, VB, UE, 2300)).difference(path), label=False)
    # 東北景觀：直角環狀碎石步道
    e = FAC_ENV.bounds
    ring = box(e[0] - 300, e[1] - 300, e[2] + 300, e[3] + 300).difference(box(e[0] - 120, e[1] - 120, e[2] + 120, e[3] + 120))
    link = box(UE - 50, e[3] + 120, e[0] - 120, e[3] + 300)
    link2 = box(e[2] + 120, e[3] + 120, e[2] + 300, 1100)
    p_ne = ne_area(pen, PL, unary_union([ring, link, link2]))
    pen.text('東北區：不停車、不進車｜直角環狀碎石步道 W180＋草坪', (e[0] + 600, e[1] - 480), h=50)
    # 設施
    north_fence(pen); court_lights(pen)
    for uu in range(1400, UP, 2500):
        pass
    lamps = [((a + b) / 2, VB + 275) for a, b in isl_n] + [((a + b) / 2, VS1 - 275) for a, b in isl_s1] + \
            [(UP + 75, (VL0 + VL1) / 2), (WS0 + 900, pv1 + 60), (WS1 - 900, pv1 + 60), (13000, 650)]
    for c in lamps:
        lamp(pen, c)
    cctv(pen, (-150, VL0 - 40), 0); cctv(pen, (UP + 75, (VL0 + VL1) / 2), 180); cctv(pen, (6700, pv1 + 60), 90)
    cctv(pen, (e[0] - 200, e[3] + 200), 45)
    # 排水：車道橫坡向北 → 北側截水溝（球場段）→ 集水井 → 接既有雨水
    tv = VB - 30
    pen.pl([(4000, tv), (UE - 100, tv)], '60-排水-截水溝')
    storm_line(pen, [(5500, tv), (7600, tv), (9400, tv), (11300, tv), (STORM[0] - 0, STORM[1])])
    pen.text('北側 U 型截水溝＋集水井（鄰球場）', (8200, tv + 70), h=40, layer='60-排水-截水溝')
    for uu in (2000, 8000):
        fall(pen, (uu, VL1 - 100), (uu, VL0 + 120))
    fall(pen, (300, VL0 + 300), (1100, VL0 + 300))
    pen.text('西高東低：縱坡 0.5～1.0%', (1700, VL0 + 300), h=40, align='MIDDLE_LEFT', layer='60-排水-洩水方向')
    # 尺寸
    du = -700
    pen.dim((du + 300, 0), (du + 300, VN1), du, horizontal=False)
    pen.dim((du + 300, VL0), (du + 300, VL1), du, horizontal=False)
    pen.dim((du + 300, VS0), (du + 300, VS1), du, horizontal=False)
    pen.dim((-302, VL0), (-302, 2161), du - 350, horizontal=False)
    pen.dim((US, VS1), (US + 250, VS1), VS1 + 80)
    pen.dim((UP - 300, VS1), (UP, VS1), VS1 + 80)
    pen.dim((-302, VB), (UP, VB), -350)
    pen.dim((WS0 - 50, pv0), (WS0 - 50, pv1), WS0 - 250, horizontal=False)
    pen.dim(TREES_ALL[0], (TREES_ALL[0][0], TPZ_N), TREES_ALL[0][0] - 300, horizontal=False)
    pen.dim((e[2], e[3]), (e[2] + 300, e[3]), e[3] + 450)
    tot = S.n + S.ada
    stats = {'一般規格': '250×550', '配置形式': '單一東西主軸、雙排 90°', '車道': '雙向 6.0m（兼消防）',
             '迴車': '末端兩側禁停迴車格 3.0×5.5m',
             '碎石步道': f'{path.area / 1e4 + p_ne.area / 1e4:.0f} m²', '路燈／CCTV': f'{len(lamps)}／4',
             '球場照明': '4 座（H10m）'}
    notes = ['只能從西側一處出入口進出；雙向 6.0m 主軸直通東端。迴車只考慮小客車：車道末端南北各留一格禁停迴車格（3.0×5.5m），供三點迴轉；消防車不在場內迴轉，倒車退出。',
             '停車全部採 90° 垂直式，一般車位 250×550；無障礙車位 3 格（350×600）設在入口北側。',
             f'汽車位合計 {tot} 格（上限 68）。柏科段（{TZ_U0:.0f}～{TZ_U1:.0f}）南側不設車位，改為庭園。',
             '柏科 8 株保護範圍 R200 內不開挖；連續式花台的矮牆設在保護範圍外，坐牆高 45。',
             '草坪步道一律用碎石 W180；北側設施帶及中島只種全日照灌木和地被，不植喬木。',
             '排水：車道往北橫坡 2%，流進北側截水溝，經 4 處集水井後接校區既有雨水系統。',
             '球場南側設菱形網 H4.0，開 2 處門；球場照明 4 座，路燈和 CCTV 用配重式基座。',
             '東北區不停車、不進車；汙水設施留 1.5m 維修淨空，外圍設菱形網，步道繞行。',
             '基地屬水利用地，只設臨時性物件；花台矮牆依業主同意做固定構造。']
    finish(pen, '方案甲_東西一軸末端迴車', S, PL, stats, notes)
    return tot, S


# ============================================================ 方案乙
def plan_yi():
    pen = Pen(); S = Stalls(pen); PL = Planting(pen)
    title = '臺中高工停車場　方案乙｜南北分區・單向環道'
    draw_base(pen, title, '北區：90° 停車＋東行車道 6.0m｜中央：碎石步道分隔帶｜南區：西行車道 4.0m＋草坪＋柏科庭園（車位統一南北向 90°）；東端小客車迴轉區｜繪製 2026.12')
    VN0, VN1 = 10, 560         # 北排 90°
    VA0, VA1 = 560, 1160       # 北線（東行）6.0m
    VM0, VM1 = 1160, 1360      # 中央分隔帶（碎石步道 W180＋緣石）
    VB0, VB1 = 1360, 1760      # 南線（西行）4.0m
    VP0, VP1 = 1760, 2010      # 平行停車
    US = 200
    UL = UE - 150              # 迴轉區東緣
    UP = UL - 700              # 分隔帶東端（迴轉區西緣）
    WS0, WS1 = TZ_U0 - 150, TZ_U1 + 150
    # 無障礙 3 格（北排西端，深 600：往車道內 50，北線此段 5.5m）
    u = S.ada_row(US, VN0 + 600, 'N', 3, depth=590)
    isl = S.row90(u + 150, UL, VA0, 550, 'N', island_every=8)
    # 南側平行停車（西段、東段）
    b1, b2 = [], []            # 南側不設車位（車位方向統一）
    stalls_g = unary_union(S.polys)
    # 鋪面
    laneA = box(-302, VA0, UP, VA1)
    laneB = box(-302, VB0, UP, VB1)
    loop = unary_union([box(UP - 600, VA0, UL, VB1).buffer(-550, join_style=1).buffer(550, join_style=1), box(UP - 600, VA0, UP, VB1)])
    ac = unary_union([laneA, laneB.difference(box(WS0, 0, WS1, 3000)), loop]).intersection(SITE)
    perm = laneB.intersection(box(WS0, 0, WS1, 3000))
    pen.hatch(ac, '20-鋪面-瀝青混凝土', 'SOLID', color=253, outline='10-車道-邊線')
    pen.hatch(perm, '20-鋪面-透水鋪面', 'ANSI37', 12, color=33, outline='10-車道-邊線')
    pen.text('南線柏科段：透水鋪面（保護範圍邊緣，免開挖整平）', (6700, VB1 - 60), h=40)
    pen.hatch(stalls_g, '20-鋪面-植草磚', 'NET', 16, color=62)
    # 中央分隔帶：碎石步道 W180（兩側緣石 10）
    med = box(-302 + 600, VM0, UP, VM1)
    path_m = box(-302 + 600, VM0 + 10, UP - 300, VM1 - 10)
    pen.outline(med, '40-構造-緣石')
    # 南側沿界步道（平行停車外側）＋柏科段花台
    # 東端迴轉：中心線圓弧
    cu, cv = UP, ((VA0 + VA1) / 2 + (VB0 + VB1) / 2) / 2
    r = ((VB0 + VB1) / 2 - (VA0 + VA1) / 2) / 2
    pen.m.add_arc(W(cu, cv), r, 270 - 90, 270 + 90, dxfattribs={'layer': '10-車道-中心線'})
    pen.m.add_arc(W(cu, cv), r, -90, 90, dxfattribs={'layer': '10-車道-中心線'})
    pen.line((-302, (VA0 + VA1) / 2), (cu, (VA0 + VA1) / 2), '10-車道-中心線')
    pen.line((-302, (VB0 + VB1) / 2), (cu, (VB0 + VB1) / 2), '10-車道-中心線')
    for uu in (1200, 3800, 6400, 9000):
        pen.arrow((uu, (VA0 + VA1) / 2), (uu + 700, (VA0 + VA1) / 2))
        pen.arrow((uu + 700, (VB0 + VB1) / 2), (uu, (VB0 + VB1) / 2))
    pen.arrow((UP + 300, VA1 - 120), (UP + 420, VB0 + 120))
    pen.text('單向環道（順時針）', (UP - 1500, (VM0 + VM1) / 2), h=45)
    pen.text('進（東行）', (-150, (VA0 + VA1) / 2), h=45, rot=90)
    pen.text('出（西行）', (-150, (VB0 + VB1) / 2), h=45, rot=90)
    pen.text('東端小客車迴轉區 7.0×12.0m（禁停，外緣 R5.5）', (UP + 350, VB1 + 250), h=40)
    # 消防
    pen.pl([(-302, (VA0 + VA1) / 2 + 80), (UP, (VA0 + VA1) / 2 + 80)], '10-車道-消防救災動線')
    pen.text('消防救災：由北線 6.0m 進入，倒車退出（東端迴轉區只供小客車）', (4200, VA1 - 90), h=45, color=1)
    # 柏科段：分段花台（每兩株一座，花台間留飛石穿越口）
    wv = TPZ_N - 15
    sp = []
    walls = []
    trees = TREES_ALL
    groups = [trees[0:2], trees[2:4], trees[4:6], trees[6:8]]
    boxes = []
    for g in groups:
        a = min(t[0] for t in g) - 230
        b = max(t[0] for t in g) + 230
        boxes.append((a, b))
        walls.append(wall(pen, [(a, 2150), (a, wv), (b, wv), (b, 2150)]))
        PL.add('G2', box(a + 10, wv + 10, b - 10, 2200).difference(unary_union([Point(t).buffer(150) for t in g])), label=False)
    pen.text('分段柏科花台×4（矮牆 H45；花台間飛石穿越口）', (6700, 2280), h=45, layer='40-構造-花台矮牆')
    # 南側沿界飛石步道（柏科段花台之間及西段、東段）
    sw0 = VP1 + 0
    walk = []
    walk.append(box(-302, VP1, WS0, VP1 + 180 if VP1 + 180 < 2161 else 2150))
    walk.append(box(WS1, VP1, UP, VP1 + 150))
    for (a1, b1_), (a2, b2_) in zip(boxes[:-1], boxes[1:]):
        walk.append(box(b1_ + 10, VB1, a2 - 10, 2150))
    stone_g = unary_union(walk).intersection(SITE).difference(stalls_g)
    pen.outline(stone_g, '20-鋪面-飛石步道')
    stones(pen, stone_g)
    # 中央碎石步道
    pen.hatch(path_m, '20-鋪面-碎石步道', 'GRAVEL', 8, color=42, outline='20-鋪面-碎石步道')
    pen.text('中央碎石步道 W180（人行中軸，跨車道處設行人穿越線）', (2600, (VM0 + VM1) / 2), h=45)
    for uu in (2400, 4700, 8900):
        for v0, v1 in ((VA0, VA1), (VB0, VB1)):
            for k in range(5):
                pen.hatch(box(uu - 150 + k * 70, v0 + 20, uu - 120 + k * 70, v1 - 20), '20-鋪面-標線', 'SOLID', color=2)
    # 植栽
    PL.add('S1', box(-302, -30, US, VN1 + 50), label=False)
    for a, b in isl:
        PL.add('S2', box(a, VN0, b, VA0), label=False)
    for a, b in b1 + b2:
        PL.add('S3', box(a, VP0, b, VP1), label=False)
    PL.add('S4', box(-302, VM0, -302 + 600, VM1), label=False)
    PL.add('S4', box(UP - 300, VM0, UP, VM1), label=False)
    PL.add('S1', CAR_ZONE.intersection(box(UL, VA0, UE, VB1)).difference(loop), label=False)
    PL.add('S6', SITE.intersection(box(-302, VP1 + 180, WS0, 2300)), label=False)
    PL.add('S6', SITE.intersection(box(WS1, VP1 + 150, UP, 2300)).difference(stone_g), lpos=(9300, 2090), h=35)
    PL.add('L1', SITE.intersection(box(US + 100, VB1, WS0, VP1)).difference(stone_g), lpos=(2400, VB1 + 120), h=40)
    PL.add('L1', SITE.intersection(box(WS1, VB1, UP - 100, VP1)).difference(stone_g), lpos=(9800, VB1 + 120), h=40)
    PL.add('S2', box(-302, VB1, US + 100, VP1), label=False)
    PL.add('L1', CAR_ZONE.intersection(box(UP - 100, VB1, UE, 2400)).difference(loop).difference(stalls_g).difference(stone_g), lpos=(UP + 300, 2000))
    # 東北：西側直線飛石＋東側斜向碎石（沿範圍線）
    e = FAC_ENV.bounds
    ne_path = unary_union([
        box(UE - 50, VN0 + 100, e[2] + 300, VN0 + 280),
        box(e[0] - 300, e[1] - 300, e[0] - 120, VN0 + 280),
        box(e[0] - 300, e[1] - 300, e[2] + 300, e[1] - 120),
        box(e[2] + 120, e[1] - 300, e[2] + 300, VN0 + 280),
        LineString([(e[2] + 210, VN0 + 190), (13700, 1500)]).buffer(90, cap_style=2),
    ])
    p_ne = ne_area(pen, PL, ne_path)
    pen.text('東北區：不停車、不進車｜環設施碎石步道 W180＋草坪，東南接沿溝步道', (e[0] + 700, e[1] - 480), h=50)
    # 設施
    north_fence(pen, v=-5 + 15, u0=6100)
    court_lights(pen, v=60)
    lamps = [((a + b) / 2, VN0 + 260) for a, b in isl] + [(-302 + 450, VM0 + 100), (UP - 100, VM0 + 100), (UL + 75, (VA0 + VB1) / 2)] + \
            [(2000, VB1 + 80), (9600, VB1 + 80)] + [(13000, 700)]
    for c in lamps:
        lamp(pen, c)
    cctv(pen, (-302 + 450, VM0 + 100), 180); cctv(pen, (UP - 100, VM0 + 100), 0); cctv(pen, (6700, VM0 + 100), 90)
    cctv(pen, (e[0] - 200, e[3] + 200), 45)
    # 排水：北線向北洩水 → 北排前緣線型溝（球場段）→ 集水井
    tv = VA0 + 20
    pen.pl([(5600, tv), (UP, tv)], '60-排水-截水溝')
    storm_line(pen, [(6300, tv), (8000, tv), (9700, tv), (UP + 400, 900), STORM])
    pen.text('北線南側緣溝＋集水井（鄰球場）', (7200, tv + 70), h=40, layer='60-排水-截水溝')
    for uu in (3000, 8000):
        fall(pen, (uu, VB1 - 50), (uu, VB0 + 100))
    pen.text('南線、分隔帶向北洩水；中央碎石帶兼滲透', (2600, VB0 + 220), h=40, layer='60-排水-洩水方向')
    # 尺寸
    du = -700
    for a, b in ((VN0, VN1), (VA0, VA1), (VM0, VM1), (VB0, VB1), (VP0, VP1)):
        pen.dim((du + 300, a), (du + 300, b), du, horizontal=False)
    pen.dim((-302, 0), (-302, 2161), du - 350, horizontal=False)
    pen.dim((isl[0][1], VN0), (isl[0][1] + 250, VN0), VN0 - 120)
    pen.dim((UP, VB1), (UL, VB1), VB1 + 400)
    pen.dim((-302, VN0), (UL, VN0), -350)
    pen.dim(TREES_ALL[2], (TREES_ALL[2][0], TPZ_N), TREES_ALL[2][0] - 300, horizontal=False)
    tot = S.n + S.ada
    stats = {'一般規格': '90° 250×550', '配置形式': '南北分區、單向環道',
             '車道': '北線 6.0m 東行／南線 4.0m 西行', '迴車': '東端小客車迴轉區 7.0×12.0m',
             '碎石／飛石步道': f'{path_m.area / 1e4 + p_ne.area / 1e4:.0f}／{stone_g.area / 1e4:.0f} m²',
             '路燈／CCTV': f'{len(lamps)}／4', '球場照明': '4 座（H10m）'}
    notes = ['只能從西側一處出入口進出，入口分成進、出兩道：北線東行 6.0m，南線西行 4.0m，兩線在東端迴轉區相接成單向環道。',
             '北區：90° 垂直停車（250×550），每 8 格一個灌木中島並設燈；無障礙車位 3 格在入口北側。',
             '南區不設車位，全部車位統一為南北向 90°；西段、東段改為草坪＋飛石步道，南線 4.0m 只供行車。',
             f'汽車位合計 {tot} 格（上限 68）；東端迴轉區只供小客車（7.0×12.0m）。消防車由北線進入、倒車退出。',
             '中央分隔帶是碎石步道 W180（人行中軸），跨車道處設行人穿越線；南側沿界用飛石步道。',
             '柏科段做 4 座分段花台，矮牆設在 R200 保護範圍外；南線在這一段改用透水鋪面。',
             '排水：北線向北洩水，經球場段緣溝及集水井，接校區既有雨水系統；分隔帶兼滲透。',
             '球場南側設菱形網 H4.0 和 4 座球場照明；路燈和 CCTV 用配重式基座（屬臨時物件）。',
             '東北區不停車、不進車；設施留 1.5m 淨空並設菱形網，碎石步道繞行，東南側接沿溝步道。']
    finish(pen, '方案乙_南北分區單向環道', S, PL, stats, notes)
    return tot, S


# ============================================================ 方案丙
def plan_bing():
    pen = Pen(); S = Stalls(pen); PL = Planting(pen)
    title = '臺中高工停車場　方案丙｜平行停車綠帶街道'
    draw_base(pen, title, '雙向 5.5m 街道兩側平行停車＋灌木凸緣；南北兩條綠帶（草坪＋碎石步道）；柏科坐牆花台；東端圓形迴車｜繪製 2026.12')
    VG1 = 500                  # 北綠帶 0~500
    VPN0, VPN1 = 500, 750      # 北側平行
    VL0, VL1 = 750, 1300       # 街道 5.5m
    VPS0, VPS1 = 1300, 1550    # 南側平行
    US = 100
    CR = 625                   # 小客車迴車圓：直徑 12.5m，不設中島
    CU, CV = UE - 150 - CR, (VL0 + VL1) / 2
    UC0 = CU - CR - 100
    WS0, WS1 = TZ_U0 - 150, TZ_U1 + 150
    # 無障礙 3 格：南側西端口袋（垂直，深 600）
    u = S.ada_par(US + 200, VPS0, 3)
    ada_pocket = box(US + 200, VPS0, u, VPS0 + 350)
    # 北側平行（車位位於 VPN0~VPN1）
    bn, un = S.row_par(US + 200, UC0 - 200, VPN0, 'N', group=4, bump=250)
    bs1, _ = S.row_par(u + 250, WS0 - 100, VPS0, 'S', group=4, bump=250)
    bs2, _ = S.row_par(WS1 + 100, UC0 - 200, VPS0, 'S', group=4, bump=250)
    stalls_g = unary_union(S.polys)
    # 鋪面
    street = box(-302, VL0, UC0 + 200, VL1)
    circ = Point(CU, CV).buffer(CR, 64)
    ac = unary_union([street, circ]).intersection(SITE)
    pen.hatch(ac, '20-鋪面-瀝青混凝土', 'SOLID', color=253, outline='10-車道-邊線')
    pen.hatch(stalls_g, '20-鋪面-植草磚', 'NET', 16, color=62)
    pen.text('圓形迴車（直徑 12.5m，小客車用，不設中島）', (CU - 600, CV + CR + 120), h=45)
    # 方向
    pen.line((-302, CV), (UC0 + 100, CV), '10-車道-中心線')
    for uu in (1500, 4300, 7300):
        pen.arrow((uu, VL0 + 130), (uu + 650, VL0 + 130))
        pen.arrow((uu + 650, VL1 - 130), (uu, VL1 - 130))
    pen.m.add_arc(W(CU, CV), CR * 0.55, 0, 360, dxfattribs={'layer': '10-車道-中心線'})
    for ang in (60, 180, 300):
        a = math.radians(ang); r = CR * 0.55
        p = (CU + r * math.cos(a), CV + r * math.sin(a))
        q = (CU + r * math.cos(a + 0.35), CV + r * math.sin(a + 0.35))
        pen.arrow(p, q, size=70)
    pen.text('入口／出口（雙向）', (-150, CV), h=45, rot=90)
    pen.pl([(-302, CV + 50), (UC0 + 200, CV + 50)], '10-車道-消防救災動線')
    pen.text('消防救災：街道 5.5m 直達東端；消防車不在場內迴轉，倒車退出', (5500, CV + 150), h=45, color=1)
    # 北綠帶：碎石步道 W180（v 200~380），兩側草坪；菱形網、球場照明
    np = box(-302, 200, UC0 + 100, 380)
    # 南綠帶：碎石步道 W180（花台北側 坐牆）
    wv = TPZ_N - 5
    sp = box(-302, wv - 190, UE - 600, wv - 10)
    # 柏科坐牆花台：鋸齒（每株外凸）
    pts = [(WS0, 2150), (WS0, wv)]
    for t in TREES_ALL:
        pts += [(t[0] - 180, wv), (t[0] - 180, wv - 0)]
    pts += [(WS1, wv), (WS1, 2150)]
    wg = wall(pen, [(WS0, 2150), (WS0, wv), (WS1, wv), (WS1, 2150)])
    # 花台北側每株設 1 處坐凳凸出（W150 D40）
    for t in TREES_ALL:
        wall(pen, [(t[0] - 75, wv - 50), (t[0] + 75, wv - 50)])
    PL.add('G2', box(WS0 + 10, wv + 10, WS1 - 10, 2200).difference(unary_union([Point(t).buffer(150) for t in TREES_ALL])), lpos=(6700, 2080))
    pen.text('柏科坐牆花台（H45，每株前設坐凳）', (6700, wv + 90), h=40, layer='40-構造-花台矮牆')
    paths = unary_union([np, sp, box(UC0 - 300, 380, UC0 - 120, wv - 10)]).intersection(SITE).difference(stalls_g).difference(ada_pocket).difference(ac)
    pen.hatch(paths, '20-鋪面-碎石步道', 'GRAVEL', 8, color=42, outline='20-鋪面-碎石步道')
    pen.text('北綠帶碎石步道 W180', (3200, 290), h=45)
    pen.text('南綠帶碎石步道 W180（沿坐牆）', (3200, wv - 100), h=45)
    # 植栽
    for a, b in bn:
        PL.add('S3', box(a, VPN0, b, VPN1), label=False)
    for a, b in bs1 + bs2:
        PL.add('S3', box(a, VPS0, b, VPS1), label=False)
    PL.add('S1', box(-302, 0, 6100, 200).difference(paths), lpos=(3000, 100), h=35)
    PL.add('G1', box(6100, 0, UE, 200).difference(paths), label=False)
    PL.add('L1', box(-302, 380, UC0 + 100, VPN0).difference(paths).difference(ac), lpos=(5200, 440), h=40)
    PL.add('S4', box(-302, VPS1, WS0, wv - 190).difference(ada_pocket).difference(stalls_g), lpos=(2600, (VPS1 + wv - 190) / 2), h=35)
    PL.add('S4', box(WS1, VPS1, UC0 - 300, wv - 190).difference(stalls_g), label=False)
    PL.add('L1', box(WS0, VPS1, WS1, wv - 190), lpos=(6700, (VPS1 + wv - 190) / 2), h=40)
    PL.add('S6', SITE.intersection(box(-302, wv - 10, WS0, 2300)), label=False)
    PL.add('S6', SITE.intersection(box(WS1, wv - 10, UE, 2300)).difference(ac).difference(paths), label=False)
    PL.add('S5', CAR_ZONE.intersection(box(UC0 - 120, 380, UE, 2300)).difference(ac).difference(paths).difference(wg), label=False)
    PL.add('S2', box(-302, VPN0, US + 200, VPN1), label=False)
    PL.add('S2', box(-302, VPS0, US + 200, VPS1), label=False)
    PL.add('S2', box(un, VPN0, UC0 + 100, VPN1).difference(ac), label=False)
    # 東北：曲線碎石步道（環繞設施）
    e = FAC_ENV.bounds
    cx, cy = (e[0] + e[2]) / 2, (e[1] + e[3]) / 2
    rx, ry = (e[2] - e[0]) / 2 + 280, (e[3] - e[1]) / 2 + 280
    ell = [(cx + rx * math.cos(t / 40 * 2 * math.pi), cy + ry * math.sin(t / 40 * 2 * math.pi)) for t in range(41)]
    ring = LineString(ell).buffer(90)
    lead = LineString([(UE - 50, 290), (e[0] - 150, 290)]).buffer(90, cap_style=2)
    lead2 = LineString([(cx + rx * 0.7, cy + ry * 0.7), (13400, 1700)]).buffer(90)
    p_ne = ne_area(pen, PL, unary_union([ring, lead, lead2]))
    pen.text('東北區：不停車、不進車｜橢圓碎石環步道 W180＋草坪', (cx, e[1] - 480), h=50)
    # 設施
    north_fence(pen, v=20)
    court_lights(pen, v=120)
    lamps = [((a + b) / 2, VPN0 + 125) for a, b in bn] + [((a + b) / 2, VPS0 + 125) for a, b in (bs1 + bs2)] + [(CU, CV + CR + 60), (13000, 700)]
    for c in lamps:
        lamp(pen, c)
    cctv(pen, (-150, VPN0 + 100), 0); cctv(pen, (CU, CV - CR - 60), 270); cctv(pen, (6700, wv - 250), 90)
    cctv(pen, (e[0] - 200, e[3] + 200), 45)
    # 排水：街道向北洩水→北側平行停車帶前緣線型溝→北綠帶集水井（鄰球場）→接既有
    tv = 420
    storm_line(pen, [(4200, tv), (6400, tv), (8200, tv), (9800, tv), STORM])
    pen.pl([(1500, VL0), (UC0, VL0)], '60-排水-截水溝')
    pen.text('街道北緣線型溝→北綠帶集水井（鄰球場）', (7300, tv - 70), h=40, layer='60-排水-截水溝')
    for uu in (2500, 8500):
        fall(pen, (uu, VL1 - 80), (uu, VL0 + 100))
    pen.text('北綠帶草坪兼滲透', (9000, 290), h=40, layer='60-排水-洩水方向')
    # 尺寸
    du = -700
    for a, b in ((0, VG1), (VPN0, VPN1), (VL0, VL1), (VPS0, VPS1), (VPS1, wv)):
        pen.dim((du + 300, a), (du + 300, b), du, horizontal=False)
    pen.dim((-302, 0), (-302, 2161), du - 350, horizontal=False)
    pen.dim((US + 200, VPN0), (US + 800, VPN0), VPN0 - 120)
    pen.dim((CU - CR, CV), (CU + CR, CV), CV - CR - 150)
    pen.dim((-302, 200), (-302, 380), -500, horizontal=False)
    pen.dim(TREES_ALL[4], (TREES_ALL[4][0], TPZ_N), TREES_ALL[4][0] - 300, horizontal=False)
    tot = S.n + S.ada
    stats = {'一般規格': '平行 250×600', '配置形式': '兩側平行停車的綠帶街道', '車道': '雙向 5.5m（兼消防）',
             '迴車': '東端圓形迴車 直徑 12.5m（小客車）', '碎石步道': f'{paths.area / 1e4 + p_ne.area / 1e4:.0f} m²',
             '路燈／CCTV': f'{len(lamps)}／4', '球場照明': '4 座（H10m）'}
    notes = ['只能從西側一處出入口進出；雙向 5.5m 街道兩側平行停車（250×600），每 4 格一個灌木凸緣並設燈。',
             '無障礙車位 3 格同樣採平行式（600×350，路緣側 150 下車區），設在入口南側，全部車位統一東西向。',
             f'汽車位合計 {tot} 格（上限 68）。車位最少，但人車最舒適，路邊停車需駕駛熟練。',
             '東端圓形迴車直徑 12.5m，只供小客車，不設中島；消防車不在場內迴轉，倒車退出。',
             '北綠帶（5.0m）：草坪＋碎石步道 W180＋球場菱形網 H4.0；南綠帶：草坪＋沿坐牆碎石步道 W180。',
             '柏科坐牆花台做在 R200 保護範圍外，每株前設坐凳；花台內只手植地被（越橘葉蔓榕）。',
             '排水：街道向北洩水，經線型溝流到北綠帶集水井（鄰球場），接校區既有雨水系統。',
             '新植全用全日照、好維護的灌木、地被、草坪，不植喬木；遮蔭只靠既有柏科。',
             '東北區不停車、不進車；設施留 1.5m 淨空並設菱形網 H1.8，外圍是橢圓碎石環步道。']
    finish(pen, '方案丙_平行停車綠帶街道', S, PL, stats, notes)
    return tot, S


if __name__ == '__main__':
    for f in (plan_jia, plan_yi, plan_bing):
        tot, S = f()
        print(f.__name__, '一般', S.n, '無障礙', S.ada, '合計', tot)
