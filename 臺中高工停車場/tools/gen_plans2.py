# -*- coding: utf-8 -*-
"""
第二輪三種形式：
  方案D 混合林蔭街道式（北側垂直＋南側平行停車）
  方案E 群組庭園式（兩端停車群組＋中央柏科庭園）
  方案F 單向環道綠廊式（雙單向車道環繞中央線性綠廊，平行停車）
限制：禁用 45°、汽車位 ≤ 68、草坪步道限碎石／飛石 W180、柏科不可動、僅灌木。
用法：python3 gen_plans2.py <現況.dxf> <設計.dxf> <輸出資料夾>
"""
import sys, os, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen_plans as G
from gen_plans import P, UV, Pen, Stalls, TA, lamp, cctv, fence, court_lights, drain_pit, \
    slope_arrow, vdim, hdim, gravel_path, south_strip, chamfer_u, TREE_ZONE, TREE_UV, V_TPZ

OUT = sys.argv[3]
PAR_L, PAR_W = 650, 250      # 平行停車位（長度採 650，法規值待查證）


def parallel(S, u_start, n, v1, kinds=None):
    """平行停車列：v1~v1+250"""
    pen = S.pen
    u = u_start
    for i in range(n):
        k = kinds[i] if kinds else '一般'
        layer = {'一般': '10-交通-車位-一般', '訪客': '10-交通-車位-訪客'}[k]
        pen.rect(u, v1, u + PAR_L, v1 + PAR_W, layer)
        S.n += 1; S.count[k] += 1
        S._num(f'{S.n:02d}', P(u + PAR_L / 2, v1 + PAR_W / 2 + (40 if k == '訪客' else 0)))
        if k == '訪客':
            pen.text('訪', P(u + PAR_L / 2, v1 + PAR_W / 2 - 70), h=50, layer=layer)
        u += PAR_L
    return u


def bulb(pen, u, v1, v2, w=300):
    """植栽凸緣（灌木）"""
    pen.hatch_rect(u, v1, u + w, v2, '30-景觀-灌木植栽', pattern='GRASS', scale=5, color=94)
    pen.rect(u, v1, u + w, v2, '30-景觀-矮牆')
    return u + w


def lawn(pen, u1, v1, u2, v2):
    pen.hatch_rect(u1, v1, u2, v2, '30-景觀-草坪', pattern='GRASS', scale=8, color=82)
    pen.rect(u1, v1, u2, v2, '30-景觀-草坪')


def rain_garden(pen, u1, v1, u2, v2, label=True):
    pen.hatch_rect(u1, v1, u2, v2, '30-景觀-雨水花園', pattern='GRAVEL', scale=8, color=140)
    pen.rect(u1, v1, u2, v2, '30-景觀-雨水花園')
    if label:
        pen.text(f'雨水花園 約 {(u2-u1)/100:.1f}×{(v2-v1)/100:.1f}m', P((u1 + u2) / 2, (v1 + v2) / 2), h=48,
                 layer='30-景觀-雨水花園')


def aisle(pen, u1, v1, u2, v2):
    pen.hatch_rect(u1, v1, u2, v2, '40-鋪面-透水瀝青', pattern='DOTS', scale=12, color=252)
    pen.line(P(u1, v1), P(u2, v1), '10-交通-車道邊線')
    pen.line(P(u1, v2), P(u2, v2), '10-交通-車道邊線')


def pavers(pen, u1, v1, u2, v2):
    pen.hatch_rect(u1, v1, u2, v2, '40-鋪面-植草磚', pattern='NET', scale=16, color=62)


