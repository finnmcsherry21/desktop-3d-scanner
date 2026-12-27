"""Line-art (IKEA-style) renderer for the Rev 3 scanner, from the tessellated CAD meshes in tmp/rev3.
Adapted from the VTK line renderer used for the MICRO6-RL guide."""
import json, math
from pathlib import Path
import numpy as np, vtk
from vtk.util import numpy_support as ns
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
MESH = ROOT / "tmp" / "rev3"
MAN = json.loads((MESH / "manifest.json").read_text())
PY, PZ = -180.0, 62.0
_c = {}


def poly(f):
    f = str(MESH / f) if not str(f).startswith("/") else str(f)
    if f not in _c:
        r = vtk.vtkSTLReader(); r.SetFileName(f)
        c = vtk.vtkCleanPolyData(); c.SetInputConnection(r.GetOutputPort())
        n = vtk.vtkPolyDataNormals(); n.SetInputConnection(c.GetOutputPort()); n.SetFeatureAngle(28); n.SplittingOn(); n.ConsistencyOn()
        n.Update(); _c[f] = (c, n.GetOutput())
    return _c[f][1]


def clean(f):
    poly(f); f = str(MESH / f) if not str(f).startswith("/") else str(f)
    return _c[f][0].GetOutput()


def T(dx=0, dy=0, dz=0):
    M = np.eye(4); M[:3, 3] = (dx, dy, dz); return M


def Rx(deg):
    a = math.radians(deg); c, s = math.cos(a), math.sin(a)
    return np.array([[1, 0, 0, 0], [0, c, -s, 0], [0, s, c, 0], [0, 0, 0, 1.]])


def Rz(deg):
    a = math.radians(deg); c, s = math.cos(a), math.sin(a)
    return np.array([[c, -s, 0, 0], [s, c, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1.]])


def arm_xf(el, base=None):
    return (np.eye(4) if base is None else base) @ T(0, PY, PZ) @ Rx(-el)


def xf_points(P, m):
    t = vtk.vtkTransform(); t.SetMatrix([float(m[i][j]) for i in range(4) for j in range(4)])
    f = vtk.vtkTransformPolyDataFilter(); f.SetInputData(P); f.SetTransform(t); f.Update(); return f.GetOutput()


def mat(m):
    k = vtk.vtkMatrix4x4(); [k.SetElement(i, j, float(m[i][j])) for i in range(4) for j in range(4)]; return k


SHADE = {"body": (.80, .81, .83), "light": (.93, .93, .92), "accent": (.99, .80, .58), "steel": (.78, .80, .83), "brass": (.93, .84, .62),
         "pad": (.55, .56, .58), "device": (.70, .72, .76), "pcb": (.80, .86, .80), "battery": (.72, .78, .88), "motor": (.74, .75, .77), "white": (1, 1, 1)}


def shade_for(n):
    if n.startswith(("P_Arm", "P_Platter")): return SHADE["light"]
    if n.startswith(("P_Lock", "P_Thumb", "P_Clamp", "P_Camera_Stop", "P_Pinion", "P_Pilot", "P_Axle")): return SHADE["accent"]
    if n.startswith("P_"): return SHADE["body"]
    if n.startswith(("B_", "H_")): return SHADE["steel"]
    if n.startswith("I_"): return SHADE["brass"]
    if n.startswith("F_"): return SHADE["pad"]
    if n.startswith("X_"): return SHADE["device"]
    if n.startswith("E_Batt"): return SHADE["battery"]
    if n.startswith(("E_NEMA", "E_Cap", "E_DC")): return SHADE["motor"]
    return SHADE["pcb"]


