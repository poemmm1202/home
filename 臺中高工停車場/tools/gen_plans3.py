# -*- coding: utf-8 -*-
"""
第三輪：全新概念三案（造型、步道、排水、停車、植栽皆重新設計）
  方案G 波浪灣式：停車灣交錯＋波浪滲透植穴（分散式排水）
  方案H 斜向軸線式：三條斜向碎石步道切分停車列＋沿步道植生溝（斜向排水）
  方案I 圓形節點式：單排停車＋圓形灌木島／滲透圓穴＋東端圓環迴車（放射集水）
植栽只標註：範圍、代號、種類、面積、株數。
範圍線內既有建物（含東北區汙水處理設施、1B、1R）全部拆除，整區重新設計。
限制：僅 90° 垂直／平行停車；汽車位 ≤ 68；草坪步道限碎石／飛石 W180；柏科不動；僅灌木與地被。
用法：python3 gen_plans3.py <現況.dxf> <設計.dxf> <輸出資料夾>
"""
import sys, os, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen_plans as G
from gen_plans import P, UV, Pen, Stalls, TA, lamp, cctv, fence, court_lights, drain_pit, \
    vdim, hdim, chamfer_u, TREE_ZONE, TREE_UV, V_TPZ, TPZ_R

from shapely.geometry import Polygon, box, Point, LineString
from shapely.ops import unary_union

OUT = sys.argv[3]
SITE_UV = [UV(x, y) for x, y in G.SITE]
SITE_POLY = Polygon(SITE_UV).buffer(0)
U_MAX = max(u for u, v in SITE_UV if abs(v) < 30)        # 條狀基地北緣東端（範圍線轉北處）
# 既有汙水處理設施（現況實測，局部座標）
FAC_WALL = [(12186, -2245), (14051, -2204), (14001, -302), (12142, -326)]
FAC_BLDG = [[(14333, -746), (14351, -1301), (14917, -1266), (14767, -715)],
            [(14344, -2143), (14331, -2970), (14830, -2974), (14844, -2141)]]
V_FAC = -152          # 設施南側綠籬南緣

# ---------------------------------------------------------------- 植栽規格
#  代號: (名稱, 學名, 規格, 密度 株/m²(0=草坪以m²計), ACI 顏色, 填充樣式, 填充比例)
SPEC = {
    'S01': ('七里香', 'Murraya paniculata', 'H60–80 W40', 4, 94, 'GRASS', 6),
    'S02': ('矮仙丹', 'Ixora × ‘Dwarf’', 'H30–40 W25', 9, 30, 'GRASS', 5),
    'S03': ('鵝掌藤', 'Schefflera arboricola', 'H60–80 W40', 6, 92, 'GRASS', 6),
    'S04': ('細葉雪茄花', 'Cuphea hyssopifolia', 'H25–30 W20', 16, 212, 'GRASS', 4),
    'S05': ('春不老', 'Ardisia squamulosa', 'H60–80 W40', 4, 96, 'GRASS', 6),
    'S06': ('黃梔', 'Gardenia jasminoides', 'H50–60 W40', 4, 52, 'GRASS', 6),
    'S07': ('六月雪', 'Serissa japonica', 'H30 W20', 16, 72, 'GRASS', 4),
    'S08': ('平戶杜鵑', 'Rhododendron × pulchrum', 'H50–60 W40', 4, 222, 'GRASS', 6),
    'GC1': ('蔓花生', 'Arachis pintoi', '3吋盆', 25, 112, 'DOTS', 14),
    'GC2': ('越橘葉蔓榕', 'Ficus vaccinioides', '3吋盆', 16, 104, 'DOTS', 14),
    'L1': ('臺北草（草坪）', 'Zoysia matrella', '草毯', 0, 82, 'GRASS', 9),
    'L2': ('地毯草（草坪）', 'Axonopus compressus', '草毯', 0, 80, 'GRASS', 9),
    'L3': ('假儉草（草坪）', 'Eremochloa ophiuroides', '草毯', 0, 84, 'GRASS', 9),
    'R1': ('巴西鳶尾（雨水植穴）', 'Neomarica gracilis', '5吋盆', 9, 140, 'GRAVEL', 8),
    'R2': ('野薑花（植生溝）', 'Hedychium coronarium', '5吋盆', 6, 150, 'GRAVEL', 8),
    'R3': ('文殊蘭（雨水花園）', 'Crinum asiaticum', 'H60 1加侖', 4, 142, 'GRAVEL', 8),
}


def poly_area(pts):
    a = 0
    for i in range(len(pts)):
        x1, y1 = pts[i]; x2, y2 = pts[(i + 1) % len(pts)]
        a += x1 * y2 - x2 * y1
    return abs(a) / 2 / 1e4   # cm² → m²


def circle_pts(cu, cv, r, n=48):
    return [(cu + r * math.cos(2 * math.pi * i / n), cv + r * math.sin(2 * math.pi * i / n)) for i in range(n)]


class Planting:
    def __init__(self, pen):
        self.pen = pen
        self.area = {}
        self.doc = pen.doc

    def layer(self, code):
        name = f'31-植栽-{code}-{SPEC[code][0].split("（")[0]}'
        if name not in self.doc.layers:
            self.doc.layers.add(name, color=SPEC[code][4])
        return name

    def zone(self, poly_uv, code, label_uv=None, minus=0.0, label=True, h=42):
        name, sci, spec, dens, col, pat, sc = SPEC[code]
        lay = self.layer(code)
        pts = [P(u, v) for u, v in poly_uv]
        self.pen.hatch(pts, lay, pattern=pat, scale=sc, color=col)
        self.pen.pl(pts, lay, closed=True)
        a = max(poly_area(poly_uv) - minus, 0)
        self.area[code] = self.area.get(code, 0) + a
        if label:
            if label_uv is None:
                label_uv = (sum(u for u, v in poly_uv) / len(poly_uv), sum(v for u, v in poly_uv) / len(poly_uv))
            u, v = label_uv
            q = f'{a:.1f}m²' if dens == 0 else f'{a:.1f}m²／{math.ceil(a * dens)}株'
            self.pen.text(f'{code} {name.split("（")[0]}', P(u, v - 30), h=h, layer=lay)
            self.pen.text(q, P(u, v + 30), h=h * 0.9, layer=lay)
        return a

    def table(self, x, y):
        pen = self.pen
        cols = [(0, '代號'), (450, '種類'), (2050, '學名'), (4500, '規格'), (5650, '密度'), (6400, '面積'), (7350, '數量')]
        for dx, t in cols:
            pen.text(t, (x + dx, y), h=52, layer='90-圖例', align=TA.MIDDLE_LEFT)
        pen.line((x, y - 110), (x + 8200, y - 110), '90-圖例')
        tot_sh = 0
        for i, code in enumerate(sorted(self.area)):
            name, sci, spec, dens, *_ = SPEC[code]
            a = self.area[code]
            yy = y - 220 - i * 190
            n = '—' if dens == 0 else f'{math.ceil(a * dens)} 株'
            row = [code, name, sci, spec, '—' if dens == 0 else f'{dens}/m²', f'{a:.1f} m²', n]
            for (dx, _), t in zip(cols, row):
                pen.text(t, (x + dx, yy), h=46, layer='90-圖例', align=TA.MIDDLE_LEFT)
            if dens:
                tot_sh += a
        yy = y - 220 - len(self.area) * 190
        pen.line((x, yy + 90), (x + 8200, yy + 90), '90-圖例')
        lawn = sum(a for c, a in self.area.items() if SPEC[c][3] == 0)
        pen.text(f'灌木／地被／雨水植栽合計 {tot_sh:.1f} m²　草坪合計 {lawn:.1f} m²（不新植喬木）',
                 (x, yy - 20), h=46, layer='90-圖例', align=TA.MIDDLE_LEFT)