def stepping_stones(pen, pts_uv, spacing=60):
    """飛石步道：沿折線每 spacing+40 放 60×40 石板（不開挖，用於柏科保護區）"""
    for (ua, va), (ub, vb) in zip(pts_uv, pts_uv[1:]):
        L = math.hypot(ub - ua, vb - va)
        n = int(L // (40 + spacing))
        for i in range(n + 1):
            t = i * (40 + spacing) / L if L else 0
            u = ua + (ub - ua) * t; v = va + (vb - va) * t
            ang = math.atan2(-(vb - va), ub - ua)
            c, s = math.cos(ang), math.sin(ang)
            corners = [(-20, -30), (20, -30), (20, 30), (-20, 30)]
            pts = [(P(u, v)[0] + x * c - y * s, P(u, v)[1] + x * s + y * c) for x, y in corners]
            pen.pl(pts, '40-鋪面-碎石步道', closed=True)


def totals(S):
    c = S.count
    return c['一般'] + c['訪客'] + c['無障礙']


def finish(pen, S, title, sub, notes, lamps, cams, extra_rows, fname):
    nsl = court_lights(pen)
    c = S.count
    rows = [('汽車一般車位', f"{c['一般']} 格"), ('訪客車位', f"{c['訪客']} 格"),
            ('無障礙車位（350×600）', f"{c['無障礙']} 格"), ('汽車合計（上限 68）', f'{totals(S)} 格'),
            ('機車車位', f"{c['機車']} 格"), ('路燈／監視器', f'{len(lamps)} 處／{len(cams)} 處')]
    rows += extra_rows + [('球場照明（基地外建議）', f'{nsl} 處')]
    G.frame(pen, title, sub, LEGEND, rows, notes)
    pen.doc.saveas(os.path.join(OUT, fname))
    assert totals(S) <= 68
    return S.count


def place(pen, lamps, cams):
    for i, (u, v) in enumerate(lamps, 1):
        lamp(pen, u, v, f'L{i}')
    for u, v, a, t in cams:
        cctv(pen, u, v, a, t)


def base(tag):
    doc = G.new_doc(); pen = Pen(doc); S = Stalls(pen)
    G.draw_context(doc); G.draw_common(pen, tag)
    return doc, pen, S


# =================================================================
# 方案 D 混合林蔭街道式
# =================================================================
def build_D():
    doc, pen, S = base('D')
    v_l0, v_l1 = 50, 380          # 北側草坪帶
    v_r0, v_r1 = 380, 930         # 北排垂直 550
    v_a0, v_a1 = 930, 1478        # 雙向車道 548
    v_p0, v_p1 = 1478, 1728       # 南側平行停車 250（緊貼柏科保護帶北緣）
    u0 = 700
    # 北側草坪＋碎石步道
    pen.hatch_rect(0, 0, 12448, v_l0, '30-景觀-灌木植栽', pattern='SOLID', color=94)
    lawn(pen, 0, v_l0, 11100, v_r0)
    pts = [(0, 125), (11000, 125), (11000, 305), (0, 305)]
    gravel_path(pen, pts, label_at=(3000, 215), label='球場側碎石步道 W1.8m（可替代飛石），草坪帶 W3.3m')
    gravel_path(pen, [(11000, 0), (11180, 0), (11180, 305), (11000, 305)])
    # 北排：無障礙 2（600 深）＋ 垂直車位，每 10 格一處植栽島
    u = S.row90(u0, 2, v_r1, 600, 'S', ['無障礙', '無障礙'])
    islands = []
    k = 0
    while u + 250 <= 11000:
        if k and k % 10 == 0 and (not islands or islands[-1] < u - 300):
            islands.append(u); u = bulb(pen, u, v_r0, v_r1, 250)
            continue
        pavers(pen, u, v_r0, u + 250, v_r1)
        u = S.row90(u, 1, v_r1, 550, 'S')
        k += 1
        if totals(S) >= 50:
            break
    north_end = u
    # 車道
    aisle(pen, 0, v_a0, 12300, v_a1)
    for x in (2000, 5500, 9000):
        pen.flow_arrow(x, v_a0 + 140, 'W'); pen.flow_arrow(x + 600, v_a1 - 140, 'E')
    # 南側平行停車：每 3 格一處植栽凸緣（凸緣內設路燈）
    u = u0
    kinds = ['訪客'] * 3
    bulbs = []
    while u + 3 * PAR_L <= 11000 and totals(S) < 68:
        n = min(3, 68 - totals(S))
        u = parallel(S, u, n, v_p0, kinds if not bulbs else None)
        pavers(pen, u - n * PAR_L, v_p0, u, v_p1)
        bulbs.append(u); u = bulb(pen, u, v_p0, v_p1, 300)
    # 迴車區
    pen.rect(north_end + 100, v_r0, 12300, v_r1, '10-交通-迴車區')
    pen.hatch_rect(north_end + 100, v_r0, 12300, v_r1, '10-交通-迴車區', pattern='ANSI31', scale=25, color=1)
    pen.text('迴車區', P((north_end + 12300) / 2, (v_r0 + v_r1) / 2), h=55, layer='10-交通-迴車區')
    pen.pl([P(5, v_a0), P(5, v_a1)], '10-交通-出入口')
    pen.text('主出入口（雙向 5.5m）', P(-700, v_a0 - 150), h=60, layer='10-交通-出入口')
    pen.flow_arrow(-600, v_a0 + 140, 'W', L=600); pen.flow_arrow(-600, v_a1 - 140, 'E', L=600)
    # 南側柏科帶
    south_strip(pen, v_p1)
    # 菱形網
    fence(pen, 6400, 12300, 25, gaps=[(11000, 11180)])
    pen.text('菱形網 H=4.0m（球場段，步道處設門）', P(9300, -150), h=55, layer='60-設施-菱形網')
    # 排水：車道北緣截水溝 → 東北角雨水花園
    pen.line(P(0, v_a0 + 15), P(11200, v_a0 + 15), '50-排水-線型截水溝')
    pen.text('線型截水溝 W30（車道北緣，西→東）', P(2600, v_a0 + 110), h=45, layer='50-排水-線型截水溝')
    rain_garden(pen, 11250, 380, 12350, 900, label=False)
    pen.text('雨水花園', P(11800, 640), h=48, layer='30-景觀-雨水花園')
    drain_pit(pen, 12250, 820, '溢流井→既有排水（待確認）')
    for x in (3000, 8000):
        slope_arrow(pen, x, v_a0 + 300)
    lamps = [(b + 150, (v_p0 + v_p1) / 2) for b in bulbs[::2]] + [(i + 125, (v_r0 + v_r1) / 2) for i in islands]
    cams = [(bulbs[0] + 150, v_p1 - 60, 160, 'C1 入口車牌辨識'), (islands[0] + 125, v_r1 - 100, -30, 'C2'),
            (islands[-1] + 125, v_r1 - 100, -150, 'C3'), (bulbs[len(bulbs) // 2] + 150, v_p1 - 60, 30, 'C4'),
            (bulbs[-1] + 150, v_p1 - 60, 120, 'C5 溝渠側')]
    place(pen, lamps, cams)
    vdim(pen, -200, 0, v_l0, off=-250); vdim(pen, -200, v_l0, v_r0, off=-250); vdim(pen, -200, v_r0, v_r1, off=-250)
    vdim(pen, -200, v_a0, v_a1, off=-250); vdim(pen, -200, v_p0, v_p1, off=-250); vdim(pen, -200, v_p1, 2165, off=-250)
    hdim(pen, u0, u0 + PAR_L, v_p1 + 20, off=-250)
    notes = ['形式：北側垂直停車＋南側平行停車，車道兩側都是停車與植栽，形成林蔭街道感。',
             '南側改平行停車（深度僅 2.5 m），柏科保護帶完全不受影響，並換得北側 3.3 m 草坪帶。',
             '平行車位靠車道南側，3 格一組，以植栽凸緣分隔並設路燈；訪客位設於入口平行段（短停）。',
             '北排每 10 格設植栽島；球場側草坪內為碎石步道 W1.8，東端以步道及門連接球場。',
             '雙向車道 5.5 m，西側單一出入口，東端迴車區；排水沿車道北緣截水溝至東北角雨水花園。',
             '平行停車位長度採 650 cm（法規值待查證）；成本級距：中。']
    return finish(pen, S, '臺中高工停車場  方案D 混合林蔭街道式', '條件式規劃｜北側垂直＋南側平行停車｜單位 cm｜1:1 繪製',
                  notes, lamps, cams, [('草坪帶／步道', '約 330 m²／碎石 W180 約 110 m')], '方案D_混合林蔭街道式.dxf')


# =================================================================
# 方案 E 群組庭園式
# =================================================================
def build_E():
    doc, pen, S = base('E')
    v_r0, v_r1 = 150, 700           # 北排
    v_a0, v_a1 = 700, 1250          # 車道
    v_s1 = 1800                     # 南排
    W0, W1 = 600, 4600              # 西群組
    E0, E1 = 9200, 11800            # 東群組
    pen.hatch_rect(0, 0, 12448, v_r0, '30-景觀-灌木植栽', pattern='GRASS', scale=5, color=94)
    # 西群組
    pavers(pen, W0, v_r0, W1, v_r1); pavers(pen, W0, v_a1, W1, v_s1)
    S.row90(W0, 16, v_r1, 550, 'S', ['訪客'] * 6 + ['一般'] * 10)
    S.row90(W0, 2, v_a1, 600, 'N', ['無障礙', '無障礙'])
    S.row90(W0 + 700, 13, v_a1, 550, 'N')
    pen.text('西停車群組', P((W0 + W1) / 2, -120), h=70, layer='80-標註-文字')
    # 東群組
    pavers(pen, E0, v_r0, E1, v_r1); pavers(pen, E0, v_a1, E1, v_s1)
    S.row90(E0, 10, v_r1, 550, 'S')
    S.row90(E0, 10, v_a1, 550, 'N')
    pen.text('東停車群組', P((E0 + E1) / 2, -120), h=70, layer='80-標註-文字')
    # 車道（貫穿）
    aisle(pen, 0, v_a0, 12300, v_a1)
    for x in (1800, 3800, 9900, 11200):
        pen.flow_arrow(x, v_a0 + 140, 'W', L=400); pen.flow_arrow(x + 200, v_a1 - 140, 'E', L=400)
    pen.text('庭園段車道（限速 10，凸起式人行穿越）', P(6900, (v_a0 + v_a1) / 2), h=55, layer='10-交通-行車方向')
    # 迴車區
    pen.rect(E1 + 100, v_r0, 12300, v_s1 - 100, '10-交通-迴車區')
    pen.hatch_rect(E1 + 100, v_r0, 12300, v_a0, '10-交通-迴車區', pattern='ANSI31', scale=25, color=1)
    pen.text('迴車', P(E1 + 300, 400), h=50, layer='10-交通-迴車區')
    pen.pl([P(5, v_a0), P(5, v_a1)], '10-交通-出入口')
    pen.text('主出入口（雙向 5.5m）', P(-700, v_a0 - 150), h=60, layer='10-交通-出入口')
    pen.flow_arrow(-600, v_a0 + 140, 'W', L=600); pen.flow_arrow(-600, v_a1 - 140, 'E', L=600)
    # 中央柏科庭園
    C0, C1 = W1 + 100, E0 - 100
    lawn(pen, C0, v_r0, C1, v_a0)                             # 北側草坪（鄰球場）
    rain_garden(pen, 6900, 220, 8900, 620)
    gravel_path(pen, [(C0, 300), (6800, 300), (6800, 480), (C0, 480)])
    gravel_path(pen, [(6620, 0), (6800, 0), (6800, 300), (6620, 300)])
    pen.text('碎石步道 W1.8（可替代飛石）', P(5700, 390), h=45, layer='20-人行-步道')
    lawn(pen, C0, v_a1, C1, 1730)                             # 南側柏科庭園（保護區外草坪）
    # 柏科區：飛石環繞（不開挖）
    tz = [(u, v) for u, v in TREE_UV]
    path = [(C0 + 100, 1580)] + [(u, 1600 if i % 2 == 0 else 1640) for i, (u, v) in enumerate(tz)] + [(C1 - 100, 1580)]
    stepping_stones(pen, path)
    pen.text('柏科庭園：飛石步道（置於地表、不開挖）', P(6900, 1420), h=50, layer='20-人行-步道')
    # 凸起式穿越道
    for uc in (C0 + 400, 6710, C1 - 400):
        pen.rect(uc - 90, v_a0, uc + 90, v_a1, '20-人行-穿越線')
        for k in range(int((v_a1 - v_a0) // 100)):
            pen.rect(uc - 90, v_a0 + k * 100 + 20, uc + 90, v_a0 + k * 100 + 70, '20-人行-穿越線')
    # 群組間植栽與南側帶
    south_strip(pen, v_s1, jog=None)
    pen.hatch_rect(C0, 1730, C1, v_s1, '30-景觀-灌木植栽', pattern='GRASS', scale=6, color=94)
    fence(pen, 6400, 12300, 25, gaps=[(6620, 6800)])
    pen.text('菱形網 H=4.0m（球場段，步道處設門）', P(9600, -150), h=55, layer='60-設施-菱形網')
    # 排水
    pen.line(P(W0, v_a0 + 15), P(C0, v_a0 + 15), '50-排水-線型截水溝')
    pen.line(P(E0, v_a0 + 15), P(12200, v_a0 + 15), '50-排水-線型截水溝')
    pen.text('西群組截水溝→庭園雨水花園；東群組截水溝→東端集水井', P(2600, v_a0 + 110), h=45, layer='50-排水-線型截水溝')
    drain_pit(pen, 8800, 560, '溢流井')
    drain_pit(pen, 12200, 820, '集水井→既有排水（待確認）')
    slope_arrow(pen, 2600, v_a1 - 250); slope_arrow(pen, 10500, v_a1 - 250)
    lamps = [(W0 + 1500, 75), (W0 + 3500, 75), (W1 + 300, 1700), (6000, 75), (7800, 75), (C1 - 300, 1700),
             (E0 + 1200, 75), (11500, 1900)]
    cams = [(W0 - 300, 1900, 30, 'C1 入口車牌辨識'), (W1 + 300, 1700, 150, 'C2'), (6000, 75, -60, 'C3 庭園'),
            (C1 - 300, 1700, 30, 'C4'), (11500, 1900, 120, 'C5 溝渠側')]
    place(pen, lamps, cams)
    vdim(pen, -200, 0, v_r0, off=-250); vdim(pen, -200, v_r0, v_r1, off=-250); vdim(pen, -200, v_a0, v_a1, off=-250)
    vdim(pen, -200, v_a1, v_s1, off=-250); vdim(pen, -200, v_s1, 2165, off=-250)
    hdim(pen, C0, C1, v_a0, off=-350)
    notes = ['形式：停車集中於東西兩端群組（雙排垂直），中央約 46 m 留給柏科庭園，車道穿越庭園。',
             '中央北側為鄰球場草坪＋雨水花園，以碎石步道 W1.8 經門連接球場；南側柏科區以飛石步道環繞、不開挖。',
             '車道於庭園段設 3 處凸起式人行穿越，兼減速；兩群組間步行距離 < 50 m。',
             '雙向 5.5 m 車道，西側單一出入口，東群組端設迴車區。',
             '排水：西群組→中央雨水花園（鄰球場），東群組→東端集水井。',
             '優點：停車量與景觀分區明確、柏科成為空間主角；缺點：東群組離入口較遠。成本級距：中高。']
    return finish(pen, S, '臺中高工停車場  方案E 群組庭園式', '條件式規劃｜兩端停車群組＋中央柏科庭園｜單位 cm｜1:1 繪製',
                  notes, lamps, cams, [('中央庭園', '約 46 m × 全深'), ('碎石／飛石步道', 'W180／飛石 60×40')],
                  '方案E_群組庭園式.dxf')


# =================================================================
# 方案 F 單向環道綠廊式
# =================================================================
def build_F():
    doc, pen, S = base('F')
    v_n0, v_n1 = 50, 300            # 北側平行停車
    v_A0, v_A1 = 300, 700           # 北車道（東行）4.0
    v_m0, v_m1 = 700, 1078          # 中央線性綠廊 3.78
    v_B0, v_B1 = 1078, 1478         # 南車道（西行）4.0
    v_s0, v_s1 = 1478, 1728         # 南側平行停車
    uL, uC0, uC1 = 700, 11300, 11700  # 停車起點、東端連接車道
    pen.hatch_rect(0, 0, 12448, v_n0, '30-景觀-灌木植栽', pattern='SOLID', color=94)
    # 車道
    aisle(pen, 0, v_A0, uC1, v_A1)
    aisle(pen, 0, v_B0, uC1, v_B1)
    pen.hatch_rect(uC0, v_m0, uC1, v_m1, '40-鋪面-透水瀝青', pattern='DOTS', scale=12, color=252)
    pen.line(P(uC1, v_A0), P(uC1, v_B1), '10-交通-車道邊線')
    for x in (1500, 4500, 7500, 10200):
        pen.flow_arrow(x, (v_A0 + v_A1) / 2, 'E'); pen.flow_arrow(x, (v_B0 + v_B1) / 2, 'W')
    pen.arrow(P(uC0 + 200, v_A1 - 50), P(uC0 + 200, v_B0 + 50), '10-交通-行車方向', head=120)
    pen.text('入口（單向）', P(-700, v_A0 - 120), h=60, layer='10-交通-出入口')
    pen.text('出口（單向）', P(-700, v_B1 + 150), h=60, layer='10-交通-出入口')
    pen.flow_arrow(-600, (v_A0 + v_A1) / 2, 'E', L=600); pen.flow_arrow(-600, (v_B0 + v_B1) / 2, 'W', L=600)
    pen.pl([P(5, v_A0), P(5, v_A1)], '10-交通-出入口'); pen.pl([P(5, v_B0), P(5, v_B1)], '10-交通-出入口')
    # 平行停車（北、南）
    def par_row(v1, first_visitors):
        u = uL
        while u + PAR_L <= uC0 - 100 and totals(S) < 66:
            kinds = ['訪客'] if first_visitors and S.count['訪客'] < 4 else None
            u = parallel(S, u, 1, v1, kinds)
            pavers(pen, u - PAR_L, v1, u, v1 + PAR_W)
        return u
    par_row(v_n0, True)
    par_row(v_s0, False)
    # 東端：無障礙 2 格（垂直，面向連接車道）＋景觀口袋
    for i, (va, vb) in enumerate([(v_A0, v_A0 + 350), (v_A0 + 350, v_A0 + 700)]):
        pen.rect(uC1, va, uC1 + 600, vb, '10-交通-車位-無障礙')
        pen.rect(uC1, vb - 150, uC1 + 600, vb, '10-交通-車位-無障礙')
        S.n += 1; S.count['無障礙'] += 1
        pen.text(f'{S.n:02d} 無障礙', P(uC1 + 300, va + 100), h=45, layer='10-交通-車位-無障礙')
    lawn(pen, uC1, v_n0, 12448, v_A0)
    rain_garden(pen, uC1 + 50, 1050, 12350, 1500)
    gravel_path(pen, [(uC1 + 650, 0), (uC1 + 650 + 180, 0), (uC1 + 830, 1000), (uC1 + 650, 1000)],
                label_at=None)
    # 中央線性綠廊：草溝＋碎石步道
    pen.hatch_rect(0, v_m0, uC0, v_m1, '30-景觀-灌木植栽', pattern='GRASS', scale=6, color=94)
    pen.rect(0, v_m0, uC0, v_m1, '30-景觀-矮牆')
    gravel_path(pen, [(300, v_m0 + 99), (uC0 - 200, v_m0 + 99), (uC0 - 200, v_m0 + 279), (300, v_m0 + 279)],
                label_at=(3000, v_m0 + 189), label='中央線性綠廊：碎石步道 W1.8（兩側灌木＋植生草溝）')
    pen.line(P(300, v_m0 + 40), P(uC0 - 200, v_m0 + 40), '50-排水-線型截水溝')
    pen.line(P(300, v_m1 - 40), P(uC0 - 200, v_m1 - 40), '50-排水-線型截水溝')
    pen.text('植生草溝（西→東，導入東端雨水花園）', P(8500, v_m0 + 60), h=40, layer='50-排水-線型截水溝')
    for uc in (300, 4200, (TREE_ZONE[0] + TREE_ZONE[1]) / 2, 9600):
        for v1, v2 in ((v_A0, v_A1), (v_B0, v_B1)):
            pen.rect(uc - 90, v1, uc + 90, v2, '20-人行-穿越線')
            for k in range(4):
                pen.rect(uc - 90, v1 + k * 100 + 20, uc + 90, v1 + k * 100 + 70, '20-人行-穿越線')
    pen.text('綠廊與兩側停車間設 4 處穿越道', P(4200, v_B1 + 150 + 250), h=45, layer='20-人行-穿越線')
    drain_pit(pen, 12250, 1400, '溢流井→既有排水（待確認）')
    south_strip(pen, v_s1)
    fence(pen, 6400, 12300, 25, gaps=[(uC1 + 650, uC1 + 830)])
    pen.text('菱形網 H=4.0m（球場段，步道處設門）', P(9300, -150), h=55, layer='60-設施-菱形網')
    lamps = [(x, (v_m0 + v_m1) / 2) for x in (1300, 3800, 6300, 8800, 11000)] + [(12300, 200)]
    cams = [(300, (v_m0 + v_m1) / 2, 180, 'C1 進出口車牌辨識'), (3800, (v_m0 + v_m1) / 2, -10, 'C2'),
            (6300, (v_m0 + v_m1) / 2, 170, 'C3'), (8800, (v_m0 + v_m1) / 2, -10, 'C4'), (12300, 200, -150, 'C5 東端')]
    place(pen, lamps, cams)
    for v1, v2 in ((0, v_n0), (v_n0, v_n1), (v_A0, v_A1), (v_m0, v_m1), (v_B0, v_B1), (v_s0, v_s1), (v_s1, 2165)):
        vdim(pen, -200, v1, v2, off=-250)
    hdim(pen, uL, uL + PAR_L, v_n0, off=200)
    notes = ['形式：兩條單向車道（北東行、南西行）於東端相接成環，中間為貫穿全長的線性綠廊。',
             '進出口分離（北進南出），全程不需倒車迴轉，車道淨寬 4.0 m 可供消防車環行。',
             '停車全為平行停車（250×650），沿北側球場邊與南側柏科帶外緣配置；無障礙 2 格設於東端。',
             '綠廊 W3.78：碎石步道 W1.8＋兩側灌木與植生草溝，雨水西→東導入東端雨水花園（鄰球場）。',
             '缺點：平行停車效率低，車位為三案最少；停車需路邊式停車技巧。',
             '成本級距：中（車道面積大）；維護：草溝與步道清理。']
    return finish(pen, S, '臺中高工停車場  方案F 單向環道綠廊式', '條件式規劃｜單向環道＋中央線性綠廊＋平行停車｜單位 cm｜1:1 繪製',
                  notes, lamps, cams, [('中央綠廊', f'約 {(uC0 - 300) / 100:.0f} m × 3.78 m')], '方案F_單向環道綠廊式.dxf')


LEGEND = [x for x in G.LEGEND_COMMON]

if __name__ == '__main__':
    for f in (build_D, build_E, build_F):
        c = f()
        print(f.__name__, c, '汽車合計', c['一般'] + c['訪客'] + c['無障礙'])