class Scene:
    def __init__(s, w, h, ss=3, bg=(1, 1, 1)):
        s.w, s.h, s.ss = w, h, ss
        s.r = vtk.vtkRenderer(); s.r.SetBackground(*bg)
        s.win = vtk.vtkRenderWindow(); s.win.SetOffScreenRendering(1); s.win.SetSize(w * ss, h * ss); s.win.SetMultiSamples(0); s.win.AddRenderer(s.r)
        s.feat = []

    def add(s, f, M=None, shade=None, name="", edges=True, feature=28):
        M = np.eye(4) if M is None else np.asarray(M, float)
        p = poly(f); a = vtk.vtkActor(); mp = vtk.vtkPolyDataMapper(); mp.SetInputData(p); mp.ScalarVisibilityOff(); a.SetMapper(mp)
        pr = a.GetProperty(); pr.SetColor(*(shade or shade_for(name))); pr.SetAmbient(.80); pr.SetDiffuse(.24); pr.SetSpecular(0)
        mp.SetResolveCoincidentTopologyToPolygonOffset(); mp.SetRelativeCoincidentTopologyPolygonOffsetParameters(1.2, 1.2)
        a.SetUserMatrix(mat(M)); s.r.AddActor(a)
        if edges:
            fe = vtk.vtkFeatureEdges(); fe.SetInputData(clean(f)); fe.BoundaryEdgesOff(); fe.NonManifoldEdgesOff(); fe.ManifoldEdgesOff(); fe.FeatureEdgesOn(); fe.SetFeatureAngle(feature); fe.ColoringOff()
            em = vtk.vtkPolyDataMapper(); em.SetInputConnection(fe.GetOutputPort()); em.ScalarVisibilityOff(); ea = vtk.vtkActor(); ea.SetMapper(em); ea.SetUserMatrix(mat(M))
            ea.GetProperty().SetColor(0, 0, 0); ea.GetProperty().SetLineWidth(1.4 * s.ss); ea.GetProperty().SetLighting(False); s.r.AddActor(ea)
            s.feat.append((clean(f), M))
        return a

    def group(s, g, M=None, only=None, skip=(), offset=None):
        """Add a manifest group; offset(name) -> local-frame translation (mm), applied before M."""
        M = np.eye(4) if M is None else np.asarray(M, float)
        out = []
        for n, f, _ in MAN[g]:
            if any(n.startswith(k) for k in skip) or (only and not any(n.startswith(k) for k in only)): continue
            o = T(*offset(n)) if offset else np.eye(4)
            s.add(f, M @ o, name=n); out.append(n)
        return out

    def camera(s, center, direction, height, up=(0, 0, 1), margin=0.0):
        c = s.r.GetActiveCamera(); d = np.array(direction, float); d /= np.linalg.norm(d); center = np.array(center, float)
        c.SetFocalPoint(*center); c.SetPosition(*(center + d * 3000.)); c.SetViewUp(*up)
        c.ParallelProjectionOn(); c.SetParallelScale(height / 2)
        for P, m in s.feat:
            si = vtk.vtkPolyDataSilhouette(); si.SetInputData(xf_points(P, m)); si.SetCamera(c); si.SetEnableFeatureAngle(0)
            mp = vtk.vtkPolyDataMapper(); mp.SetInputConnection(si.GetOutputPort()); mp.ScalarVisibilityOff(); a = vtk.vtkActor(); a.SetMapper(mp)
            a.GetProperty().SetColor(0, 0, 0); a.GetProperty().SetLineWidth(2.0 * s.ss); a.GetProperty().SetLighting(False); s.r.AddActor(a)
        s.r.ResetCameraClippingRange()
        s.r.RemoveAllLights(); s.r.AutomaticLightCreationOff()
        right = np.cross(np.array(up, float), d); right /= np.linalg.norm(right); u = np.cross(d, right)
        l = vtk.vtkLight(); l.SetLightTypeToSceneLight(); l.SetPositional(False); v = right * -.6 + u * .9 + d * .8
        l.SetPosition(*(center + v * 1000)); l.SetFocalPoint(*center); l.SetIntensity(1.0); s.r.AddLight(l)

    def px(s, p):
        s.r.SetWorldPoint(*[float(x) for x in p], 1); s.r.WorldToDisplay(); x, y, _ = s.r.GetDisplayPoint(); return x / s.ss, s.h - y / s.ss

    def shot(s, crop=True, pad=12):
        s.win.Render(); g = vtk.vtkWindowToImageFilter(); g.SetInput(s.win); g.ReadFrontBufferOff(); g.Update(); o = g.GetOutput()
        a = ns.vtk_to_numpy(o.GetPointData().GetScalars()).reshape(o.GetDimensions()[1], o.GetDimensions()[0], -1)[::-1, :, :3]
        im = Image.fromarray(a.copy()).resize((s.w, s.h), Image.LANCZOS)
        s.crop = (0, 0)
        if crop:
            arr = np.asarray(im.convert("L")); ys, xs = np.where(arr < 246)
            if len(xs):
                x0, x1 = max(xs.min() - pad, 0), min(xs.max() + pad, s.w); y0, y1 = max(ys.min() - pad, 0), min(ys.max() + pad, s.h)
                im = im.crop((x0, y0, x1, y1)); s.crop = (x0, y0)
        return im

    def cpx(s, p):
        x, y = s.px(p); return x - s.crop[0], y - s.crop[1]