def gravel(pen, poly_uv, label_uv=None, label='碎石步道 W1.8（可替代飛石）'):
    pts = [P(u, v) for u, v in poly_uv]
    pen.hatch(pts, '40-鋪面-碎石步道', pattern='AR-SAND', scale=4, color=33)
    pen.pl(pts, '20-人行-步道', closed=True)
    if label_uv:
        pen.text(label, P(*label_uv), h=44, layer='20-人行-步道')
    return poly_area(poly_uv)


def band_path(center_uv, w=180):
    """中心線 → 等寬帶狀多邊形"""
    left, right = [], []
    n = len(center_uv)
    for i, (u, v) in enumerate(center_uv):
        ua, va = center_uv[max(i - 1, 0)]; ub, vb = center_uv[min(i + 1, n - 1)]
        L = math.hypot(ub - ua, vb - va) or 1
        nu, nv = -(vb - va) / L, (ub - ua) / L
        left.append((u + nu * w / 2, v + nv * w / 2)); right.append((u - nu * w / 2, v - nv * w / 2))
    return left + right[::-1]


def aisle(pen, u1, v1, u2, v2):
    pen.hatch_rect(u1, v1, u2, v2, '40-鋪面-透水瀝青', pattern='DOTS', scale=12, color=252)
    pen.line(P(u1, v1), P(u2, v1), '10-交通-車道邊線')
    pen.line(P(u1, v2), P(u2, v2), '10-交通-車道邊線')


def pavers(pen, u1, v1, u2, v2):
    pen.hatch_rect(u1, v1, u2, v2, '40-鋪面-植草磚', pattern='NET', scale=16, color=62)


def entrance(pen, v0, v1):
    pen.pl([P(5, v0), P(5, v1)], '10-交通-出入口')
    pen.text('主出入口（雙向 5.5m）', P(-700, v0 - 150), h=60, layer='10-交通-出入口')
    pen.flow_arrow(-600, v0 + 140, 'W', L=600); pen.flow_arrow(-600, v1 - 140, 'E', L=600)


def extra_layers(doc):
    for n, c, lt in [('50-排水-溢流連通管', 150, 'DASHED'), ('50-排水-植生溝', 150, 'CONTINUOUS')]:
        if n not in doc.layers:
            lay = doc.layers.add(n, color=c)
            if lt != 'CONTINUOUS':
                lay.dxf.linetype = lt


SITE_XY = Polygon(G.SITE).buffer(80)


def _inside_site(bb):
    from shapely.geometry import box as _b
    bx = _b(bb.extmin.x, bb.extmin.y, bb.extmax.x, bb.extmax.y)
    return SITE_XY.contains(bx) and not Polygon([P(*c) for c in FAC_ENV.exterior.coords]).buffer(30).contains(bx)


def base(tag):
    doc = G.new_doc(); pen = Pen(doc); S = Stalls(pen)
    extra_layers(doc)
    lay = doc.layers.add('02-拆除-既有構造物', color=9); lay.dxf.linetype = 'DASHED'
    G.inside_site_box = _inside_site
    G.draw_context(doc, demo_layer='02-拆除-既有構造物'); G.draw_common(pen, tag)
    demolition(pen)
    return doc, pen, S, Planting(pen)


def totals(S):
    c = S.count
    return c['一般'] + c['訪客'] + c['無障礙']


def zone_geom(PL, geom, code, label_uv=None, h=42, label=True):
    """以 shapely 幾何（可含孔洞、多塊）建立植栽範圍"""
    name, sci, spec, dens, col, pat, sc = SPEC[code]
    lay = PL.layer(code)
    polys = [geom] if geom.geom_type == 'Polygon' else [g for g in getattr(geom, 'geoms', []) if g.geom_type == 'Polygon']
    a = 0
    for g in polys:
        if g.area < 1e3:
            continue
        hh = PL.pen.m.add_hatch(color=col, dxfattribs={'layer': lay})
        hh.set_pattern_fill(pat, scale=sc, color=col)
        hh.paths.add_polyline_path([P(*c) for c in g.exterior.coords], is_closed=True, flags=1)
        PL.pen.pl([P(*c) for c in g.exterior.coords], lay, closed=True)
        for ring in g.interiors:
            hh.paths.add_polyline_path([P(*c) for c in ring.coords], is_closed=True, flags=16)
            PL.pen.pl([P(*c) for c in ring.coords], lay, closed=True)
        a += g.area / 1e4
    PL.area[code] = PL.area.get(code, 0) + a
    if label and a > 0:
        if label_uv is None:
            rp = geom.representative_point(); label_uv = (rp.x, rp.y)
        u, v = label_uv
        q = f'{a:.1f}m²' if dens == 0 else f'{a:.1f}m²／{math.ceil(a * dens)}株'
        PL.pen.text(f'{code} {name.split("（")[0]}', P(u, v - 30), h=h, layer=lay)
        PL.pen.text(q, P(u, v + 30), h=h * 0.9, layer=lay)
    return a


AU0, AU1 = 12750, 13300        # 東北區南北向車道（W5.5）
V_TH0, V_TH1 = -2900, -2350    # 北端 T 型迴車／東側次出入口


