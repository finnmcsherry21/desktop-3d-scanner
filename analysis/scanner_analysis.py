"""Desktop 3D scanner: hand calculations + platter FEA. Units N, mm, s, W unless named. Needs analysis/fea.py for the platter.
python scanner_analysis.py -> scanner_results.json, plots/"""
import json, math, pathlib, sys
import numpy as np, matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
here = pathlib.Path(__file__).parent; sys.path.insert(0, str(here)); (here/"plots").mkdir(exist_ok=True); R = {}; g = 9.81
r3 = json.loads((here/"rev3_results.json").read_text()); f3 = json.loads((here/"rev3_fea.json").read_text())   # run scanner_rev3.py and rev3_fea.py first
m_pl = json.loads((here/"print_audit.json").read_text())["parts"]["P_Platter_240mm"]["printed_g"]/1000; m_load = 7.26     # kg, sliced platter, 16 lb ball
W = (m_pl+m_load)*g; lim = 98*math.cos(math.radians(55))      # widest roller gap is 35 to 145 deg, over the motor
# ---- rollers ----
Es = 2750/(1-.35**2)
for n in (6, 3):
    F = W/n; p0 = math.sqrt(F*Es/(math.pi*7*11)); R[f"roller_{n}_share"] = dict(F_N=F, hertz_MPa=p0)
R["axle_pin_MPa"] = W/3*9/4/(math.pi*8**3/32)
R["tipping"] = dict(front_support_mm=lim, max_mass_at_100mm_kg=m_pl*lim/(100-lim), max_mass_at_80mm_kg=m_pl*lim/(80-lim))
# ---- platter as a solid 10 mm disc, simply supported on the r = 98 mm roller ring, 7.26 kg over r = 30 mm (Roark/Timoshenko) ----
E_, nu, t_, a_, r0 = 1650., .35, 10., 98., 30.; Dp = E_*t_**3/12/(1-nu**2); Pl = m_load*g
R["platter_plate"] = dict(centre_mm=Pl*a_**2/(16*math.pi*Dp)*(3+nu)/(1+nu), stress_MPa=3*Pl/(2*math.pi*t_**2)*((1+nu)*math.log(a_/r0)+1))
# ---- drive ----
I_ball = .4*m_load*.109**2; I_pl = .5*m_pl*.12**2; I = I_ball+I_pl
al = math.radians(40); fr = .02*W*.098                              # N m, rolling + gear friction coefficient 0.02 ASSUMED
Kt = .40/1.7/math.sqrt(2)                                           # N m/A, 17HS4401-class ASSUMED, label unread
need = (I*al+fr)/5
R["drive"] = {f"{i}A": dict(vref_V=i*.8, torque_mNm=Kt*i*1000, need_mNm=need*1000, margin=Kt*i/need, copper_W=i*i*1.5, case_C_30C_room=30+i*i*1.5/.103, case_C_if_3ohm=30+i*i*3/.103) for i in (.5, .8, 1.0)}
R["drive"]["inertia_kgm2"] = I
# ---- settle: worst case, base free to yaw on the table ----
f1 = f3["h8"]["freq_Hz"][0]; w = 2*math.pi*f1; Ib = r3["yaw_inertia"]["kgm2"]; arm = -r3["tipping"][0]["device_com_mm"][1]/1000      # yaw inertia from CAD masses, phone radius at 15 deg
def A0(vstop, acc): dv = math.radians(vstop)*I/Ib*arm; return (dv/w + math.radians(acc)*I/Ib*arm/w**2)*1000     # mm
tgt = .03                                                           # mm: half a pixel over a 1/60 s exposure at ~0.1 mm/px
R["settle"] = {}
for nm, v, a in (("before", 4.5, 60), ("after", .45, 40)):
    R["settle"][nm] = {f"zeta{z}": max(0, math.log(max(A0(v, a)/tgt, 1))/(z*w)) for z in (.02, .05)}; R["settle"][nm]["amplitude_mm"] = A0(v, a)
