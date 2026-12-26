"""Dựng cặp da mẫu bằng Blender headless (không cần mở Blender, không cần MCP).

    python -I model/build_bag.py assets

Xuất: bag.glb (mỗi lớp là một object có tên riêng, để scene.js bung/ráp được),
      grain-normal.png (vân da lặp liền mạch).
Đơn vị: 1 = 10 cm. Mặt trước hướng -Y trong Blender, tức +Z trong Three.js.
"""
import math
import os
import sys

import bpy  # phải đứng trước bmesh và mathutils
import bmesh
import numpy as np
from mathutils import Matrix, Vector

OUT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else "assets")

W, H, D = 3.2, 2.4, 0.95  # thân túi
T = 0.06                  # độ dày da
SEAM = 0.085              # đường chỉ cách mép

MATS = {}


def material(name, rgb, rough, metal=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*rgb, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    MATS[name] = m


# --- đường 2D ---------------------------------------------------------------

def fillet(corners, step=0.06):
    """Đa giác/đường gấp khúc [(x, y, r)] -> điểm dày, bo góc. Đóng kín nếu closed."""
    n = len(corners)
    out = []
    for i, (x, y, r) in enumerate(corners):
        p = Vector((x, y))
        a = Vector(corners[(i - 1) % n][:2]) - p
        b = Vector(corners[(i + 1) % n][:2]) - p
        if r <= 0:
            out.append(p)
            continue
        a.normalize(), b.normalize()
        half = a.angle(b) / 2
        d = r / math.tan(half)
        s, e = p + a * d, p + b * d
        c = p + (a + b).normalized() * (r / math.sin(half))
        a0 = math.atan2(*(s - c).yx)
        da = (math.atan2(*(e - c).yx) - a0 + math.pi) % (2 * math.pi) - math.pi
        k = max(4, int(abs(da) * r / step) + 1)
        out += [c + Vector((math.cos(a0 + da * j / k), math.sin(a0 + da * j / k))) * r for j in range(k + 1)]
    return out


class Path:
    """Tham số hoá theo độ dài cung."""

    def __init__(self, pts, closed=False):
        self.p = [Vector(q) for q in pts] + ([Vector(pts[0])] if closed else [])
        self.s = [0.0]
        for a, b in zip(self.p, self.p[1:]):
            self.s.append(self.s[-1] + (b - a).length)
        self.len = self.s[-1]

    def at(self, s):
        s = min(max(s, 0), self.len)
        i = min(int(np.searchsorted(self.s, s, side="right")) - 1, len(self.p) - 2)
        seg = self.s[i + 1] - self.s[i]
        return self.p[i].lerp(self.p[i + 1], (s - self.s[i]) / seg if seg else 0)

    def tan(self, s, e=0.03):
        return (self.at(s + e) - self.at(s - e)).normalized()


def rect(w, h, rb, rt, x=0, y=0):
    """Chữ nhật bo góc, ngược chiều kim đồng hồ, góc dưới rb, góc trên rt."""
    return [(x - w / 2, y, rb), (x + w / 2, y, rb), (x + w / 2, y + h, rt), (x - w / 2, y + h, rt)]


# --- tấm da có mép tròn, rãnh chỉ và độ phồng ---------------------------------

def capsule(bm, a, b, r, mat, uv):
    ax = b - a
    q = ax.to_track_quat("Z", "Y").to_matrix()
    rings = []
    L = ax.length
    for z, k in ((0, .35), (r * .6, 1), (L - r * .6, 1), (L, .35)):
        rings.append([bm.verts.new(a + q @ Vector((math.cos(t) * r * k, math.sin(t) * r * k, z)))
                      for t in (i * math.tau / 6 for i in range(6))])
    faces = [bm.faces.new((r0[i], r0[(i + 1) % 6], r1[(i + 1) % 6], r1[i]))
             for r0, r1 in zip(rings, rings[1:]) for i in range(6)]
    faces += [bm.faces.new(rings[0][::-1]), bm.faces.new(rings[-1])]
    for f in faces:
        f.material_index, f.smooth = mat, True


def panel(bm, corners, place, t=T, puff=0.0, mat=0, stitch=True, side=1, ribs=False):
    """corners: chữ nhật bo góc (u, v). place(u, v, n) -> điểm 3D, n dương là mặt ngoài.
    ribs: chia lưới ngang theo v, dùng cho tấm bị uốn dọc theo v (nắp, hông)."""
    uv = bm.loops.layers.uv.verify()
    ring0 = Path(fillet(corners), closed=True)
    n = int(ring0.len / 0.055)
    base = [ring0.at(ring0.len * i / n) for i in range(n)]
    nrm = []
    for i in range(n):
        d = ring0.tan(ring0.len * i / n)
        nrm.append(Vector((d.y, -d.x)))
    cx = sum(base, Vector((0, 0))) / n

    x0, x1 = min(c[0] for c in corners), max(c[0] for c in corners)
    y0, y1 = min(c[1] for c in corners), max(c[1] for c in corners)

    def inset(d):
        d = min(d, 0.42 * min(x1 - x0, y1 - y0))
        # chặn trong khung lùi vào d, để góc bo nhỏ hơn d không bị gấp nếp
        return [Vector((min(max(q.x, x0 + d), x1 - d), min(max(q.y, y0 + d), y1 - d)))
                for q in (p - m * d for p, m in zip(base, nrm))]

    def shrink(p, k):
        return Vector((cx.x + (p.x - cx.x) * k, p.y)) if ribs else cx + (p - cx) * k

    e = t / 2
    prof = []  # (vòng 2D, n, vật liệu của dải nối tới vòng kế tiếp)
    inner = inset(0.2)
    K = 12
    for k in range(0 if ribs else 1, K + 1):
        s = k / K
        prof.append(([shrink(p, s) for p in inner], e + 0.012, mat))
    groove = 0.016 if stitch else 0
    for d, z in ((0.13, 0.010), (SEAM + .02, 0.0), (SEAM, -groove), (SEAM - .02, 0.0), (0.035, 0.004)):
        prof.append((inset(d), e + z, mat))
    for a in (60, 30, 0, -30, -60, -90):
        a = math.radians(a)
        prof.append((inset(e * (1 - math.cos(a))), e * math.sin(a), side if a > -1.5 else mat))
    for k in range(K, -1 if ribs else 0, -2):
        prof.append(([shrink(p, k / K) for p in inner], -e, mat))

    hx, hy = max(abs(p.x - cx.x) for p in inner), max(abs(p.y - cx.y) for p in inner)

    def dome(p):
        return puff * max(0, 1 - abs((p.x - cx.x) / hx) ** 3) * max(0, 1 - abs((p.y - cx.y) / hy) ** 3)

    rows = []
    for pts, z, m in prof:
        rows.append(([bm.verts.new(place(p.x, p.y, z + dome(p) if z >= e + 0.012 else z)) for p in pts], pts, m))

    def face(vs, uvs, m):
        f = bm.faces.new(vs)
        f.material_index, f.smooth = m, True
        for lp, c in zip(f.loops, uvs):
            lp[uv].uv = c

    for (a, pa, m), (b, pb, _) in zip(rows, rows[1:]):
        for i in range(n):
            j = (i + 1) % n
            flat_sliver = abs((pb[j] - pa[i]).cross(pa[j] - pb[i])) < 1e-6
            if flat_sliver and m == mat:  # các điểm dồn về một đường: mặt rỗng, chỉ làm hỏng pháp tuyến
                continue
            face((a[i], b[i], b[j], a[j]), (pa[i], pb[i], pb[j], pa[j]), m)
    for row, flip in () if ribs else ((rows[0], False), (rows[-1], True)):
        c = bm.verts.new(place(cx.x, cx.y, -e if flip else e + 0.012 + puff))
        for i in range(n):
            j = (i + 1) % n
            tri, tuv = [c, row[0][i], row[0][j]], [cx, row[1][i], row[1][j]]
            face(tri[::-1] if flip else tri, tuv[::-1] if flip else tuv, mat)

    if stitch:
        sp = Path(inset(SEAM), closed=True)
        k = int(sp.len / 0.105)
        for i in range(k):
            s = sp.len * i / k
            a, b = sp.at(s), sp.at(s + 0.07)
            capsule(bm, place(a.x, a.y, e + 0.004), place(b.x, b.y, e + 0.004), 0.0145, 2, uv)


def flat(y0, facing=-1):
    return lambda u, v, n: Vector((u * -facing, y0 + facing * n, v))


def along(path2, make):
    """Uốn tấm theo path2; make(p, normal, u, n) -> 3D. v chạy dọc path."""
    def f(u, v, n):
        d = path2.tan(v)
        return make(path2.at(v), Vector((d.y, -d.x)), u, n)
    return f


def tube(bm, pts, radius, mat, seg=20, closed=False):
    uv = bm.loops.layers.uv.verify()
    rings, L = [], 0
    m = len(pts)
    up = None
    for i, p in enumerate(pts):
        a, b = pts[(i - 1) % m] if closed or i else pts[0], pts[(i + 1) % m] if closed or i < m - 1 else pts[-1]
        d = (b - a).normalized()
        up = (up - d * up.dot(d)).normalized() if up else d.orthogonal().normalized()
        side = d.cross(up)
        r = radius(i / (m - 1)) if callable(radius) else radius
        rings.append(([bm.verts.new(p + (up * math.cos(t) + side * math.sin(t)) * r)
                       for t in (j * math.tau / seg for j in range(seg))], L))
        L += (pts[(i + 1) % m] - p).length
    for (a, la), (b, lb) in list(zip(rings, rings[1:])) + ([(rings[-1], (rings[0][0], L))] if closed else []):
        for j in range(seg):
            k = (j + 1) % seg
            f = bm.faces.new((a[j], a[k], b[k], b[j]))
            f.material_index, f.smooth = mat, True
            for lp, c in zip(f.loops, ((j / seg * .5, la), ((j + 1) / seg * .5, la), ((j + 1) / seg * .5, lb), (j / seg * .5, lb))):
                lp[uv].uv = c
    if not closed:
        for r, fl in ((rings[0][0], True), (rings[-1][0], False)):
            f = bm.faces.new(r[::-1] if fl else r)
            f.material_index = mat


def obj(name, build):
    bm = bmesh.new()
    bm.loops.layers.uv.new("UVMap")
    build(bm)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bmesh.ops.dissolve_degenerate(bm, dist=1e-5, edges=bm.edges)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for m in ("leather", "edge", "thread", "brass", "lining"):
        me.materials.append(MATS[m])
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    return o


# --- vân da ------------------------------------------------------------------

def grain(path, n=1024, cells=46, seed=7):
    """Voronoi lặp liền mạch: mỗi ô là một hạt da, khe giữa hai ô là rãnh."""
    rng = np.random.default_rng(seed)
    g = (np.stack(np.meshgrid(np.arange(cells), np.arange(cells), indexing="ij"), -1) + rng.random((cells, cells, 2)) * .9)
    yy, xx = np.meshgrid(np.arange(n), np.arange(n), indexing="ij")
    p = np.stack([yy, xx], -1) * cells / n
    ij = p.astype(int)
    d1 = np.full((n, n), 9.0)
    d2 = d1.copy()
    for a in (-2, -1, 0, 1, 2):
        for b in (-2, -1, 0, 1, 2):
            c = ij + (a, b)
            q = g[c[..., 0] % cells, c[..., 1] % cells] + (c - c % cells)
            d = np.hypot(*np.moveaxis(p - q, -1, 0))
            d2 = np.where(d < d1, d1, np.minimum(d2, d))
            d1 = np.minimum(d1, d)
    h = np.clip((d2 - d1) * 2.2, 0, 1) ** .55
    for _ in range(3):
        h = (h + np.roll(h, 1, 0) + np.roll(h, -1, 0) + np.roll(h, 1, 1) + np.roll(h, -1, 1)) / 5
    s = 2.6
    nx = (np.roll(h, 1, 1) - np.roll(h, -1, 1)) * s
    ny = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * s
    v = np.stack([nx, ny, np.ones_like(h)], -1)
    v = v / np.linalg.norm(v, axis=-1, keepdims=True) * .5 + .5
    img = bpy.data.images.new("grain", n, n, alpha=False)
    img.colorspace_settings.name = "Non-Color"
    img.pixels = np.concatenate([v[::-1], np.ones((n, n, 1))], -1).astype(np.float32).ravel()
    img.filepath_raw, img.file_format = path, "PNG"
    img.save()


# --- các lớp của túi ----------------------------------------------------------

def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    material("leather", (0.42, 0.17, 0.055), 0.5)
    material("edge", (0.13, 0.045, 0.02), 0.45)
    material("thread", (0.80, 0.62, 0.36), 0.8)
    material("brass", (0.78, 0.56, 0.25), 0.28, 1)
    material("lining", (0.028, 0.107, 0.069), 0.9)

    body = rect(W, H, 0.45, 0.14)
    yF, yB = -D / 2, D / 2

    obj("back", lambda bm: panel(bm, body, flat(yB, +1), puff=0.03))
    obj("front", lambda bm: panel(bm, body, flat(yF, -1), puff=0.05))

    # hông + đáy: một dải da chạy chữ U
    def u_strip(inset, mat, stitch, t, width):
        w, r = W - 2 * inset, 0.45 - inset
        pts = fillet([(-w / 2, H - .04, 0), (-w / 2, inset, r), (w / 2, inset, r), (w / 2, H - .04, 0)])
        pa = Path(pts)
        return [(-width / 2, 0, .02), (width / 2, 0, .02), (width / 2, pa.len, .02), (-width / 2, pa.len, .02)], \
            along(pa, lambda p, m, u, n: Vector((p.x + m.x * n, u, p.y + m.y * n))), mat, stitch, t

    def strip(bm, *a):
        c, pl, mat, st, t = u_strip(*a)
        panel(bm, c, pl, t=t, mat=mat, stitch=st, ribs=True, side=4 if mat == 4 else 1)

    obj("gusset", lambda bm: strip(bm, 0.05, 0, False, 0.05, D - T))

    def lining(bm):
        strip(bm, 0.14, 4, False, 0.03, D - .2)
        inner = rect(W - .3, H - .2, 0.32, 0.06, y=.14)
        for y, f in ((yB - .1, 1), (0.0, -1)):  # lưng và vách giữa: hai khoang
            panel(bm, inner, flat(y, f), t=0.03, mat=4, stitch=False, side=4)
        # ngăn nhỏ viền da trên vách giữa
        panel(bm, rect(1.7, 1.0, .12, .06, y=.75), flat(-.045, -1), t=0.05, puff=.03, mat=4, stitch=True, side=4)
        panel(bm, rect(1.74, .2, .06, .06, y=1.68), flat(-.06, -1), t=0.04, mat=0, stitch=False)
    obj("lining", lining)

    def pocket(bm):
        panel(bm, rect(2.45, 1.45, .32, .1, y=.24), flat(yF - .15, -1), t=0.2, puff=.05, side=0)
    obj("pocket", pocket)

    # nắp: một tấm vắt từ lưng qua miệng túi xuống mặt trước
    yf = yF - .36
    prof = Path(fillet([(yB + .075, H - .62, 0), (yB + .075, H + .13, .24), (yf, H + .13, .30), (yf - .02, .92, 0)]))
    wf = W + .06
    hang = along(prof, lambda p, m, u, n: Vector((-u, p.x + m.x * n, p.y + m.y * n)))

    def flap(bm):
        panel(bm, [(-wf / 2, 0, .1), (wf / 2, 0, .1), (wf / 2, prof.len, .62), (-wf / 2, prof.len, .62)], hang, ribs=True)
        # lưỡi khoá + khoá xoay
        zc, y = 1.12, yf - .055
        panel(bm, rect(.62, .86, .29, .16, y=zc - .4), flat(y, -1), t=.06, puff=.015)
        ov = [Vector((math.cos(a) * .19, 0, math.sin(a) * .13)) for a in (i * math.tau / 40 for i in range(40))]
        c = Vector((0, y - .06, zc - .06))
        tube(bm, [c + p for p in ov], .034, 3, seg=12, closed=True)
        plate = bmesh.ops.create_cone(bm, cap_ends=True, segments=40, radius1=.18, radius2=.165, depth=.03,
                                      matrix=Matrix.Translation(c) @ Matrix.Rotation(math.pi / 2, 4, "X") @ Matrix.Diagonal((1, .68, 1, 1)))
        knob = bmesh.ops.create_uvsphere(bm, u_segments=24, v_segments=14, radius=1,
                                         matrix=Matrix.Translation(c + Vector((0, -.075, 0))) @ Matrix.Diagonal((.042, .06, .105, 1)))
        for g in (plate, knob):
            for f in {f for v in g["verts"] for f in v.link_faces}:
                f.material_index, f.smooth = 3, g is knob
    obj("flap", flap)

    def handle(bm):
        z0, yc = H + .17, (yB + yf) / 2 + .04
        arch = [Vector((.74 * math.copysign(abs(math.cos(a)) ** .62, math.cos(a)), yc, z0 + .1 + .62 * math.sin(a) ** .8))
                for a in (math.pi * i / 48 for i in range(49))]
        tube(bm, arch, lambda s: .06 + .045 * math.sin(math.pi * s) ** .5, 0)
        for sx in (-1, 1):
            c = Vector((sx * .74, yc, z0 + .075))
            tube(bm, [c + Vector((0, math.cos(a) * .115, math.sin(a) * .115)) for a in (i * math.tau / 32 for i in range(32))],
                 .026, 3, seg=10, closed=True)
            panel(bm, rect(.5, .34, .1, .1, x=0, y=-.17),
                  lambda u, v, n, sx=sx: Vector((sx * .86 + u, yc + v, z0 - .02 + n)), t=.05)
    obj("handle", handle)

    os.makedirs(OUT, exist_ok=True)
    grain(os.path.join(OUT, "grain-normal.png"))
    bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, "bag.glb"), export_format="GLB", export_yup=True,
                              export_apply=True, export_animations=False)
    for o in bpy.context.scene.objects:
        print(o.name, len(o.data.polygons), [round(v, 2) for v in o.dimensions])


main()