def geom_polys(g):
    return [g] if g.geom_type == 'Polygon' else [x for x in getattr(g, 'geoms', []) if x.geom_type == 'Polygon']


def geom_hatch(pen, g, layer, pattern, scale, color, outline=None):
    for q in geom_polys(g):
        if q.area < 1e3:
            continue
        hh = pen.m.add_hatch(color=color, dxfattribs={'layer': layer})
        hh.set_pattern_fill(pattern, scale=scale, color=color)
        hh.paths.add_polyline_path([P(*c) for c in q.exterior.coords], is_closed=True, flags=1)
        for ring in q.interiors:
            hh.paths.add_polyline_path([P(*c) for c in ring.coords], is_closed=True, flags=16)
        if outline:
            pen.pl([P(*c) for c in q.exterior.coords], outline, closed=True)


# 汙水處理設施（保留）：Z 槽體、圓形槽、T 機房（現況實測），外圍 1.0～1.5 m 維修淨空＋菱形網
FAC_ENV = Polygon([(12350, -2220), (14080, -2220), (14080, -220), (12350, -220)])
FAC_TXT = (13200, -1250)
LANE_C = [(12900, 1225), (13600, 650), (14345, -250), (14345, -2625)]   # 東北維修／消防車道中心線


def demolition(pen):
    """範圍內既有建物全部拆除（汙水處理設施本體除外）"""
    lay = '02-拆除-既有構造物'
    pen.text('東北區：圍牆、1B、1R 等既有建物全部拆除；汙水處理設施本體保留（管線遷改待確認）',
             P(13600, -3650), h=55, layer=lay)


def ne_common(pen, v_a0, v_a1, u_from, lane_c=None):
    """保留汙水處理設施（圍菱形網）＋條狀車道延伸 → 設施東側維修／消防車道 → 北端 T 型迴車接東側次出入口"""
    lay = '01-既有-保留設施'
    if lay not in pen.doc.layers:
        pen.doc.layers.add(lay, color=8)
    fac = [P(*c) for c in FAC_ENV.exterior.coords]
    pen.hatch(fac, lay, pattern='ANSI37', scale=40, color=9)
    pen.pl(fac, '60-設施-菱形網', closed=True)
    pen.text('既有汙水處理設施（保留）', P(FAC_TXT[0], FAC_TXT[1] - 60), h=70, layer=lay)
    pen.text('外圍菱形網 H1.8＋維修淨空 1.0～1.5m', P(FAC_TXT[0], FAC_TXT[1] + 60), h=45, layer=lay)
    pen.rect(12900, -2240, 13300, -2200, '60-設施-菱形網')
    pen.text('維修門 W4.0（面 T 型迴車）', P(13100, -2290), h=38, layer='60-設施-菱形網')
    lane = LineString(lane_c or LANE_C).buffer(225, cap_style=2, join_style=1)
    g = SITE_POLY.intersection(unary_union([box(u_from, v_a0, 13250, v_a1), lane,
                                            box(12450, V_TH0, 16000, V_TH1)])).difference(FAC_ENV)
    geom_hatch(pen, g, '40-鋪面-透水瀝青', 'DOTS', 12, 252, outline='10-交通-車道邊線')
    pen.arrow(P(14345 - 110, -700), P(14345 - 110, -1300), '10-交通-行車方向', head=100)
    pen.arrow(P(14345 + 110, -1700), P(14345 + 110, -1100), '10-交通-行車方向', head=100)
    pen.text('維修／消防車道 W4.5（雙向，會車於 T 型迴車區）', P(14345 + 60, -1400), h=40,
             layer='10-交通-行車方向', rot=90)
    pen.flow_arrow(14700, (V_TH0 + V_TH1) / 2 - 120, 'E', L=450)
    pen.flow_arrow(13200, (V_TH0 + V_TH1) / 2 + 120, 'W', L=450)
    ue = SITE_POLY.intersection(box(13300, V_TH0, 16000, V_TH1)).bounds[2]
    pen.line(P(ue - 40, V_TH0 + 20), P(ue - 70, V_TH1 - 20), '10-交通-出入口')
    pen.text('東側次出入口／消防救災進出（平時柵欄管制；能否開口待確認）', P(ue - 1500, V_TH0 - 120), h=42,
             layer='10-交通-出入口')
    pen.text('T 型迴車（東側不開口時供消防車迴轉）', P(13000, (V_TH0 + V_TH1) / 2), h=40, layer='10-交通-迴車區')
    vdim(pen, 12600, V_TH0 + 40, V_TH1, off=-150)
    return g


def ne_region(*exclude):
    """東北區可綠化範圍（條狀區以東，扣除車道、設施）"""
    g = SITE_POLY.intersection(box(U_MAX, -4000, 16000, 3000)).difference(FAC_ENV)
    for e in exclude:
        g = g.difference(e)
    return g


def fill_row(S, pen, u0, v_front, depth, facing, avoid, kinds=None, u_max=1e9):
    """沿 u 向放置垂直車位，遇 avoid 幾何即停止"""
    u = u0; n = 0; boxes = []
    while u + 250 <= u_max and totals(S) < 68:
        va, vb = (v_front - depth, v_front) if facing == 'S' else (v_front, v_front + depth)
        bx = box(u, va, u + 250, vb)
        if bx.intersects(avoid) or not SITE_POLY.buffer(1).contains(bx):
            break
        S.row90(u, 1, v_front, depth, facing, [kinds[n]] if kinds and n < len(kinds) else None)
        pavers(pen, u, va, u + 250, vb); boxes.append(bx)
        u += 250; n += 1
    return unary_union(boxes) if boxes else Polygon()


def col90(S, pen, u_edge, side, v_start, n, kinds=None, depth=550, skip=(), v_stop=1e9):
    """南北向垂直停車列。side='W'：車位在車道西側（u_edge 為車道西緣）；'E'：東側。"""
    v = v_start; k = 0; islands = []
    while k < n and totals(S) < 68 and v + 250 <= v_stop:
        hit = [g for g in skip if v < g[1] and v + 250 > g[0]]
        if hit:
            islands.append((max(v, hit[0][0]), hit[0][1])); v = hit[0][1]; continue
        kind = kinds[k] if kinds else '一般'
        u1, u2 = (u_edge - depth, u_edge) if side == 'W' else (u_edge, u_edge + depth)
        layer = {'一般': '10-交通-車位-一般', '訪客': '10-交通-車位-訪客'}[kind]
        pavers(pen, u1, v, u2, v + 250)
        pen.rect(u1, v, u2, v + 250, layer)
        us = u1 + 80 if side == 'W' else u2 - 80
        pen.rect(us - 8, v + 50, us + 8, v + 200, '10-交通-車擋')
        S.n += 1; S.count[kind] += 1
        if kind == '訪客':
            pen.text('訪', P((u1 + u2) / 2 - 120, v + 125), h=55, layer=layer)
        S._num(f'{S.n:02d}', P((u1 + u2) / 2 + 40, v + 125))
        v += 250; k += 1
    return v, islands