R["settle"]["target_mm"] = tgt
# ---- index accuracy ----
us = 16000; R["index"] = {str(n): dict(old_closing_error_deg=(us-n*round(us/n))*360/us, new_closing_error_deg=0) for n in (24, 36, 48, 72)}
R["power"] = dict(motor_W=.5**2*1.5, a4988_W=.5**2*.65+.05, esp32_W=1.0/.85, buck_ok="0.25 A of 2 A"); P = R["power"]; P["total_W"] = P["motor_W"]+P["a4988_W"]+P["esp32_W"]; P["hours_on_58Wh"] = 58*.8/P["total_W"]
P["old_total_W_1A"] = 1.5+.7+1.0/.85
R["power"]["lm2596_loss_W"] = 1.0*(1/.85-1); R["power"]["min_pack_V_for_5V_out"] = 6.5
# ---- step excitation at 20 deg/s cruise against the tower modes ----
R["excitation"] = dict(full_steps_per_s=20*5/1.8, microsteps_per_s=20/.0225, gear_mesh_Hz=20/360*100, tower_modes_Hz=f3["h8"]["freq_Hz"])
R["blur"] = dict(yaw_sway_px_at_shot={k: A0(*v)*math.exp(-.02*w*.8)/.1 for k, v in dict(before=(4.5, 60), after=(.45, 40)).items()})
# ---- platter FEA ----
if "--fea" in sys.argv:
    from fea import *
    for h in (12, 9):
        m, mat, q = mesh_step([here.parent/"CAD"/"Parts"/"P_Platter_240mm.step"], h, hmin=2.5, curv=6); s = Model(m, mat, [(1650, .35, .55*1.24e-9)])
        zb = 10.0; ang = -np.radians([35, 145, 185, 235, 305, 355])           # the STEP is in print pose: top face down at z = 0, underside at z = 10
        zf = m.p[2][m.facets].mean(0)
        und = lambda x, y, z: (np.minimum.reduce([(x-98*np.cos(a))**2+(y-98*np.sin(a))**2 for a in ang]) < 7**2) & (abs(z-zb) < .3)
        s.clamp(und, (2,)); s.clamp(lambda x, y, z: (x*x+y*y < 12**2) & (z > 3), (0, 1))
        s.force([0, 0, m_load*g], lambda x, y, z: (x*x+y*y < 45**2) & (abs(z) < .05)).gravity([0, 0, 9810]).solve().stress()
        R[f"platter_h{h}"] = dict(mesh=q, centre_mm=float(s.nod[2].max()), pla=s.peak(away=lambda x, y, z: und(x, y, zb+0*z) & (z > zb-2)), Rz=float(s.R[2]), load=float(s.Fsum[2])); print(R[f"platter_h{h}"], flush=True)
    plot(s, s.vm, here/"plots"/"platter_vm.png", "Platter, 7.26 kg in the centre on six rollers: von Mises", "MPa", scale=30, view=(-25, -60))
f, ax = plt.subplots(1, 2, figsize=(10.5, 3.8)); t = np.linspace(0, 1.6, 500)
for nm, c in (("before", "tab:red"), ("after", "tab:blue")):
    for z, ls in ((.02, "-"), (.05, ":")): ax[0].semilogy(t, R["settle"][nm]["amplitude_mm"]*np.exp(-z*w*t), c=c, ls=ls, label=f"{nm}, {int(z*100)} % damping")
ax[0].axhline(tgt, c="k", lw=.8, ls="--"); ax[0].axvline(.8, c="grey", lw=.8); ax[0].set(xlabel="time after the platter stops, s", ylabel="camera sway, mm", title="Settling with a 7.26 kg part (worst case)", ylim=(.005, 1)); ax[0].legend(fontsize=7)
i = np.linspace(.2, 1.2, 50); ax[1].plot(i, 30+i*i*1.5/.103, label="1.5 ohm motor"); ax[1].plot(i, 30+i*i*3/.103, label="3 ohm motor"); ax[1].axhline(57, c="r", ls="--", lw=.8); ax[1].text(.22, 58.5, "PLA HDT 57 °C", fontsize=7, color="r"); ax[1].axvline(.5, c="grey", lw=.8); ax[1].set(xlabel="A4988 current limit, A", ylabel="motor case, °C", title="Motor heat into the PLA motor deck, 30 °C room"); ax[1].legend(fontsize=7)
plt.tight_layout(); plt.savefig(here/"plots"/"settling_and_heat.png", dpi=130); json.dump(R, open(here/"scanner_results.json", "w"), indent=1, default=float); print(json.dumps(R, default=float))
