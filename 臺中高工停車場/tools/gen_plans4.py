# -*- coding: utf-8 -*-
"""
第四輪：以第一輪 A／B／C 為骨架，套用目前全部條件重新繪製
  方案A 容量優先：雙排垂直停車＋雙向車道，東端迴車＋東側景觀區
  方案B 人車分流優先：北側獨立透水磚步道＋垂直停車（原 60° 改 90°）＋行人通道＋凸起穿越道
  方案C 景觀整合優先：北側草坪曲線步道＋單排垂直停車（每 8 格植栽島）＋雨水花園
共同條件：
  新範圍線；僅 90° 垂直／平行停車（禁 45°、60°）；汽車位 ≤ 68；草坪步道限碎石／飛石 W180；
  8 棵柏科不動（保護半徑 200 推估）；新植只用灌木、地被、草坪；
  汙水處理設施本體保留（菱形網＋維修淨空），圍牆、1B、1R 等其餘建物拆除；
  東北區不停車、不進車，整區為景觀步道；植栽只標註範圍、代號、種類、面積、株數。
用法：BOUNDARY_DXF=範圍線.dxf python3 gen_plans4.py <現況.dxf> <設計.dxf> <輸出資料夾>
"""
import sys, os, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen_plans3 as G3
from gen_plans3 import (G, P, UV, TA, SITE_POLY, U_MAX, TREE_ZONE, TREE_UV, V_TPZ, base, finish, zone_geom,
                        gravel, band_path, aisle, pavers, entrance, ne_landscape, totals, circle_pts, fence,
                        drain_pit, vdim, hdim, LEGEND)
from shapely.geometry import Polygon, box, Point, LineString
from shapely.ops import unary_union

OUT = sys.argv[3]
V_S = 2200            # 南界以南（取交集用）

LEGEND.insert(9, ('透水磚（人行步道）', 'hatch', '40-鋪面-透水磚', {'pattern': 'BRICK', 'scale': 6, 'color': 42}))
LEGEND.insert(4, ('機車車位', 'box', '10-交通-車位-機車', {}))


def strip(u1, v1, u2, v2=V_S):
    """條狀區內矩形 ∩ 基地"""
    return SITE_POLY.intersection(box(u1, v1, u2, v2))


def tree_rings(PL, code, r=230):
    a = 0
    for tu, tv in TREE_UV:
        a += zone_geom(PL, Point(tu, tv).buffer(r, 48).intersection(SITE_POLY), code, label=False)
    return unary_union([Point(tu, tv).buffer(r, 48) for tu, tv in TREE_UV])


def turn(pen, u1, v1, u2, v2, label, at=None):
    pen.hatch_rect(u1, v1, u2, v2, '10-交通-迴車區', pattern='ANSI31', scale=25, color=1)
    pen.rect(u1, v1, u2, v2, '10-交通-迴車區')
    pen.text(label, P(*(at or ((u1 + u2) / 2, (v1 + v2) / 2))), h=46, layer='10-交通-迴車區')