def edge_band(region, w=200):
    """區域內沿範圍線之帶狀植栽"""
    return region.intersection(SITE_POLY.difference(SITE_POLY.buffer(-w)))


LEGEND = [
    ('設計界線', 'line', '00-基地-設計界線', {}),
    ('保留柏科（不可移動）', 'circle', '01-既有-保留柏科', {}),
    ('樹木保護區 R=200（推估）', 'circle', '01-既有-樹木保護區', {}),
    ('一般車位', 'box', '10-交通-車位-一般', {}),
    ('訪客車位', 'box', '10-交通-車位-訪客', {}),
    ('無障礙車位', 'box', '10-交通-車位-無障礙', {}),
    ('透水瀝青（車道）', 'hatch', '40-鋪面-透水瀝青', {'pattern': 'DOTS', 'scale': 12, 'color': 252}),
    ('植草磚（車位）', 'hatch', '40-鋪面-植草磚', {'pattern': 'NET', 'scale': 16, 'color': 62}),
    ('碎石步道 W180（可替代飛石）', 'hatch', '40-鋪面-碎石步道', {'pattern': 'AR-SAND', 'scale': 4, 'color': 33}),
    ('植栽範圍（依代號，見植栽表）', 'box', '30-景觀-灌木植栽', {}),
    ('菱形網', 'line', '60-設施-菱形網', {}),
    ('溢流連通管／植生溝', 'line', '50-排水-溢流連通管', {}),
    ('集水井／溢流井', 'box', '50-排水-集水井', {}),
    ('路燈 L', 'circle', '60-設施-路燈', {}),
    ('監視器 C（掛於燈桿）', 'circle', '60-設施-監視器', {}),
    ('球場照明 SL（基地外建議）', 'circle', '60-設施-球場照明(基地外建議)', {}),
    ('迴車區', 'box', '10-交通-迴車區', {}),
    ('拆除既有構造物（範圍內全拆）', 'line', '02-拆除-既有構造物', {}),
    ('參考底圖（範圍外現況）', 'line', '01-既有-參考底圖', {}),
    ('東側次出入口（消防）', 'line', '10-交通-出入口', {}),
    ('既有汙水處理設施（保留）', 'box', '01-既有-保留設施', {}),
]


def finish(pen, S, PL, title, sub, lamps, cams, extra_rows, fname):
    for i, (u, v) in enumerate(lamps, 1):
        lamp(pen, u, v, f'L{i}')
    for u, v, a, t in cams:
        cctv(pen, u, v, a, t)
    nsl = court_lights(pen)
    c = S.count
    rows = [('汽車一般車位', f"{c['一般']} 格"), ('訪客車位', f"{c['訪客']} 格"),
            ('無障礙車位（350×600）', f"{c['無障礙']} 格"), ('汽車合計（上限 68）', f'{totals(S)} 格'),
            ('路燈／監視器', f'{len(lamps)} 處／{len(cams)} 處')] + extra_rows + \
           [('球場照明（基地外建議）', f'{nsl} 處')]
    G.frame(pen, title, sub, LEGEND, rows, PL.table, notes_title='植栽表（範圍、種類、面積、數量）')
    pen.doc.saveas(os.path.join(OUT, fname))
    assert totals(S) <= 68
    return S.count, dict(PL.area)


def south_band_poly(v_top, u1=0, u2=None):
    """南緣帶狀多邊形（v_top 至南界），處理東南斜切"""
    u2 = u2 if u2 is not None else chamfer_u(v_top)
    pts = [(u1, v_top), (u2, v_top)]
    if u2 >= chamfer_u(v_top) - 1:
        pts += [UV(260491, -193558)]
        pts += [(u1, 2165)] if u1 < 11780 else []
    else:
        pts += [(u2, 2165 if u2 < 11780 else 2176), (u1, 2165)]
    return pts


