"""Small linear-elastic FEA used by the project analyses: gmsh tet10 mesh of the STEP geometry, scikit-fem P2 elements.

Units: N, mm, MPa, tonne/mm3. Small strain, isotropic, bonded where solids touch. FDM anisotropy is handled by the
material knock-down and by comparing stress with the weak (Z) strength, not by an orthotropic model.
"""
import gmsh, numpy as np, scipy.sparse as sp, scipy.sparse.linalg as spl
from skfem import MeshTet, MeshTet2, Basis, FacetBasis, ElementTetP2, ElementVector, BilinearForm, LinearForm, asm
from skfem.helpers import ddot, sym_grad, trace, eye, dot
try:
    from pypardiso import spsolve as solve_
except Exception:
    solve_ = spl.spsolve
G = 9810.0  # mm/s2

def mesh_step(files, h, hmin=None, curv=8):
    """files: list of STEP paths (one material tag per file). Touching solids are fused to a conformal mesh."""
    gmsh.initialize(); gmsh.option.setNumber("General.Terminal", 0); gmsh.model.add("m")
    owner = []
    for i, f in enumerate(files):
        for d in gmsh.model.occ.importShapes(str(f)):
            if d[0] == 3: owner.append((d, i))
    if len(owner) > 1:
        _, mp = gmsh.model.occ.fragment([owner[0][0]], [o[0] for o in owner[1:]])
        vol_mat = {}
        for (o, i), out in zip(owner, mp):
            for d in out: vol_mat[d[1]] = i
    else: vol_mat = {owner[0][0][1]: owner[0][1]}
    gmsh.model.occ.synchronize()
    gmsh.option.setNumber("Mesh.MeshSizeMax", h); gmsh.option.setNumber("Mesh.MeshSizeMin", hmin or h/6)
    gmsh.option.setNumber("Mesh.MeshSizeFromCurvature", curv); gmsh.option.setNumber("Mesh.Algorithm3D", 10); gmsh.option.setNumber("General.NumThreads", 6)
    gmsh.model.mesh.generate(3); gmsh.model.mesh.optimize("Netgen")
    tags, xyz, _ = gmsh.model.mesh.getNodes(); idx = np.zeros(int(tags.max())+1, int); idx[tags.astype(int)] = np.arange(len(tags)); xyz = xyz.reshape(-1, 3)
    T, mat, q = [], [], []
    for d, t in gmsh.model.getEntities(3):
        ty, et, nt = gmsh.model.mesh.getElements(3, t)
        for a, e, n in zip(ty, et, nt):
            if a == 4:
                T.append(idx[n.astype(int)].reshape(-1, 4)); mat.append(np.full(len(e), vol_mat[t])); q.append(gmsh.model.mesh.getElementQualities(e, "gamma"))
    gmsh.finalize(); T = np.vstack(T); mat = np.concatenate(mat); q = np.concatenate(q)
    used = np.unique(T); re = np.full(len(xyz), -1); re[used] = np.arange(len(used))
    return MeshTet(xyz[used].T, re[T].T, sort_t=False), mat, dict(elements=len(mat), gamma_min=float(q.min()), gamma_mean=float(q.mean()))