def crosswalk(pen, u, v1, v2, w=300):
    pen.rect(u - w / 2, v1, u + w / 2, v2, '20-人行-穿越線')
    for k in range(int((v2 - v1) // 100)):
        pen.rect(u - w / 2, v1 + k * 100 + 20, u + w / 2, v1 + k * 100 + 70, '20-人行-穿越線')


# =================================================================
# 方案 A 容量優先
# =================================================================
def build_A():
    doc, pen, S, PL = base('A')
    v_n0, v_n1 = 50, 600            # 北排 550
    v_a0, v_a1 = 600, 1150          # 雙向車道 5.5
    v_s1 = 1700                     # 南排 550（至樹木保護帶北緣 1725）
    u0 = 600
    # 北排 34 格（入口端訪客 6 格）
    end_n = S.row90(u0, 34, v_n1, 550, 'S', ['訪客'] * 6 + ['一般'] * 28)
    pavers(pen, u0, v_n0, end_n, v_n1)
    # 南排：無障礙 2 格（600 深）＋一般 32 格
    S.row90(u0, 2, v_a1, 600, 'N', ['無障礙', '無障礙'])
    end_s = S.row90(u0 + 700, 32, v_a1, 550, 'N')
    pavers(pen, u0 + 700, v_a1, end_s, v_s1)
    u_tr0, u_tr = max(end_n, end_s) + 100, 10700
    # 車道＋迴車
    aisle(pen, 0, v_a0, u_tr, v_a1)
    for x in (2000, 5000, 7800):
        pen.flow_arrow(x, v_a0 + 140, 'W'); pen.flow_arrow(x + 600, v_a1 - 140, 'E')
    entrance(pen, v_a0, v_a1)
    turn(pen, u_tr0, v_n0, u_tr, v_a0, '迴車區（禁停）')
    turn(pen, u_tr0, v_a1, u_tr, v_s1, '迴車區 14×16.5m（車道止於此）')
    for k in range(6):
        pen.rect(150, v_a0 + k * 90, 450, v_a0 + k * 90 + 45, '20-人行-穿越線')
    # 植栽：北緣綠籬帶、入口小區
    zone_geom(PL, strip(0, 0, u_tr, v_n0), 'S01', label_uv=(3000, -60), h=34)
    zone_geom(PL, strip(0, v_n0, u0, v_n1), 'S01', label=False)
    # 南側：西段（無障礙 600 深，北緣 1750）、柏科段、東段
    t0, t1 = TREE_ZONE[0] - 250, TREE_ZONE[1] + 250
    zone_geom(PL, strip(0, v_s1 + 50, t0).union(strip(0, v_s1, u0)).difference(box(u0, 0, u0 + 700, v_s1 + 50)),
              'S02', label_uv=(2300, 1960), h=36)
    rings = tree_rings(PL, 'GC1')
    zone_geom(PL, strip(t0, v_s1, t1).difference(rings), 'S07', label_uv=(6700, 1790), h=34)
    zone_geom(PL, strip(t1, v_s1, u_tr), 'S02', label_uv=(9700, 1960), h=36)
    pen.text(f'GC1 蔓花生 柏科圓形地被圈 R230×8', P(6700, 2240), h=38, layer=PL.layer('GC1'))
    # 東端景觀區＋東北景觀步道（直角折線）
    rg = box(10900, 200, 11650, 1000)
    pw = ne_landscape(pen, PL, 'R', v_n0, u_west=u_tr, start=(10800, 1350),
                      lead=[(11880, 1350), (11880, 100)],
                      extra=[(rg, 'R1', (11275, 600))], codes=('S03', 'S01', 'L1'), lawn_label=(14000, -150))
    pen.text('東端景觀區：雨水花園＋草坪＋碎石步道 W1.8（接東北景觀步道）', P(11400, 1550 + 250), h=40,
             layer='20-人行-步道')
    # 排水
    pen.line(P(u0, 75), P(10900, 75), '50-排水-線型截水溝')
    pen.text('線型截水溝 W30（北緣，西→東導入東端雨水花園）', P(3000, 160), h=42, layer='50-排水-線型截水溝')
    drain_pit(pen, 11500, 900, '溢流井→既有排水（待確認）')
    for x in (2500, 6500):
        G.slope_arrow(pen, x, 900)
    fence(pen, 6400, U_MAX - 50, 25, gaps=[(11790, 11970)])
    pen.text('菱形網 H=4.0m（鄰球場，步道處設門）', P(9300, -150), h=55, layer='60-設施-菱形網')
    lamps = [(1300, 1900), (3800, 1900), (9700, 1900), (4000, 25), (6500, 25), (9000, 25), (11300, 25),
             (13125, 150), (14300, -1300), (13300, -2700)]
    cams = [(300, 1900, 30, 'C1 入口車牌辨識'), (4000, 25, -60, 'C2'), (6500, 25, -150, 'C3'),
            (9700, 1900, 60, 'C4'), (11300, 25, -120, 'C5 迴車區'), (14300, -1300, 180, 'C6 東北步道／設施')]
    for v1, v2 in ((0, v_n0), (v_n0, v_n1), (v_a0, v_a1), (v_a1, v_s1), (v_s1, 2165)):
        vdim(pen, -200, v1, v2, off=-250)
    hdim(pen, u0, u0 + 250, v_n0, off=200); hdim(pen, u_tr0, u_tr, v_s1, off=-250)
    return finish(pen, S, PL, '臺中高工停車場  方案A 容量優先（第 4 輪）',
                  '雙排 90° 垂直停車＋雙向車道｜東端迴車＋雨水花園｜東北區不停車：景觀步道｜單位 cm｜1:1',
                  lamps, cams, [('停車排', '北 34 格／南 34 格')], '方案A_容量優先.dxf')


# =================================================================
# 方案 B 人車分流優先
# =================================================================
def build_B():
    doc, pen, S, PL = base('B')
    v_w0, v_w1 = 50, 250            # 北側人行步道 W2.0
    v_p1 = 350                      # 分隔植栽 W1.0
    v_n1 = v_p1 + 550               # 北排垂直 550
    v_a0, v_a1 = v_n1, v_n1 + 550   # 雙向車道 5.5（東北區不進車，無東側出口）
    v_s1 = v_a1 + 550               # 南排（柏科段以外）
    u0 = 700
    WALK = [3200, 5950, 8700]       # 北排行人通道（W1.8）中心
    u_tr = 10800
    # 北側步道（透水磚，與車行分離）
    pen.hatch_rect(0, v_w0, U_MAX, v_w1, '40-鋪面-透水磚', pattern='BRICK', scale=6, color=42)
    pen.rect(0, v_w0, U_MAX, v_w1, '20-人行-步道')
    pen.text('北側人行步道 W2.0（透水磚，車行完全分離；東接東北景觀步道）', P(3000, 150), h=50, layer='20-人行-步道')
    # 北排：行人通道處留空
    u = u0; k = 0; gaps = []
    while u + 250 <= u_tr - 100 and totals(S) < 68:
        hit = [w for w in WALK if u < w + 100 and u + 250 > w - 100]
        if hit:
            gaps.append(hit[0]); u = hit[0] + 100; continue
        S.row90(u, 1, v_n1, 550, 'S', ['訪客'] if k < 6 else None); pavers(pen, u, v_p1, u + 250, v_n1)
        u += 250; k += 1
    end_n = u
    for w in gaps:
        pen.hatch_rect(w - 90, v_w1, w + 90, v_a0, '40-鋪面-透水磚', pattern='BRICK', scale=6, color=42)
        pen.rect(w - 90, v_w1, w + 90, v_a0, '20-人行-步道')
        crosswalk(pen, w, v_a0, v_a1)
    pen.text('行人通道 W1.8＋凸起穿越道（3 處）', P(WALK[0] + 900, v_a1 + 250), h=44, layer='20-人行-穿越線')
    # 南排：西段（無障礙＋一般）、東段；柏科段為人行步道＋地被
    t0, t1 = TREE_ZONE[0] - 250, TREE_ZONE[1] + 250
    S.row90(u0, 2, v_a1, 600, 'N', ['無障礙', '無障礙'])
    u = u0 + 700
    end_sw = S.row90(u, int((t0 - u) // 250), v_a1, 550, 'N')
    pavers(pen, u, v_a1, end_sw, v_s1)
    n_se = int((u_tr - 100 - t1) // 250)
    end_se = S.row90(t1, n_se, v_a1, 550, 'N')
    pavers(pen, t1, v_a1, end_se, v_s1)
    walk_s = box(end_sw, v_a1, t1, v_a1 + 180)
    pen.hatch_rect(end_sw, v_a1, t1, v_a1 + 180, '40-鋪面-透水磚', pattern='BRICK', scale=6, color=42)
    pen.rect(end_sw, v_a1, t1, v_a1 + 180, '20-人行-步道')
    pen.text('柏科段人行步道 W1.8（架高透水鋪面、不開挖）', P((end_sw + t1) / 2, v_a1 + 90), h=40, layer='20-人行-步道')
    # 車道＋迴車
    aisle(pen, 0, v_a0, u_tr, v_a1)
    for x in (1800, 4600, 7400):
        pen.flow_arrow(x, v_a0 + 140, 'W'); pen.flow_arrow(x + 600, v_a1 - 140, 'E')
    entrance(pen, v_a0, v_a1)
    turn(pen, end_n + 100, v_p1, u_tr, v_a0, '錘頭式迴車區（車道止於此）')
    # 植栽
    zone_geom(PL, strip(0, 0, U_MAX, v_w0), 'S06', label=False)
    zone_geom(PL, strip(0, v_w1, u_tr, v_p1).difference(unary_union([box(w - 90, 0, w + 90, 3000) for w in gaps])),
              'S06', label_uv=(1600, 300), h=32)
    zone_geom(PL, strip(0, v_p1, u0, v_n1), 'S06', label=False)
    rings = tree_rings(PL, 'GC2')
    zone_geom(PL, strip(end_sw, v_a1 + 180, t1).difference(rings), 'S05', label_uv=(6700, 1830), h=34)
    zone_geom(PL, strip(0, v_s1, end_sw).union(strip(0, v_a1, u0)).difference(box(u0, 0, u0 + 700, v_s1 + 50)),
              'S04', label_uv=(2300, 2120), h=34)
    zone_geom(PL, strip(t1, v_s1, u_tr).union(strip(end_se, v_a1, u_tr, v_s1)), 'S04', label_uv=(9800, 2110), h=34)
    pen.text('GC2 越橘葉蔓榕 柏科圓形地被圈 R230×8', P(6700, 2240), h=38, layer=PL.layer('GC2'))
    # 東端＋東北景觀步道（北側步道直接延伸）
    pw = ne_landscape(pen, PL, 'R', v_p1, u_west=u_tr, start=(U_MAX, 150),
                      extra=[(box(11000, 1100, 11900, 1800), 'R3', (11450, 1450))], codes=('S05', 'S06', 'L2'),
                      lawn_label=(11450, 700))
    # 排水
    pen.line(P(0, v_a0 + 15), P(u_tr, v_a0 + 15), '50-排水-線型截水溝')
    pen.text('線型截水溝 W30（車道北緣，西→東導入東端雨水花園）', P(2500, v_a0 + 120), h=42, layer='50-排水-線型截水溝')
    drain_pit(pen, 11800, 1250, '溢流井→既有排水（待確認）')
    fence(pen, 6400, U_MAX - 50, 25)
    pen.text('菱形網 H=4.0m（球場側，步道外側）', P(9300, -150), h=55, layer='60-設施-菱形網')
    lamps = [(1200, v_p1 - 50), (3700, v_p1 - 50), (6200, v_p1 - 50), (8700 + 400, v_p1 - 50), (11000, v_p1 - 50),
             (2500, v_s1 + 150), (6700, v_a1 + 90), (10200, v_s1 + 150), (13125, 150), (14300, -1300), (13300, -2700)]
    cams = [(200, v_p1 - 50, -20, 'C1 入口車牌辨識'), (3700, v_p1 - 50, -60, 'C2'), (6200, v_p1 - 50, -120, 'C3'),
            (9100, v_p1 - 50, -60, 'C4'), (10200, v_s1 + 150, 150, 'C5 溝渠側'), (14300, -1300, 180, 'C6 東北步道／設施')]
    for v1, v2 in ((0, v_w0), (v_w0, v_w1), (v_w1, v_p1), (v_p1, v_n1), (v_a0, v_a1), (v_a1, v_s1)):
        vdim(pen, -200, v1, v2, off=-250)
    hdim(pen, WALK[0] - 90, WALK[0] + 90, v_p1, off=150)
    return finish(pen, S, PL, '臺中高工停車場  方案B 人車分流優先（第 4 輪）',
                  '北側獨立透水磚步道＋90° 垂直停車（原 60° 取消）＋行人通道／凸起穿越道｜東北區不停車：景觀步道｜單位 cm｜1:1',
                  lamps, cams, [('人行步道', f'北側 W2.0 約 {U_MAX / 100:.0f} m＋通道 3 處＋柏科段 W1.8')],
                  '方案B_人車分流優先.dxf')


# =================================================================
# 方案 C 景觀整合優先
# =================================================================
def build_C():
    doc, pen, S, PL = base('C')
    v_l1 = 600                      # 北側草坪
    v_r1 = 1150                     # 單排垂直 550
    v_a1 = 1700                     # 雙向車道 5.5
    # 草坪曲線碎石步道
    mid = [(u, 290 + 120 * math.sin(u / 1500.0)) for u in range(0, int(U_MAX) + 1, 100)]
    path = band_path(mid)
    pa = gravel(pen, path, label_uv=(6200, 560), label='草坪曲線碎石步道 W1.8（可替代飛石；東接東北景觀步道）')
    # 單排（車頭朝北）＋每 8 格植栽島
    u = S.row90(700, 2, v_r1, 600, 'S', ['無障礙', '無障礙'])
    islands = []

    def island(u):
        islands.append(u)
        return u + 250
    u = island(u)
    for g in (['訪客'] * 4 + ['一般'] * 4, ['一般'] * 8, ['一般'] * 8, ['一般'] * 8):
        ua = u
        u = S.row90(u, len(g), v_r1, 550, 'S', g)
        pavers(pen, ua, v_l1, u, v_r1)
        u = island(u)
    ua = u
    u = S.row90(u, 2, v_r1, 550, 'S'); pavers(pen, ua, v_l1, u, v_r1)
    end_r = u
    for iu in islands:
        zone_geom(PL, box(iu, v_l1, iu + 250, v_r1), 'S08', label=False)
        pen.text('S08', P(iu + 125, (v_l1 + v_r1) / 2), h=32, layer=PL.layer('S08'))
    # 車道＋迴車
    u_tr = 10900
    aisle(pen, 0, v_r1, u_tr, v_a1)
    for x in (2000, 5500, 8500):
        pen.flow_arrow(x, v_r1 + 140, 'W'); pen.flow_arrow(x + 600, v_a1 - 140, 'E')
    entrance(pen, v_r1, v_a1)
    turn(pen, end_r + 150, v_l1, u_tr, v_r1, '迴車區（車道止於此）')
    # 機車：南側西段（柏科段以西）
    t0 = TREE_ZONE[0] - 250
    pavers(pen, 700, v_a1, 700 + 36 * 100, v_a1 + 200)
    S.moto(700, 36, v_a1)
    # 植栽
    zone_geom(PL, strip(0, 0, U_MAX, v_l1).difference(Polygon(path)).difference(box(10000, 0, 30000, 3000)),
              'L3', label_uv=(1800, 120), h=40)
    zone_geom(PL, strip(0, v_l1, 700, v_r1), 'S07', label=False)
    rings = tree_rings(PL, 'GC1')
    zone_geom(PL, strip(0, v_a1 + 200, t0).union(strip(0, v_a1, 700)), 'S07', label_uv=(2300, 2060), h=34)
    zone_geom(PL, strip(700 + 3600, v_a1, t0, v_a1 + 200), 'S07', label=False)
    zone_geom(PL, strip(t0, v_a1, u_tr).difference(rings), 'S01', label_uv=(6700, 1790), h=34)
    pen.text('GC1 蔓花生 柏科圓形地被圈 R230×8', P(6700, 2240), h=38, layer=PL.layer('GC1'))
    # 東北：北側雨水花園（10000～）＋波浪景觀步道
    rg = Polygon([(10000 + 2100 * t / 30, 300 + 220 * math.sin(math.pi * t / 30)) for t in range(31)] +
                 [(12100 - 2100 * t / 30, 300 - 200 * math.sin(math.pi * t / 30)) for t in range(31)]).buffer(0)
    rg = rg.difference(Polygon(path))
    zone_geom(PL, rg, 'R1', label_uv=(11000, 380), h=36)
    zone_geom(PL, strip(10000, 0, U_MAX, v_l1).difference(rg).difference(Polygon(path)), 'L3', label=False)
    ne_landscape(pen, PL, 'G', v_l1, u_west=u_tr, start=(U_MAX, mid[-1][1]), codes=('S03', 'S01', 'L3'),
                 lawn_label=(14000, -150))
    drain_pit(pen, 11900, 350, '溢流井→既有排水（待確認）')
    pen.line(P(1450, v_l1 - 30), P(10000, v_l1 - 30), '50-排水-植生溝')
    pen.text('植生草溝（車位北緣，西→東導入雨水花園）', P(3000, v_l1 - 110), h=42, layer='50-排水-植生溝')
    gaps = [(7400, 7580), (9700, 9880)]
    fence(pen, 6400, 10000, v_l1 - 60, gaps=gaps)
    pen.text('菱形網 H=3.0m（草坪與車位之間，保護車輛）', P(8300, v_l1 - 230), h=46, layer='60-設施-菱形網')
    lamps = [(iu + 125, (v_l1 + v_r1) / 2) for iu in islands] + [(10500, v_a1 + 150), (13125, 150),
                                                                  (14400, -1300), (13300, -2700)]
    cams = [(islands[0] + 125, (v_l1 + v_r1) / 2, 160, 'C1 入口車牌辨識'), (islands[1] + 125, (v_l1 + v_r1) / 2, -30, 'C2'),
            (islands[3] + 125, (v_l1 + v_r1) / 2, -150, 'C3'), (islands[4] + 125, (v_l1 + v_r1) / 2, -30, 'C4'),
            (10500, v_a1 + 150, 120, 'C5 溝渠側'), (14400, -1300, 180, 'C6 東北步道／設施')]
    for v1, v2 in ((0, v_l1), (v_l1, v_r1), (v_r1, v_a1), (v_a1, 2165)):
        vdim(pen, -200, v1, v2, off=-250)
    hdim(pen, islands[1], islands[1] + 250, v_r1, off=-200)
    return finish(pen, S, PL, '臺中高工停車場  方案C 景觀整合優先（第 4 輪）',
                  '北側草坪曲線步道＋單排垂直停車（每 8 格植栽島）＋雨水花園｜東北區不停車：波浪景觀步道｜單位 cm｜1:1',
                  lamps, cams, [('機車車位（100×200）', f"{S.count['機車']} 格")], '方案C_景觀整合優先.dxf')


if __name__ == '__main__':
    G3.OUT = OUT
    for f in (build_A, build_B, build_C):
        c, areas = f()
        print(f.__name__, '汽車', c['一般'] + c['訪客'] + c['無障礙'], c,
              {k: round(float(v), 1) for k, v in sorted(areas.items())})