# =================================================================
# 方案 G 波浪灣式
# =================================================================
def build_G():
    doc, pen, S, PL = base('G')
    v_l1 = 400                     # 北側草坪
    v_n0, v_n1 = 400, 950          # 北停車灣
    v_a0, v_a1 = 950, 1500         # 車道
    v_s0, v_s1 = 1500, 2050        # 南停車灣（東西段）
    GW, PW = 1250, 500             # 停車灣 5 格寬、滲透植穴寬
    # 北側停車灣（每 5 格一灣，7 灣），灣間為波浪滲透植穴
    starts = [700 + i * (GW + PW) for i in range(7)]
    pockets = []
    for i, u0 in enumerate(starts):
        S.row90(u0, 5, v_n1, 550, 'S', ['訪客'] * 5 if i == 0 else None)
        pavers(pen, u0, v_n0, u0 + GW, v_n1)
        if i < 6:
            pockets.append(u0 + GW)
    for pu in pockets + [starts[0] - PW]:
        if pu < 0:
            continue
        curve = [(pu + PW * t / 20, v_l1 + 520 * math.sin(math.pi * t / 20)) for t in range(21)]
        PL.zone(curve, 'R1', label_uv=(pu + PW / 2, v_l1 + 230), h=36)
    ue = starts[-1] + GW            # 12450
    # 北側草坪＋波浪碎石步道（延伸至東北區）
    wave = [(u, 205 + 75 * math.sin(2 * math.pi * (u - 700) / (GW + PW))) for u in range(0, 12851, 100)]
    path = band_path(wave)
    pa = gravel(pen, path, label_uv=(4000, 40), label='波浪碎石步道 W1.8（可替代飛石）')
    for gu in (7800, 9550):
        pa += gravel(pen, [(gu, 0), (gu + 180, 0), (gu + 180, 200), (gu, 200)])
    PL.zone([(0, 50), (U_MAX, 50), (U_MAX, v_l1), (0, v_l1)], 'L1', label_uv=(2400, 330),
            minus=pa - (12850 - U_MAX) * 180 / 1e4)
    pen.hatch_rect(0, 0, U_MAX, 50, '30-景觀-灌木植栽', pattern='SOLID', color=94)
    # 車道（條狀段）
    aisle(pen, 0, v_a0, 12300, v_a1)
    for x in (2200, 5600, 9000):
        pen.flow_arrow(x, v_a0 + 140, 'W'); pen.flow_arrow(x + 600, v_a1 - 140, 'E')
    entrance(pen, v_a0, v_a1)
    # ---- 東北區（建物拆除、汙水處理設施保留）：北灣續排＋設施東側維修／消防車道＋T 型迴車
    drv = ne_common(pen, v_a0, v_a1, 12300)
    ex = fill_row(S, pen, ue, v_n1, 550, 'S', drv)
    rg = Polygon([(12950 + 700 * t / 30, 120 + 190 * math.sin(math.pi * t / 30) + 80 * math.sin(3 * math.pi * t / 30))
                  for t in range(31)] + [(13650 - 700 * t / 30, 120 - 250 * math.sin(math.pi * t / 30)) for t in range(31)])
    rg = rg.buffer(0).intersection(ne_region(drv, ex))
    zone_geom(PL, rg, 'R1', label_uv=(13300, 150), h=36)
    region = ne_region(drv, ex, rg, Polygon(path), box(11900, v_s0, 13500, 3000), box(0, v_n0, ue, 3000),
                       box(0, -4000, U_MAX, 3000))
    nth = region.intersection(box(0, -4000, 30000, -220))
    zone_geom(PL, nth.intersection(box(0, -4000, 12400, 3000)), 'S01', label_uv=(12250, -1250), h=30)
    zone_geom(PL, nth.intersection(box(14000, -4000, 30000, 3000)), 'S01', label_uv=(14800, -1500), h=32)
    zone_geom(PL, nth.intersection(box(12400, -4000, 14000, 3000)), 'S01', label=False)
    zone_geom(PL, region.intersection(box(0, -220, 30000, v_n0)), 'L1', label_uv=(12550, -60), h=34)
    zone_geom(PL, region.intersection(box(0, v_n0, 30000, 3000)), 'S03', label_uv=(13250, 650), h=32)
    drain_pit(pen, 13300, 60, '溢流井（低點）')
    # 南停車灣：西段（無障礙＋2 灣）、東段（2 灣）
    S.row90(700, 2, v_s0, 600, 'N', ['無障礙', '無障礙'])
    sbays = [(1400, 5), (3150, 5), (9150, 5), (10900, 4)]
    for u0, n in sbays:
        S.row90(u0, n, v_s0, 550, 'N'); pavers(pen, u0, v_s0, u0 + n * 250, v_s1)
    for pu in (2650, 10400):
        curve = [(pu + PW * t / 20, v_s1 + 10 - 540 * math.sin(math.pi * t / 20)) for t in range(21)]
        PL.zone(curve, 'S04', label_uv=(pu + PW / 2, v_s1 - 230), h=36)
    t0, t1 = TREE_ZONE[0] - 400, TREE_ZONE[1] + 150
    wv = [(u, 1830 + 110 * math.sin(2 * math.pi * (u - t0) / 1100)) for u in range(int(t0), int(t1) + 1, 50)]
    PL.zone([(t0, v_a1)] + [(t1, v_a1)] + wv[::-1], 'S03', label_uv=(6900, 1620))
    PL.zone(wv + [(t1, 2165), (t0, 2165)], 'GC1', label_uv=(6050, 2020))
    PL.zone([(0, v_s1), (t0, v_s1), (t0, 2165), (0, 2165)], 'S02', label_uv=(2600, 2110), h=36)
    PL.zone([(0, v_s0), (700, v_s0), (700, v_s1), (0, v_s1)], 'S02', label=False)
    PL.zone([(t1, v_s1), (chamfer_u(v_s1), v_s1), UV(260491, -193558), (t1, 2165)], 'S02', label_uv=(10400, 2110), h=36)
    zone_geom(PL, SITE_POLY.intersection(box(11900, v_s0, 13500, 2300)).difference(drv), 'S02', label=False)
    # 排水：分散式滲透植穴＋溢流連通管 → 東北低點溢流井
    pen.line(P(starts[0] - PW / 2, 700), P(12950, 700), '50-排水-溢流連通管')
    pen.line(P(12950, 700), P(13300, 60), '50-排水-溢流連通管')
    pen.text('溢流連通管 Ø200（植穴串聯，西→東）', P(5200, 870), h=40, layer='50-排水-溢流連通管')
    pen.text('→既有排水（可評估併入汙水設施旁雨水幹線，待確認）', P(13300, -80), h=34, layer='50-排水-集水井')
    pen.text('無截水溝：車道橫坡 2% 向停車灣，雨水經車擋缺口進入波浪滲透植穴', P(6000, v_a0 + 300), h=44,
             layer='50-排水-坡向')
    fence(pen, 6400, U_MAX - 50, 25, gaps=[(7800, 7980), (9550, 9730)])
    pen.text('菱形網 H=4.0m（步道處設門 2 處）', P(9300, -150), h=55, layer='60-設施-菱形網')
    lamps = [(pu + PW / 2, v_l1 + 100) for pu in pockets] + [(2900, v_s1 - 120), (10650, v_s1 - 120),
                                                            (14700, -500), (14800, -1900), (12250, -2450)]
    cams = [(pockets[0] + PW / 2, v_l1 + 100, -150, 'C1 入口'), (pockets[2] + PW / 2, v_l1 + 100, -30, 'C2'),
            (pockets[5] + PW / 2, v_l1 + 100, -60, 'C3'), (2900, v_s1 - 120, 150, 'C4'),
            (10650, v_s1 - 120, 60, 'C5 溝渠側'), (14800, -1900, -100, 'C6 東側次出入口／設施')]
    for v1, v2 in ((0, v_l1), (v_n0, v_n1), (v_a0, v_a1), (v_s0, v_s1), (v_s1, 2165)):
        vdim(pen, -200, v1, v2, off=-250)
    hdim(pen, starts[1], starts[1] + GW, v_n0, off=200); hdim(pen, pockets[1], pockets[1] + PW, v_n0, off=200)
    return finish(pen, S, PL, '臺中高工停車場  方案G 波浪灣式',
                  '停車灣 5 格一組交錯｜灣間波浪滲透植穴（分散式排水）｜汙水設施保留，東側維修／消防車道接東側次出入口｜單位 cm｜1:1',
                  lamps, cams, [('停車灣', '北 7 灣＋續排／南 4 灣＋無障礙'), ('滲透植穴', f'{len(pockets) + 4} 處')],
                  '方案G_波浪灣式.dxf')


