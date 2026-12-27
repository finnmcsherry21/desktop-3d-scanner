import sys, os
H=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,H+'/../scripts')
import generate_cad_rev2 as g
from build123d import *
O=H+'/geo'; os.makedirs(O,exist_ok=True)
def ex(p,n): export_step(p,f'{O}/{n}.step')
tie='tie' in sys.argv
for el in (15.,75.):
    e=int(el)
    c=[g.build_cheek(1),g.build_cheek(-1)]
    ex(c[0],f'chR'); ex(c[1],f'chL')
    ex(g.build_swing_arm(el),f'arm{e}')
    bp=g.build_cradle_backplate(el)+g.build_sliding_jaw(39.0,el); ex(bp,f'cradle{e}')
    ex(g.phone_envelope(el),f'phone{e}'); print(g.phone_envelope(el).volume)
    r=2.15
    y,z=g.idx_point(el)
    ex(g.cyl_x(r,-19,19,g.PY_,g.PZ),'pivot'); ex(g.cyl_x(r,-19,19,y,z),f'idx{e}')
for i,(y,z) in enumerate([(-222.,60.),(-150.,60.)]): ex(g.cyl_x(6.0,-13,13,y,z),f'tie{i}')
ex(g.build_platter(),'platter')
for n,p in (('arm',g.build_swing_arm(15.)),('cradle',g.build_cradle_backplate(15.)),('jaw',g.build_sliding_jaw(39.,15.)),('cheek',g.build_cheek(1)),('platter',g.build_platter()),('pinion',g.build_pinion()),('bridge',g.build_motor_bridge())): print(n,p.volume,p.center())
