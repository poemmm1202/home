# -*- coding: utf-8 -*-
"""DXF → PNG 預覽（Linux 無標楷體，預覽時改用文泉驛正黑；DXF 本身仍指定 kaiu.ttf）
用法：python3 render_png.py <in.dxf> <out.png> [dpi]"""
import sys, ezdxf, matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from ezdxf.addons.drawing import RenderContext, Frontend
from ezdxf.addons.drawing.matplotlib import MatplotlibBackend
from ezdxf.addons.drawing.config import Configuration, BackgroundPolicy, LineweightPolicy
src, out = sys.argv[1], sys.argv[2]
dpi = int(sys.argv[3]) if len(sys.argv) > 3 else 150
d = ezdxf.readfile(src)
for s in d.styles:
    if s.dxf.font.lower().startswith('kaiu'):
        s.dxf.font = 'wqy-zenhei.ttc'
f = [e for e in d.modelspace().query('LWPOLYLINE[layer=="90-圖框"]')][0]
xs = [p[0] for p in f.get_points()]; ys = [p[1] for p in f.get_points()]
w, h = max(xs) - min(xs), max(ys) - min(ys)
fig = plt.figure(figsize=(23.4, 23.4 * h / w))
ax = fig.add_axes([0, 0, 1, 1])
cfg = Configuration(background_policy=BackgroundPolicy.WHITE, lineweight_policy=LineweightPolicy.RELATIVE, lineweight_scaling=0.6)
Frontend(RenderContext(d), MatplotlibBackend(ax), config=cfg).draw_layout(d.modelspace())
ax.set_xlim(min(xs), max(xs)); ax.set_ylim(min(ys), max(ys)); ax.set_aspect('equal'); ax.axis('off')
fig.savefig(out, dpi=dpi)