# =================================================================
# 方案 H 斜向軸線式
# =================================================================
def build_H():
    doc, pen, S, PL = base('H')
    v_l1 = 450
    v_n0, v_n1 = 450, 1000
    v_a0, v_a1 = 1000, 1550
    v_s0, v_s1 = 1550, 2100
    # 三條斜向軸線：(u_south, v_south, u_north)，中心線方向 西南→東北
    DIAG = [(1300, 2165, 3400), (5900, v_a1, 7400), (9100, 2165, 11250), (12325 - v_a1, v_a1, 12325)]
    V_END = [0, 0, 0, 0]           # 第 4 條斜軸止於東北區三角雨水花園
    HW = 125 + 60     # 水平半寬（含退縮）

    def u_at(d, v):
        us, vs, un = d
        return un + (us - un) * v / vs

    def gaps(va, vb):
        return [(min(u_at(d, va), u_at(d, vb)) - HW, max(u_at(d, va), u_at(d, vb)) + HW)
                for d in DIAG if va < d[1]]

    def row(u_start, u_end, v_front, facing, kinds_first=None, depth=550):
        va, vb = (v_front - depth, v_front) if facing == 'S' else (v_front, v_front + depth)
        gs = gaps(va, vb)
        u = u_start; k = 0; islands = []
        while u + 250 <= u_end and totals(S) < 68:
            hit = [g for g in gs if u < g[1] and u + 250 > g[0]]
            if hit:
                g = hit[0]; islands.append((max(u, g[0]), g[1])); u = g[1]; continue
            kind = [kinds_first] if kinds_first and k < 5 else None
            S.row90(u, 1, v_front, depth, facing, kind); pavers(pen, u, va, u + 250, vb)
            u += 250; k += 1
        return islands, (va, vb)

    isl_n, bn = row(700, 12850, v_n1, 'S', '訪客')
    u_last_n = 700 + 250 * (S.count['一般'] + S.count['訪客']) + sum(b - a for a, b in isl_n)
    S.row90(700, 2, v_s0, 600, 'N', ['無障礙', '無障礙'])
    isl_sw, bs = row(1400, TREE_ZONE[0] - 50, v_s0, 'N')
    isl_se, _ = row(TREE_ZONE[1] + 100, min(11600, chamfer_u(v_s1) - 100), v_s0, 'N')
    # 斜向步道
    total_path = 0
    paths = []
    for i, d in enumerate(DIAG):
        us, vs, un = d
        ve = V_END[i]; ue_ = u_at(d, ve)
        poly = [(us - 125, vs), (us + 125, vs), (ue_ + 125, ve), (ue_ - 125, ve)]
        paths.append(poly)
    # 三角植栽島（停車列中被斜軸切開的範圍）
    for (ua, ub) in isl_n:
        PL.zone([(ua, bn[0]), (ub, bn[0]), (ub, bn[1]), (ua, bn[1])], 'S05', label_uv=(ua + 70, bn[0] + 120), h=34,
                minus=(180 * 550 / math.sin(math.radians(46))) / 1e4)
    for (ua, ub) in isl_sw + isl_se:
        PL.zone([(ua, bs[0]), (ub, bs[0]), (ub, bs[1]), (ua, bs[1])], 'S05', label_uv=(ub - 70, bs[1] - 120), h=34,
                minus=(180 * 550 / math.sin(math.radians(46))) / 1e4)
    # 北側草坪（被斜軸穿越）
    lawn_minus = sum(180 * v_l1 / math.sin(math.radians(46)) for _ in DIAG) / 1e4
    PL.zone([(0, 50), (U_MAX, 50), (U_MAX, v_l1), (0, v_l1)], 'L2', label_uv=(1600, 250), minus=lawn_minus)
    pen.hatch_rect(0, 0, U_MAX, 50, '30-景觀-灌木植栽', pattern='SOLID', color=94)
    # 沿斜軸植生溝（R2 野薑花），位於步道東側，寬 60
    for i, d in enumerate(DIAG):
        us, vs, un = d
        ve = V_END[i]; ue_ = u_at(d, ve)
        sw = [(us + 125, vs), (us + 185, vs), (ue_ + 185, ve), (ue_ + 125, ve)]
        pen.pl([P(u, v) for u, v in sw], '50-排水-植生溝', closed=True)
    # 車道
    aisle(pen, 0, v_a0, 12300, v_a1)
    for x in (2500, 4800, 9300):
        pen.flow_arrow(x, v_a0 + 140, 'W'); pen.flow_arrow(x + 600, v_a1 - 140, 'E')
    entrance(pen, v_a0, v_a1)
    # ---- 東北區（建物拆除、汙水處理設施保留）：第 4 條斜軸止於三角雨水花園＋設施東側維修／消防車道
    drv = ne_common(pen, v_a0, v_a1, 12300)
    pth = unary_union([Polygon(p) for p in paths]).buffer(0)
    rg = Polygon([(12450, 380), (13500, 380), (12975, -180)]).intersection(ne_region(drv)).difference(pth)
    zone_geom(PL, rg, 'R3', label_uv=(12975, 200), h=34)
    region = ne_region(drv, rg, pth, box(0, v_n0, u_last_n, 3000), box(0, v_s1, 30000, 3000),
                       box(0, -4000, U_MAX, 3000))
    nth = region.intersection(box(0, -4000, 30000, -220))
    zone_geom(PL, nth.intersection(box(0, -4000, 12400, 3000)), 'S06', label_uv=(12250, -1250), h=30)
    zone_geom(PL, nth.intersection(box(12400, -4000, 30000, 3000)), 'S06', label_uv=(14800, -1500), h=32)
    zone_geom(PL, region.intersection(box(0, -220, 30000, v_n0)), 'L2', label_uv=(13700, 100), h=32)
    zone_geom(PL, region.intersection(box(0, v_n0, 30000, 3000)), 'S05', label_uv=(13300, 800), h=32)
    drain_pit(pen, 12975, 100, '溢流井（低點）→既有排水（待確認）')
    # 柏科段：GC2 地被＋S01 綠籬（直線分區）
    t0, t1 = TREE_ZONE[0] - 50, TREE_ZONE[1] + 100
    PL.zone([(t0, v_a1), (t1, v_a1), (t1, V_TPZ), (t0, V_TPZ)], 'S01', label_uv=(5000, 1640))
    PL.zone([(t0, V_TPZ), (t1, V_TPZ), (t1, 2165), (t0, 2165)], 'GC2', label_uv=(8200, 2080))
    PL.zone([(0, v_s1), (t0, v_s1), (t0, 2165), (0, 2165)], 'S06', label_uv=(3600, 2135), h=32)
    zone_geom(PL, SITE_POLY.intersection(box(t1, v_s1, 14000, 3000)).difference(drv), 'S06', label=False)
    # 斜向步道繪製（置於最上層）＋凸起穿越道
    for poly in paths:
        total_path += gravel(pen, poly)
    for d in DIAG:
        if d[1] > v_a0:
            ua, ub = u_at(d, v_a1), u_at(d, v_a0)
            cw = [(ua - 125, v_a1), (ua + 125, v_a1), (ub + 125, v_a0), (ub - 125, v_a0)]
            pen.pl([P(u, v) for u, v in cw], '20-人行-穿越線', closed=True)
            pen.text('斜向凸起穿越道', P((ua + ub) / 2 + 500, (v_a0 + v_a1) / 2 + 150), h=40, layer='20-人行-穿越線')
    pen.text('斜向碎石步道 W1.8（4 條，西南→東北；第 4 條通往東北雨水花園）＋植生溝', P(5200, 200), h=46, layer='20-人行-步道')
    pen.text('排水：車道橫坡 2% 向斜軸植生溝，沿斜軸由西南往東北，匯入東北低點三角雨水花園', P(6200, v_a0 + 300), h=44,
             layer='50-排水-坡向')
    fence(pen, 6400, U_MAX - 50, 25, gaps=[(u_at(d, 0) - 125, u_at(d, 0) + 125) for d in DIAG[1:3]])
    pen.text('菱形網 H=4.0m（斜軸端設門）', P(9300, -150), h=55, layer='60-設施-菱形網')
    lamps = [((a + b) / 2, (bn[0] + bn[1]) / 2) for a, b in isl_n] + \
            [((a + b) / 2, (bs[0] + bs[1]) / 2) for a, b in isl_sw + isl_se] + [(12000, 1700), (14700, -500), (14800, -1900), (12250, -2450)]
    cams = [(lamps[0][0], lamps[0][1], -150, 'C1 入口'), (lamps[1][0], lamps[1][1], -30, 'C2'),
            (lamps[2][0], lamps[2][1], -150, 'C3'), (lamps[-2][0], lamps[-2][1], 30, 'C4'),
            (12000, 1700, 150, 'C5 溝渠側'), (14800, -1900, -100, 'C6 東側次出入口／設施')]
    for v1, v2 in ((0, v_l1), (v_n0, v_n1), (v_a0, v_a1), (v_s0, v_s1)):
        vdim(pen, -200, v1, v2, off=-250)
    return finish(pen, S, PL, '臺中高工停車場  方案H 斜向軸線式',
                  '四條斜向碎石步道切分停車列＋沿軸植生溝（斜向排水）｜三角植栽島｜汙水設施保留，東側維修／消防車道｜單位 cm｜1:1',
                  lamps, cams, [('斜向步道', f'4 條／約 {total_path:.0f} m²')], '方案H_斜向軸線式.dxf')