class Model:
    def __init__(s, mesh, mat, props):
        """props[i] = (E MPa, nu, rho tonne/mm3)"""
        s.m, s.mat = mesh, mat; s.b = Basis(mesh, ElementVector(ElementTetP2())); P = np.array(props, float)[mat]
        E, nu, s.rho = P[:, 0], P[:, 1], P[:, 2]; s.lam = E*nu/(1+nu)/(1-2*nu); s.mu = E/2/(1+nu)
        n = s.b.X.shape[1]; s.f = lambda v: np.repeat(v[:, None], n, 1)
        @BilinearForm
        def k(u, v, w): e = sym_grad(u); return w.la*trace(e)*trace(sym_grad(v))+2*w.mu*ddot(e, sym_grad(v))
        @BilinearForm
        def mm(u, v, w): return w.rho*dot(u, v)
        s.K = asm(k, s.b, la=s.f(s.lam), mu=s.f(s.mu)).tocsc(); s.M = asm(mm, s.b, rho=s.f(s.rho)).tocsc(); s.F = np.zeros(s.K.shape[0]); s.fix = np.zeros(0, int)
    def facets(s, fn):
        c = s.m.p[:, s.m.facets].mean(1); bf = s.m.boundary_facets(); return bf[fn(*c[:, bf])]
    def clamp(s, fn, comps=(0, 1, 2)):
        d = s.b.get_dofs(s.facets(fn)); s.fix = np.union1d(s.fix, np.concatenate([d.all([f"u^{i+1}"]) for i in comps])); return s
    def _force(s, F, fn=None, ids=None):
        """total force vector F spread uniformly over the selected facets"""
        F = np.array(F, float); ids = s.facets(fn) if ids is None else ids; assert len(ids), "no load facets"
        fb = FacetBasis(s.m, s.b.elem, facets=ids); A = fb.dx.sum(); t = F/A
        return asm(LinearForm(lambda v, w: t[0]*v[0]+t[1]*v[1]+t[2]*v[2]), fb), A
    def force(s, F, fn): f, A = s._force(F, fn); s.F += f; s.area = A; return s
    def gravity(s, g): g = np.array(g, float); s.F += asm(LinearForm(lambda v, w: w.rho*(g[0]*v[0]+g[1]*v[1]+g[2]*v[2])), s.b, rho=s.f(s.rho)); return s
    def solve(s):
        n = len(s.F); fr = np.setdiff1d(np.arange(n), s.fix); u = np.zeros(n); u[fr] = solve_(s.K[fr][:, fr].tocsr(), s.F[fr]); s.u = u
        r = s.K@u-s.F; s.residual = float(np.linalg.norm(r[fr])/max(np.linalg.norm(s.F), 1e-30)); R = np.zeros(3)
        for i in range(3): R[i] = r[np.intersect1d(s.fix, s.b.get_dofs(elements=True).all([f"u^{i+1}"]))].sum()
        s.R = R; s.Fsum = np.array([s.F[s.b.get_dofs(elements=True).all([f"u^{i+1}"])].sum() for i in range(3)])
        s.nod = u[s.b.nodal_dofs]; return s
    def stress(s):
        """centroid stress per element: von Mises, first principal"""
        w = s.b.interpolate(s.u); e = np.array(sym_grad(w)); e = (e*s.b.dx).sum(-1)/s.b.dx.sum(-1); tr = e[0, 0]+e[1, 1]+e[2, 2]
        S = 2*s.mu*e; 
        for i in range(3): S[i, i] += s.lam*tr
        d = S-np.eye(3)[:, :, None]*(S[0, 0]+S[1, 1]+S[2, 2])/3; s.S = S
        s.vm = np.sqrt(1.5*(d*d).sum((0, 1))); s.p1 = np.linalg.eigvalsh(S.transpose(2, 0, 1))[:, -1]; s.cen = s.m.p[:, s.m.t].mean(1); s.vol = s.b.dx.sum(-1); return s
    def peak(s, mats=None, away=None, pct=99.9):
        """max and volume-weighted percentile of von Mises over materials mats, leaving out region away(x,y,z)"""
        k = np.ones(len(s.vm), bool) if mats is None else np.isin(s.mat, mats)
        if away is not None: k &= ~away(*s.cen)
        o = np.argsort(s.vm[k]); v = s.vm[k][o]; c = np.cumsum(s.vol[k][o]); j = np.argmax(np.where(k, s.vm, -1))
        return dict(max=float(v[-1]), p999=float(v[np.searchsorted(c, pct/100*c[-1])]), at=[round(float(x), 1) for x in s.cen[:, j]], p1=float(s.p1[k].max()))
    def modes(s, n=6):
        fr = np.setdiff1d(np.arange(s.K.shape[0]), s.fix); K, M = s.K[fr][:, fr], s.M[fr][:, fr]
        try:
            import pypardiso; ps = pypardiso.PyPardisoSolver(); Kr = K.tocsr(); ps.factorize(Kr); op = spl.LinearOperator(K.shape, lambda x: ps.solve(Kr, np.asarray(x).reshape(-1, 1)).ravel())
        except Exception: op = None
        w, V = spl.eigsh(K, n, M, sigma=0, OPinv=op); s.V = np.zeros((s.K.shape[0], n)); s.V[fr] = V; s.freq = np.sqrt(np.abs(w))/2/np.pi
        P = np.zeros((3, n))
        for i in range(3):
            r = np.zeros(s.K.shape[0]); r[s.b.get_dofs(elements=True).all([f"u^{i+1}"])] = 1; P[i] = (V.T@(s.M@r)[fr])
        s.part = P**2/ (s.rho*s.b.dx.sum(-1)).sum(); return s
    def at(s, pt, u=None):
        i = np.argmin(((s.m.p.T-np.array(pt))**2).sum(1)); return (s.u if u is None else u)[s.b.nodal_dofs[:, i]]

def plot(s, field, path, title, unit, scale=0, view=(22, -60), vmax=None, hide=None):
    import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt; from mpl_toolkits.mplot3d.art3d import Poly3DCollection
    bf = s.m.boundary_facets(); el = s.m.f2t[0, bf]; 
    if hide is not None: k = ~np.isin(s.mat[el], hide); bf, el = bf[k], el[k]
    p = s.m.p+scale*(s.nod if hasattr(s, "nod") else 0); tri = p[:, s.m.facets[:, bf]].transpose(2, 1, 0); v = field[el]; vmax = vmax or np.percentile(v, 99.8)
    a = tri[:, 1]-tri[:, 0]; n = np.cross(a, tri[:, 2]-tri[:, 0]); n /= np.linalg.norm(n, axis=1)[:, None]+1e-12
    cm = plt.get_cmap("turbo")(np.clip(v/vmax, 0, 1)); sh = .72+.28*np.abs(n@np.array([.4, -.5, .77])); cm[:, :3] *= sh[:, None]
    f = plt.figure(figsize=(8.6, 6)); ax = f.add_subplot(projection="3d"); ax.add_collection3d(Poly3DCollection(tri, facecolors=cm, edgecolors="none"))
    lo, hi = tri.min((0, 1)), tri.max((0, 1)); ax.set(xlim=(lo[0], hi[0]), ylim=(lo[1], hi[1]), zlim=(lo[2], hi[2]), xlabel="X mm", ylabel="Y mm", zlabel="Z mm"); ax.set_box_aspect(hi-lo); ax.view_init(*view)
    ax.tick_params(labelsize=7); f.colorbar(plt.cm.ScalarMappable(plt.Normalize(0, vmax), "turbo"), ax=ax, shrink=.65, label=unit); ax.set_title(title, fontsize=10); f.savefig(path, dpi=130, bbox_inches="tight"); plt.close(f)