# =================================================================
# 方案 I 圓形節點式
# =================================================================
def build_I():
    doc, pen, S, PL = base('I')
    v_l1 = 628
    v_a0, v_a1 = 628, 1178
    v_s0, v_s1 = 1178, 1728
    RC = (12950, 700); R_OUT, R_IN = 750, 250
    # 南排單排垂直（車頭朝北），每 10 格一處圓角植栽島
    u = S.row90(700, 2, v_s0, 600, 'N', ['無障礙', '無障礙'])
    pavers(pen, 700, v_s0, 1400, v_s1)
    isl = []
    k = 0
    while u + 250 <= RC[0] - R_OUT - 100 and totals(S) < 68:
        if k and k % 10 == 0 and (not isl or isl[-1] < u - 300):
            isl.append(u)
            PL.zone([(u, v_s0 + 125)] + [(u + 125 + 125 * math.cos(a), v_s0 + 125 - 125 * math.sin(a))
                                          for a in [math.pi * t / 12 for t in range(13)]][::-1][:1] +
                    [(u + 125 - 125 * math.cos(math.pi * t / 12), v_s0 + 125 - 125 * math.sin(math.pi * t / 12)) for t in range(13)] +
                    [(u + 250, v_s1), (u, v_s1)], 'S07', label=False)
            u += 250; continue
        S.row90(u, 1, v_s0, 550, 'N', ['訪客'] if S.count['訪客'] < 4 else None)
        pavers(pen, u, v_s0, u + 250, v_s1)
        u += 250; k += 1
    u_row_end = u
    for iu in isl:
        pen.text('S07', P(iu + 125, v_s0 + 300), h=34, layer=PL.layer('S07'))
    # 車道＋圓環
    aisle(pen, 0, v_a0, RC[0] - 500, v_a1)
    for x in (2000, 5200, 8400):
        pen.flow_arrow(x, v_a0 + 140, 'W'); pen.flow_arrow(x + 600, v_a1 - 140, 'E')
    entrance(pen, v_a0, v_a1)
    ring_out = [P(*p) for p in circle_pts(RC[0], RC[1], R_OUT, 72)]
    ring_in = [P(*p) for p in circle_pts(RC[0], RC[1], R_IN, 48)]
    h = pen.m.add_hatch(color=252, dxfattribs={'layer': '40-鋪面-透水瀝青'})
    h.set_pattern_fill('DOTS', scale=12, color=252)
    h.paths.add_polyline_path(ring_out, is_closed=True, flags=1)
    h.paths.add_polyline_path(ring_in, is_closed=True, flags=16)
    pen.pl(ring_out, '10-交通-車道邊線', closed=True)
    PL.zone(circle_pts(RC[0], RC[1], R_IN), 'R3', label_uv=RC, h=34)
    pen.text('圓環迴車 外徑 15m（逆時針單向）', P(RC[0], RC[1] - R_OUT - 120), h=46, layer='10-交通-行車方向')
    for ang in (90, 210, 330):
        a = math.radians(ang); r = 500
        cu, cv = RC[0] + r * math.cos(a), RC[1] + r * math.sin(a)
        b = a + 0.35
        pen.arrow(P(cu, cv), P(RC[0] + r * math.cos(b), RC[1] + r * math.sin(b)), '10-交通-行車方向', head=90)
    # 北側：草坪＋圓形灌木島（S08）與圓形滲透穴（R1）交錯，碎石步道於圓間穿梭
    circles = []
    for i, cu in enumerate(range(1300, 10400, 1300)):
        cv = 250 if i % 2 == 0 else 420
        kind = 'S08' if i % 2 == 0 else 'R1'
        r = 200 if kind == 'S08' else 170
        circles.append((cu, cv, r, kind))
    wave = []
    for u in range(0, 11001, 100):
        # 步道避開圓：與圓相反側
        wave.append((u, 330 - 110 * math.cos(2 * math.pi * (u - 1300) / 2600)))
    pa = gravel(pen, band_path(wave), label_uv=(5800, 40), label='穿梭碎石步道 W1.8（可替代飛石），繞行圓形節點')
    pa += gravel(pen, [(10900, 0), (11080, 0), (11080, 330), (10900, 330)])
    wave = [w for w in wave if w[0] <= U_MAX - 250]
    circ_area = 0
    for cu, cv, r, kind in circles:
        cv2 = 180 if kind == 'S08' else 480
        circ_area += PL.zone(circle_pts(cu, cv2, r), kind, label_uv=(cu, cv2), h=32)
    PL.zone([(0, 50), (U_MAX - 200, 50), (U_MAX - 200, v_l1), (0, v_l1)], 'L3', label_uv=(650, 330), minus=pa + circ_area)
    # ---- 東北區（建物拆除、汙水處理設施保留）：南圓環東側接出維修／消防車道＋東側帶狀圓形節點
    ring = Point(RC).buffer(R_OUT, 64)
    drv = ne_common(pen, v_a0, v_a1, 13250, lane_c=[(13450, 500), (14345, -250), (14345, -2625)])
    nodes = [(14800, -1300, 180, 'R1'), (14950, -2000, 220, 'S08'), (14700, -700, 160, 'S08'), (14000, 820, 170, 'R1')]
    nd = Polygon()
    for cu, cv, r, kind in nodes:
        c = Point(cu, cv).buffer(r, 48).intersection(SITE_POLY).difference(drv)
        zone_geom(PL, c, kind, h=28); nd = nd.union(c)
    pen.hatch_rect(0, 0, U_MAX, 50, '30-景觀-灌木植栽', pattern='SOLID', color=94)
    # 柏科：每棵圓形地被圈（GC1），其餘南帶 S07 六月雪＋西段 S06
    tree_area = 0
    for tu, tv in TREE_UV:
        tree_area += PL.zone(circle_pts(tu, tv, 230), 'GC1', label=False)
    PL.zone([(TREE_ZONE[0] - 100, v_s1), (TREE_ZONE[1] + 100, v_s1), (TREE_ZONE[1] + 100, 2165),
             (TREE_ZONE[0] - 100, 2165)], 'S07', label_uv=(6150, 2120), minus=tree_area, h=34)
    pen.text(f'GC1 蔓花生 柏科圓形地被圈 R230×8　{tree_area:.1f}m²／{math.ceil(tree_area * 25)}株',
             P(7000, 2260), h=40, layer=PL.layer('GC1'))
    PL.zone([(0, v_s1 + 50), (TREE_ZONE[0] - 100, v_s1 + 50), (TREE_ZONE[0] - 100, 2165), (0, 2165)], 'S06',
            label_uv=(2600, 1980), h=36)
    s06 = SITE_POLY.intersection(box(TREE_ZONE[1] + 100, v_s1, 16000, 3000)
                                 .union(box(u_row_end, v_s0, 16000, 3000))
                                 .union(box(RC[0] - 500, v_a0, 16000, v_a1))).difference(ring).difference(drv).difference(nd)
    zone_geom(PL, s06,
              'S06', label_uv=(10200, 1980), h=36)
    region = ne_region(drv, ring, nd, s06)
    nth = region.intersection(box(0, -4000, 30000, -220))
    zone_geom(PL, nth.intersection(box(0, -4000, 12400, 3000)), 'S01', label_uv=(12250, -1250), h=30)
    zone_geom(PL, nth.intersection(box(12400, -4000, 30000, 3000)), 'S01', label_uv=(14650, -2500), h=30)
    zone_geom(PL, region.intersection(box(0, -220, 30000, 3000)), 'L3', label_uv=(12350, 250), h=30)
    # 排水：放射集水（各圓形滲透穴 → 連通管 → 圓環中央雨水花園）
    pen.line(P(1300, 480), P(RC[0] - R_IN, 480), '50-排水-溢流連通管')
    pen.text('溢流連通管 Ø200：圓形滲透穴串聯 → 圓環中央雨水花園（低點、鄰球場）', P(5600, 560), h=40,
             layer='50-排水-溢流連通管')
    drain_pit(pen, RC[0] + 150, RC[1] + 80, '溢流井')
    pen.text('車道橫坡 2% 向北側草坪／滲透穴', P(5000, v_a0 + 300), h=44, layer='50-排水-坡向')
    fence(pen, 6400, U_MAX - 50, 25, gaps=[(10900, 11080)])
    pen.text('菱形網 H=4.0m（步道端設門）', P(9300, -150), h=55, layer='60-設施-菱形網')
    lamps = [(cu, 180) for cu, cv, r, kind in circles if kind == 'S08'] + [(iu + 125, v_s1 - 120) for iu in isl] + \
            [(RC[0], RC[1] - R_IN - 60), (14700, -500), (14800, -1900), (12250, -2450)]
    cams = [(1300, 180, -60, 'C1 入口'), (isl[0] + 125, v_s1 - 120, 30, 'C2'), (6500, 180, -60, 'C3'),
            (isl[-1] + 125, v_s1 - 120, 150, 'C4'), (RC[0], RC[1] - R_IN - 60, -60, 'C5 圓環'), (14800, -1900, -100, 'C6 東側次出入口／設施')]
    for v1, v2 in ((0, v_l1), (v_a0, v_a1), (v_s0, v_s1), (v_s1, 2165)):
        vdim(pen, -200, v1, v2, off=-250)
    return finish(pen, S, PL, '臺中高工停車場  方案I 圓形節點式',
                  '南側單排停車＋北側圓形節點＋東端圓環｜汙水設施保留，圓環接東側維修／消防車道（放射集水）｜單位 cm｜1:1',
                  lamps, cams, [('圓形節點', f'{len(circles) + 4} 處＋柏科地被圈 8 處'), ('圓環', '外徑 15 m')],
                  '方案I_圓形節點式.dxf')


if __name__ == '__main__':
    for f in (build_G, build_H, build_I):
        c, areas = f()
        print(f.__name__, '汽車', c['一般'] + c['訪客'] + c['無障礙'], c,
              {k: round(v, 1) for k, v in sorted(areas.items())})
