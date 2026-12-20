"""Sculpteur 3D v7 (« AAA Creature Artist / Master Sculpt ») — 100 % Blender bpy headless.

Saut qualitatif majeur de studio créature (style Monster Hunter / cinéma d'animation) :
1. **Couleurs de sommet anatomiques & Occlusion Ambiante géométrique (AO + Cavité)** :
   chaque maillage reçoit un attribut `Col` (`COLOR_0` natif glTF 2.0 + Cycles) calculé par
   courbure laplacienne multi-passes (creux musculaires, orbites, narines, rainures d'armure,
   anneaux de cornes assombris) + gradients anatomiques organiques (cœur incandescent du
   plastron ventral → bords carbonisés ; membranes d'ailes à bordure cuir sombre → centre
   translucide lumineux ; racines de cornes et griffes ombrées).
2. **Tête de dragon héroïque ultra-détaillée (`voxel_size=0.017`, +16 % prestance)** :
   crâne haut ciselé, orbites concaves profondes, paupières blindées en V féroces, narines
   sculptées avec ailes nasales, prémaxillaire crochu, plaques blindées sur l'arête nasale,
   cornes supra-orbitales, barbiches osseuses sous le menton, double rangée de lames de joues
   en éventail, grandes cornes en lyre profondément annelées (transport parallèle zéro torsion),
   bois de cerf ramifiés, couronne de cristal ou doubles oreilles félines larges.
3. **Armure superposée nette (`Body_Armor`) séparée du Voxel Remesh** :
   épaulières en plaques d'obsidienne biseautées à étages, brassards d'avant-bras blindés avec
   éperons de coude, plaques de cuisse & genouillères, écailles dorsales acérées — bords nets
   jamais fondus par le lissage organique !
4. **Anatomie musculaire réaliste & pattes de prédateur sculptées** :
   cage thoracique cintrée, taille athlétique, trapèzes, deltoïdes, biceps/triceps, tendons
   du jarret, grosses pattes plantées à `z = 0` avec phalanges articulées, ergot arrière et
   grosses griffes courbes gainées.
5. **Ailes cathédrale / givre / furtives / célestes à vraie anatomie chiroptère** :
   bras musculaire épais + éperon de coude + **propatagium** (membrane tendue devant le bras) +
   articulation du poignet blindée + double griffe de pouce + 4 phalanges galbées à nœuds
   articulaires + membranes aérodynamiques sans aucun pli croisé.
6. **4 archétypes radicalement distincts** (`western_drake`, `wyvern_predator`,
   `night_stalker`, `storm_serpent`), armature 30 os, 7 animations NLA, UV propres,
   export `.glb` + rendu Cycles AgX dénoisé studio.
"""

from __future__ import annotations

import math
import os
from dataclasses import dataclass, replace
from typing import Dict, List, Sequence, Tuple

import bpy
import bmesh
from mathutils import Euler, Matrix, Vector

Vec3 = Tuple[float, float, float]


@dataclass
class ArchetypeConfig:
    name: str
    quadruped: bool = True
    stance: str = "heroic"  # "heroic" | "wyvern" | "prowl" | "regal"
    horn_style: str = "royal"  # "royal" | "crystal" | "fury" | "antler"
    tail_fin: str = "spade"  # "spade" | "blade" | "twin_fins" | "celestial"
    cheek_frills: bool = True
    shoulder_armor: bool = True
    glow_belly: bool = True
    dorsal_sail: bool = False
    wing_scale: float = 1.0
    eye_scale: float = 1.0
    hide_rgb: Tuple[float, float, float] = (0.032, 0.032, 0.038)
    armor_rgb: Tuple[float, float, float] = (0.022, 0.023, 0.030)
    belly_rgb: Tuple[float, float, float] = (0.92, 0.16, 0.01)
    membrane_rgb: Tuple[float, float, float] = (0.22, 0.042, 0.030)
    horn_rgb: Tuple[float, float, float] = (0.36, 0.11, 0.085)
    eye_rgb: Tuple[float, float, float] = (1.0, 0.56, 0.02)
    emissive_rgb: Tuple[float, float, float] = (1.0, 0.20, 0.01)


ARCHETYPES: Dict[str, ArchetypeConfig] = {
    "western_drake": ArchetypeConfig(
        name="western_drake",
        quadruped=True,
        stance="heroic",
        horn_style="royal",
        tail_fin="spade",
        cheek_frills=True,
        shoulder_armor=True,
        glow_belly=True,
        dorsal_sail=False,
        wing_scale=1.12,
        eye_scale=1.08,
        hide_rgb=(0.032, 0.030, 0.036),
        armor_rgb=(0.020, 0.020, 0.026),
        belly_rgb=(0.94, 0.17, 0.012),
        membrane_rgb=(0.24, 0.048, 0.032),
        horn_rgb=(0.38, 0.12, 0.09),
        eye_rgb=(1.0, 0.54, 0.02),
        emissive_rgb=(1.0, 0.18, 0.01),
    ),
    "wyvern_predator": ArchetypeConfig(
        name="wyvern_predator",
        quadruped=True,
        stance="wyvern",
        horn_style="crystal",
        tail_fin="blade",
        cheek_frills=True,
        shoulder_armor=False,
        glow_belly=False,
        dorsal_sail=False,
        wing_scale=1.16,
        eye_scale=1.10,
        hide_rgb=(0.68, 0.84, 0.94),
        armor_rgb=(0.50, 0.76, 0.92),
        belly_rgb=(0.48, 0.74, 0.90),
        membrane_rgb=(0.44, 0.84, 1.0),
        horn_rgb=(0.74, 0.95, 1.0),
        eye_rgb=(0.08, 0.88, 1.0),
        emissive_rgb=(0.28, 0.86, 1.0),
    ),
    "night_stalker": ArchetypeConfig(
        name="night_stalker",
        quadruped=True,
        stance="prowl",
        horn_style="fury",
        tail_fin="twin_fins",
        cheek_frills=True,
        shoulder_armor=False,
        glow_belly=False,
        dorsal_sail=False,
        wing_scale=1.18,
        eye_scale=1.28,
        hide_rgb=(0.022, 0.024, 0.030),
        armor_rgb=(0.015, 0.017, 0.022),
        belly_rgb=(0.034, 0.038, 0.048),
        membrane_rgb=(0.030, 0.034, 0.044),
        horn_rgb=(0.030, 0.034, 0.044),
        eye_rgb=(0.08, 1.0, 0.24),
        emissive_rgb=(0.10, 0.96, 0.28),
    ),
    "storm_serpent": ArchetypeConfig(
        name="storm_serpent",
        quadruped=True,
        stance="regal",
        horn_style="antler",
        tail_fin="celestial",
        cheek_frills=True,
        shoulder_armor=True,
        glow_belly=True,
        dorsal_sail=True,
        wing_scale=1.18,
        eye_scale=1.08,
        hide_rgb=(0.055, 0.10, 0.30),
        armor_rgb=(0.040, 0.075, 0.24),
        belly_rgb=(0.88, 0.58, 0.11),
        membrane_rgb=(0.16, 0.32, 0.84),
        horn_rgb=(0.88, 0.78, 0.48),
        eye_rgb=(0.24, 0.88, 1.0),
        emissive_rgb=(0.96, 0.66, 0.14),
    ),
    "armored_behemoth": ArchetypeConfig(
        name="armored_behemoth",
        quadruped=True,
        stance="behemoth",
        horn_style="ram",
        tail_fin="mace",
        cheek_frills=True,
        shoulder_armor=True,
        glow_belly=False,
        dorsal_sail=False,
        wing_scale=1.02,
        eye_scale=0.98,
        hide_rgb=(0.26, 0.14, 0.08),
        armor_rgb=(0.14, 0.12, 0.11),
        belly_rgb=(0.48, 0.26, 0.12),
        membrane_rgb=(0.30, 0.15, 0.09),
        horn_rgb=(0.22, 0.20, 0.18),
        eye_rgb=(1.0, 0.56, 0.14),
        emissive_rgb=(0.90, 0.38, 0.08),
    ),
    "aquatic_leviathan": ArchetypeConfig(
        name="aquatic_leviathan",
        quadruped=True,
        stance="regal",
        horn_style="fin",
        tail_fin="mermaid",
        cheek_frills=True,
        shoulder_armor=False,
        glow_belly=False,
        dorsal_sail=True,
        wing_scale=1.14,
        eye_scale=1.12,
        hide_rgb=(0.08, 0.34, 0.38),
        armor_rgb=(0.05, 0.24, 0.28),
        belly_rgb=(0.42, 0.78, 0.72),
        membrane_rgb=(0.24, 0.74, 0.70),
        horn_rgb=(0.84, 0.80, 0.68),
        eye_rgb=(0.28, 1.0, 0.90),
        emissive_rgb=(0.18, 0.92, 0.84),
    ),
}


# ---------------------------------------------------------------------------
# Utilitaires géométriques, transport parallèle & peinture Vertex AO / Cavité
# ---------------------------------------------------------------------------

def _clamp(x: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return lo if x < lo else (hi if x > hi else x)


def _catmull_rom(pts: Sequence[Vector], samples: int) -> List[Vector]:
    if len(pts) < 2:
        return list(pts)
    ext = [pts[0] + (pts[0] - pts[1])] + list(pts) + [pts[-1] + (pts[-1] - pts[-2])]
    out: List[Vector] = []
    segs = len(pts) - 1
    for i in range(samples):
        u = i / max(1, samples - 1) * segs
        idx = min(int(u), segs - 1)
        t = u - idx
        p0, p1, p2, p3 = ext[idx], ext[idx + 1], ext[idx + 2], ext[idx + 3]
        t2, t3 = t * t, t * t * t
        out.append(
            0.5
            * (
                (2 * p1)
                + (-p0 + p2) * t
                + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2
                + (-p0 + 3 * p1 - 3 * p2 + p3) * t3
            )
        )
    return out


def _tangent_at(pts: Sequence[Vector], i: int) -> Vector:
    if i == 0:
        t = pts[1] - pts[0]
    elif i == len(pts) - 1:
        t = pts[-1] - pts[-2]
    else:
        t = pts[i + 1] - pts[i - 1]
    return t.normalized() if t.length > 1e-6 else Vector((0, -1, 0))


def _frame_at(pts: Sequence[Vector], i: int, up_hint: Vector = Vector((0, 0, 1))) -> Tuple[Vector, Vector, Vector]:
    t = _tangent_at(pts, i)
    right = t.cross(up_hint)
    if right.length < 1e-4:
        alt = Vector((1, 0, 0)) if abs(t.x) < 0.8 else Vector((0, 1, 0))
        right = t.cross(alt)
    right.normalize()
    up = right.cross(t).normalized()
    return t, right, up


def _parallel_transport_frames(
    pts: Sequence[Vector],
    up_hint: Vector = Vector((0, 0, 1)),
) -> List[Tuple[Vector, Vector, Vector]]:
    frames: List[Tuple[Vector, Vector, Vector]] = []
    t0, r0, u0 = _frame_at(pts, 0, up_hint)
    frames.append((t0, r0, u0))
    prev_r = r0
    for i in range(1, len(pts)):
        ti = _tangent_at(pts, i)
        ri = prev_r - ti * prev_r.dot(ti)
        if ri.length < 1e-5:
            _, ri, _ = _frame_at(pts, i, up_hint)
        else:
            ri.normalize()
        ui = ri.cross(ti).normalized()
        frames.append((ti, ri, ui))
        prev_r = ri
    return frames


def _add_ellipsoid(
    bm: bmesh.types.BMesh,
    center: Vector,
    radii: Vec3,
    rot_euler: Vec3 = (0.0, 0.0, 0.0),
    u_seg: int = 16,
    v_seg: int = 10,
) -> None:
    mat = (
        Matrix.Translation(center)
        @ Euler(rot_euler, "XYZ").to_matrix().to_4x4()
        @ Matrix.Diagonal((radii[0], radii[1], radii[2], 1.0))
    )
    bmesh.ops.create_uvsphere(bm, u_segments=u_seg, v_segments=v_seg, radius=1.0, matrix=mat)


def _add_armor_plate(
    bm: bmesh.types.BMesh,
    center: Vector,
    dims: Vec3,
    rot_euler: Vec3 = (0.0, 0.0, 0.0),
    taper_top: float = 0.72,
    ridge_lift: float = 0.18,
    point_front: float = 0.22,
) -> None:
    """Plaque d'armure draconique hexagonale ciselée avec arête centrale & biseau tranchant."""
    hx, hy, hz = dims[0] * 0.5, dims[1] * 0.5, dims[2] * 0.5
    tt = taper_top
    pf = hy * point_front
    local_pts = [
        # Base (ancrée sur le muscle)
        Vector((0.0, -hy - pf, -hz)),
        Vector((hx, -hy * 0.45, -hz)),
        Vector((hx * 0.92, hy * 0.65, -hz)),
        Vector((0.0, hy + pf * 0.5, -hz)),
        Vector((-hx * 0.92, hy * 0.65, -hz)),
        Vector((-hx, -hy * 0.45, -hz)),
        # Dessus biseauté + arête faîtière
        Vector((0.0, (-hy - pf) * tt, hz)),
        Vector((hx * tt, -hy * 0.45 * tt, hz * 0.72)),
        Vector((hx * 0.92 * tt, hy * 0.65 * tt, hz * 0.72)),
        Vector((0.0, (hy + pf * 0.5) * tt, hz)),
        Vector((-hx * 0.92 * tt, hy * 0.65 * tt, hz * 0.72)),
        Vector((-hx * tt, -hy * 0.45 * tt, hz * 0.72)),
        # Sommet central (crête d'armure)
        Vector((0.0, 0.0, hz * (1.0 + ridge_lift))),
    ]
    mat = Matrix.Translation(center) @ Euler(rot_euler, "XYZ").to_matrix().to_4x4()
    vs = [bm.verts.new(mat @ p) for p in local_pts]
    # Bords latéraux biseautés
    for k in range(6):
        kn = (k + 1) % 6
        try:
            bm.faces.new((vs[k], vs[kn], vs[6 + kn], vs[6 + k]))
        except ValueError:
            pass
    # Dessus facetté convergent vers l'arête centrale
    for k in range(6):
        kn = (k + 1) % 6
        try:
            bm.faces.new((vs[6 + k], vs[6 + kn], vs[12]))
        except ValueError:
            pass
    # Dessous fermé
    try:
        bm.faces.new((vs[0], vs[5], vs[4], vs[3], vs[2], vs[1]))
    except ValueError:
        pass


def _loft_rings(
    bm: bmesh.types.BMesh,
    rings: List[List[Vector]],
    cap_start: bool = True,
    cap_end: bool = True,
    u_repeat: float = 3.0,
    v_repeat: float = 1.0,
) -> None:
    if len(rings) < 2:
        return
    uv_layer = bm.loops.layers.uv.verify()
    n_rings = len(rings)
    n_seg = len(rings[0])
    bm_rings = [[bm.verts.new(p) for p in r] for r in rings]
    for i in range(n_rings - 1):
        u0 = (i / (n_rings - 1)) * u_repeat
        u1 = ((i + 1) / (n_rings - 1)) * u_repeat
        r0, r1 = bm_rings[i], bm_rings[i + 1]
        for j in range(n_seg):
            jn = (j + 1) % n_seg
            v0 = (j / n_seg) * v_repeat
            v1 = ((j + 1) / n_seg) * v_repeat
            try:
                f = bm.faces.new((r0[j], r0[jn], r1[jn], r1[j]))
                for loop, uv in zip(f.loops, [(u0, v0), (u0, v1), (u1, v1), (u1, v0)]):
                    loop[uv_layer].uv = uv
            except ValueError:
                pass
    if cap_start:
        vc = bm.verts.new(sum(rings[0], Vector()) / n_seg)
        for j in range(n_seg):
            try:
                bm.faces.new((vc, bm_rings[0][(j + 1) % n_seg], bm_rings[0][j]))
            except ValueError:
                pass
    if cap_end:
        vc = bm.verts.new(sum(rings[-1], Vector()) / n_seg)
        for j in range(n_seg):
            try:
                bm.faces.new((vc, bm_rings[-1][j], bm_rings[-1][(j + 1) % n_seg]))
            except ValueError:
                pass


def _build_tapered_tube(
    bm: bmesh.types.BMesh,
    pts: Sequence[Vector],
    radii: Sequence[Tuple[float, float]],
    n_seg: int = 12,
    up_hint: Vector = Vector((0, 0, 1)),
    u_repeat: float = 1.8,
) -> None:
    frames = _parallel_transport_frames(pts, up_hint)
    rings: List[List[Vector]] = []
    for i, p in enumerate(pts):
        _, right, up = frames[i]
        rx, rz = radii[i]
        ring = [
            p + right * (math.sin(2 * math.pi * k / n_seg) * rx) + up * (math.cos(2 * math.pi * k / n_seg) * rz)
            for k in range(n_seg)
        ]
        rings.append(ring)
    _loft_rings(bm, rings, cap_start=True, cap_end=True, u_repeat=u_repeat)


def _add_capsule(
    bm: bmesh.types.BMesh,
    p0: Vector,
    p1: Vector,
    r0: float,
    r1: float,
    r_mid_bulge: float = 1.08,
    steps: int = 7,
    n_seg: int = 14,
) -> None:
    pts = [p0.lerp(p1, i / (steps - 1)) for i in range(steps)]
    radii = []
    for i in range(steps):
        u = i / (steps - 1)
        base = r0 * (1 - u) + r1 * u
        bulge = 1.0 + (r_mid_bulge - 1.0) * math.sin(u * math.pi)
        radii.append((base * bulge, base * bulge))
    _build_tapered_tube(bm, pts, radii, n_seg=n_seg)
    _add_ellipsoid(bm, p0, (r0 * 1.02, r0 * 1.02, r0 * 1.02), u_seg=12, v_seg=8)
    _add_ellipsoid(bm, p1, (r1 * 1.02, r1 * 1.02, r1 * 1.02), u_seg=12, v_seg=8)


def _add_spline_horn(
    bm: bmesh.types.BMesh,
    ctrl_pts: Sequence[Vector],
    r_base: float,
    r_tip: float = 0.012,
    samples: int = 24,
    n_seg: int = 14,
    flatten_x: float = 1.0,
    ribbed: bool = True,
    rib_freq: float = 20.0,
    root_flare: float = 1.24,
) -> None:
    """Corne sculptée haute définition à anneaux de croissance organiques en dents de scie."""
    pts = _catmull_rom(ctrl_pts, samples)
    radii: List[Tuple[float, float]] = []
    for i in range(samples):
        u = i / (samples - 1)
        flare = 1.0 + (root_flare - 1.0) * math.exp(-u * 12.0)
        r = (r_base * ((1.0 - u) ** 0.70) + r_tip * u) * flare
        if ribbed and u < 0.88:
            # Anneaux organiques asymétriques (plus nets que de simples sinusoïdes)
            phase = (u * rib_freq) % 1.0
            rib = 1.0 + 0.13 * (math.sin(phase * math.pi) ** 1.6 - 0.35)
        else:
            rib = 1.0
        radii.append((r * flatten_x * rib, r * rib))
    _build_tapered_tube(bm, pts, radii, n_seg=n_seg, up_hint=Vector((0, 1, 0)), u_repeat=2.6)


def _add_blade_fin(
    bm: bmesh.types.BMesh,
    base: Vector,
    tip: Vector,
    back_dir: Vector,
    base_width: float,
    thickness: float,
) -> None:
    axis = tip - base
    if axis.length < 1e-4:
        return
    d = axis.normalized()
    b = back_dir.normalized()
    side = d.cross(b)
    if side.length < 1e-4:
        side = Vector((1, 0, 0))
    else:
        side.normalize()
    mid = base.lerp(tip, 0.46) + b * (base_width * 0.22)

    p_front = base - b * (base_width * 0.48)
    p_back = base + b * (base_width * 0.68)
    vf = bm.verts.new(p_front)
    vb = bm.verts.new(p_back)
    vl = bm.verts.new(base + side * (thickness * 1.15))
    vr = bm.verts.new(base - side * (thickness * 1.15))
    ml = bm.verts.new(mid + side * thickness)
    mr = bm.verts.new(mid - side * thickness)
    vt = bm.verts.new(tip)

    for tri in [
        (vf, vl, ml), (vl, vb, ml), (vf, mr, vr), (vr, mr, vb),
        (vf, ml, vt), (ml, vb, vt), (vf, vt, mr), (mr, vt, vb),
        (vf, vr, vb), (vf, vb, vl),
    ]:
        try:
            bm.faces.new(tri)
        except ValueError:
            pass


def _add_curved_claw(
    bm: bmesh.types.BMesh,
    base: Vector,
    direction: Vector,
    curve_dir: Vector,
    length: float,
    r_base: float,
    r_tip: float = 0.008,
    steps: int = 8,
    n_seg: int = 8,
) -> None:
    d0 = direction.normalized()
    c0 = curve_dir.normalized()
    pts: List[Vector] = []
    radii: List[Tuple[float, float]] = []
    for i in range(steps):
        u = i / (steps - 1)
        p = base + d0 * (length * u) + c0 * (length * 0.44 * u * u)
        r = r_base * ((1.0 - u) ** 0.70) + r_tip * u
        pts.append(p)
        radii.append((r * 0.74, r * 1.12))
    _build_tapered_tube(bm, pts, radii, n_seg=n_seg, up_hint=Vector((1, 0, 0)), u_repeat=1.2)


# ---------------------------------------------------------------------------
# Peinture Vertex Colors (`Col` -> glTF `COLOR_0`) : AO géométrique + gradients !
# ---------------------------------------------------------------------------

def _paint_vertex_ao_and_gradient(
    obj: bpy.types.Object,
    mode: str = "hide",
    lm: Dict[str, object] | None = None,
) -> None:
    """Calcule une vraie Occlusion Ambiante / Cavité géométrique par courbure laplacienne
    et peint des dégradés anatomiques dans l'attribut `Col` (utilisé par Cycles ET Three.js !)."""
    mesh = obj.data
    n_verts = len(mesh.vertices)
    if n_verts == 0:
        return

    # 1. Adjacence rapide pour courbure / cavité (1-ring + lissage 1 passe)
    adj: List[List[int]] = [[] for _ in range(n_verts)]
    for e in mesh.edges:
        a, b = e.vertices[0], e.vertices[1]
        adj[a].append(b)
        adj[b].append(a)

    coords = [v.co for v in mesh.vertices]
    normals = [v.normal for v in mesh.vertices]
    curv = [0.0] * n_verts
    for i in range(n_verts):
        nbs = adj[i]
        if not nbs:
            continue
        avg = Vector((0.0, 0.0, 0.0))
        for j in nbs:
            avg += coords[j]
        avg /= len(nbs)
        # >0 = arête convexe exposée ; <0 = creux / pli musculaire / orbite / rainure !
        curv[i] = (coords[i] - avg).dot(normals[i])

    # Lissage d'une passe pour une AO organique douce sans bruit de facettes
    smooth_c = [0.0] * n_verts
    for i in range(n_verts):
        nbs = adj[i]
        if not nbs:
            smooth_c[i] = curv[i]
        else:
            s = curv[i] * 2.0 + sum(curv[j] for j in nbs)
            smooth_c[i] = s / (len(nbs) + 2.0)

    # Bounding Z pour gradient vertical subtil
    z_vals = [c.z for c in coords]
    z_min, z_max = min(z_vals), max(z_vals)
    z_span = max(0.01, z_max - z_min)

    # Calcul des couleurs par sommet (linéaire 0..1 pour glTF & Cycles)
    vert_cols: List[Tuple[float, float, float, float]] = []
    uv_layer = mesh.uv_layers.active
    # Pour les membranes, mappe un UV moyen par sommet
    vert_uv: List[Tuple[float, float]] | None = None
    if mode == "membrane" and uv_layer:
        vert_uv = [(0.5, 0.5)] * n_verts
        for poly in mesh.polygons:
            for li in poly.loop_indices:
                vi = mesh.loops[li].vertex_index
                uv = uv_layer.data[li].uv
                vert_uv[vi] = (uv[0], uv[1])

    head_pos = lm["head"] if lm and "head" in lm else Vector((0, -1.2, 2.8))

    for i in range(n_verts):
        co = coords[i]
        nrm = normals[i]
        c_val = smooth_c[i]
        zu = (co.z - z_min) / z_span

        if mode == "hide":
            # Creux musculaires & orbites sombres + arêtes musculaires éclairées + ombrage ventral naturel
            cavity = _clamp(0.84 + c_val * 11.5, 0.34, 1.0)
            hemi = 0.72 + 0.28 * _clamp(nrm.z * 0.5 + 0.5, 0.0, 1.0)
            ground_ao = 0.68 + 0.32 * _clamp(co.z / 0.55, 0.0, 1.0)
            # Creux des orbites & narines un peu plus sombres pour un regard ultra-perçant !
            eye_dist = (co - head_pos).length
            face_contrast = 0.92 if (eye_dist < 0.75 and c_val < -0.004) else 1.0
            v = _clamp(cavity * hemi * ground_ao * face_contrast, 0.22, 1.0)
            vert_cols.append((v, v, v, 1.0))

        elif mode == "armor":
            # Plaques d'armure : arêtes biseautées claires (edge-wear métallique) + joints très sombres !
            edge_wear = _clamp(0.76 + c_val * 14.0, 0.30, 1.0)
            hemi = 0.78 + 0.22 * _clamp(nrm.z * 0.5 + 0.5, 0.0, 1.0)
            v = _clamp(edge_wear * hemi, 0.24, 1.0)
            vert_cols.append((v, v, v * 1.02 if v < 0.98 else 1.0, 1.0))

        elif mode == "belly":
            # Cœur brûlant / lumineux le long de la ligne médiane (x≈0) → bords sombres carbonisés rentrant dans le torse !
            center_glow = math.exp(-((abs(co.x) / 0.24) ** 1.7))
            # Assombrit les replis entre chaque chevron (nrm.z < -0.35 = lèvre inférieure)
            groove = 0.42 if nrm.z < -0.32 else (0.82 + 0.18 * _clamp(c_val * 10.0 + 0.5, 0.0, 1.0))
            v_r = _clamp((0.28 + 0.72 * center_glow) * groove, 0.16, 1.0)
            v_g = _clamp((0.18 + 0.82 * (center_glow ** 1.35)) * groove, 0.10, 1.0)
            v_b = _clamp((0.16 + 0.74 * (center_glow ** 1.85)) * groove, 0.08, 1.0)
            vert_cols.append((v_r, v_g, v_b, 1.0))

        elif mode == "membrane":
            # Effet Subsurface Scattering (SSS) : cuir sombre le long des phalanges & bords, centre translucide lumineux !
            u_m, v_m = vert_uv[i] if vert_uv else (0.5, 0.5)
            panel_v = (v_m * 4.0) % 1.0
            # 0 près des os de phalange, 1 au cœur tendu de la membrane
            mid_v = math.sin(panel_v * math.pi)
            mid_u = math.sin(_clamp(u_m, 0.0, 1.0) * math.pi * 0.92)
            sss = _clamp(0.38 + 0.62 * (mid_v ** 0.75) * (0.35 + 0.65 * mid_u), 0.30, 1.0)
            vert_cols.append((sss, sss * 0.96, sss * 0.94, 1.0))

        elif mode == "horn":
            # Cornes & griffes : rainures d'anneaux sombres, crêtes claires, base légèrement plus sombre
            ring_ao = _clamp(0.76 + c_val * 18.0, 0.36, 1.0)
            grad = 0.68 + 0.32 * (zu ** 0.65)
            v = _clamp(ring_ao * grad, 0.28, 1.0)
            vert_cols.append((v, v, v, 1.0))

        else:
            vert_cols.append((1.0, 1.0, 1.0, 1.0))

    col_attr = mesh.color_attributes.get("Col")
    if col_attr is None:
        col_attr = mesh.color_attributes.new(name="Col", type="BYTE_COLOR", domain="CORNER")
    for poly in mesh.polygons:
        for li in poly.loop_indices:
            vi = mesh.loops[li].vertex_index
            col_attr.data[li].color = vert_cols[vi]
    mesh.color_attributes.active_color = col_attr


# ---------------------------------------------------------------------------
# Matériaux PBR Cinéma (avec Vertex Color AO câblé dans Principled BSDF !)
# ---------------------------------------------------------------------------

def _make_material(
    name: str,
    rgb: Tuple[float, float, float],
    roughness: float = 0.48,
    metallic: float = 0.12,
    emissive: Tuple[float, float, float] | None = None,
    emission_strength: float = 0.0,
    alpha: float = 1.0,
    bump_scale: float = 0.0,
    bump_strength: float = 0.0,
    coat_weight: float = 0.0,
    use_vcol: bool = True,
    emissive_vcol_mask: bool = False,
) -> bpy.types.Material:
    mat = bpy.data.materials.new(name=name)
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Roughness"].default_value = roughness
        bsdf.inputs["Metallic"].default_value = metallic
        if coat_weight > 0 and "Coat Weight" in bsdf.inputs:
            bsdf.inputs["Coat Weight"].default_value = coat_weight
            bsdf.inputs["Coat Roughness"].default_value = 0.16

        vcol_node = None
        if use_vcol:
            vcol_node = nt.nodes.new("ShaderNodeVertexColor")
            vcol_node.layer_name = "Col"
            mix = nt.nodes.new("ShaderNodeMix")
            mix.data_type = "RGBA"
            mix.blend_type = "MULTIPLY"
            mix.inputs["Factor"].default_value = 1.0
            mix.inputs["A"].default_value = (*rgb, 1.0)
            nt.links.new(vcol_node.outputs["Color"], mix.inputs["B"])
            nt.links.new(mix.outputs["Result"], bsdf.inputs["Base Color"])
        else:
            bsdf.inputs["Base Color"].default_value = (*rgb, 1.0)

        if emissive and emission_strength > 0:
            if emissive_vcol_mask and vcol_node is not None:
                em_mix = nt.nodes.new("ShaderNodeMix")
                em_mix.data_type = "RGBA"
                em_mix.blend_type = "MULTIPLY"
                em_mix.inputs["Factor"].default_value = 1.0
                em_mix.inputs["A"].default_value = (*emissive, 1.0)
                nt.links.new(vcol_node.outputs["Color"], em_mix.inputs["B"])
                nt.links.new(em_mix.outputs["Result"], bsdf.inputs["Emission Color"])
            else:
                bsdf.inputs["Emission Color"].default_value = (*emissive, 1.0)
            bsdf.inputs["Emission Strength"].default_value = emission_strength

        if alpha < 0.99:
            bsdf.inputs["Alpha"].default_value = alpha

        if bump_scale > 0 and bump_strength > 0:
            tc = nt.nodes.new("ShaderNodeTexCoord")
            vor = nt.nodes.new("ShaderNodeTexVoronoi")
            vor.feature = "DISTANCE_TO_EDGE"
            vor.inputs["Scale"].default_value = bump_scale
            bump = nt.nodes.new("ShaderNodeBump")
            bump.inputs["Strength"].default_value = bump_strength
            bump.inputs["Distance"].default_value = 0.022
            nt.links.new(tc.outputs["Object"], vor.inputs["Vector"])
            nt.links.new(vor.outputs["Distance"], bump.inputs["Height"])
            nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def _create_materials(cfg: ArchetypeConfig) -> Dict[str, bpy.types.Material]:
    is_ice = cfg.name == "wyvern_predator"
    is_night = cfg.name == "night_stalker"
    is_drake = cfg.name == "western_drake"
    is_storm = cfg.name == "storm_serpent"

    belly_emissive = cfg.emissive_rgb if cfg.glow_belly else None
    belly_em_str = 1.65 if is_drake else (0.55 if is_storm else 0.0)

    return {
        "Hide": _make_material(
            "Hide",
            cfg.hide_rgb,
            roughness=0.28 if is_ice else (0.48 if is_night else 0.44),
            metallic=0.08 if is_ice else (0.16 if is_storm else 0.12),
            bump_scale=48.0 if not is_night else 56.0,
            bump_strength=0.24 if is_night else 0.40,
            coat_weight=0.45 if is_ice else 0.05,
            use_vcol=True,
        ),
        "Armor": _make_material(
            "Armor",
            cfg.armor_rgb,
            roughness=0.24 if is_ice else 0.30,
            metallic=0.22 if is_ice else 0.46,
            bump_scale=30.0,
            bump_strength=0.20,
            coat_weight=0.40 if is_ice else 0.25,
            use_vcol=True,
        ),
        "Belly": _make_material(
            "Belly",
            cfg.belly_rgb,
            roughness=0.34 if is_drake else (0.24 if is_storm else 0.42),
            metallic=0.62 if is_storm else 0.08,
            emissive=belly_emissive,
            emission_strength=belly_em_str,
            bump_scale=26.0,
            bump_strength=0.22,
            coat_weight=0.18 if is_ice else 0.0,
            use_vcol=True,
            emissive_vcol_mask=True,
        ),
        "Membrane": _make_material(
            "Membrane",
            cfg.membrane_rgb,
            roughness=0.48 if not is_ice else 0.18,
            metallic=0.04,
            emissive=cfg.emissive_rgb if (is_ice or cfg.dorsal_sail or is_drake) else None,
            emission_strength=0.55 if is_ice else (0.42 if cfg.dorsal_sail else (0.18 if is_drake else 0.0)),
            alpha=0.84 if is_ice else 0.96,
            bump_scale=18.0,
            bump_strength=0.16,
            use_vcol=True,
            emissive_vcol_mask=True,
        ),
        "Horn": _make_material(
            "Horn",
            cfg.horn_rgb,
            roughness=0.28 if not is_ice else 0.18,
            metallic=0.30 if is_storm else 0.16,
            emissive=cfg.emissive_rgb if is_ice else None,
            emission_strength=0.28 if is_ice else 0.0,
            bump_scale=34.0,
            bump_strength=0.18,
            coat_weight=0.32 if is_ice else 0.14,
            use_vcol=True,
        ),
        "Eye": _make_material(
            "Eye",
            cfg.eye_rgb,
            roughness=0.03,
            metallic=0.06,
            emissive=cfg.eye_rgb,
            emission_strength=5.4,
            coat_weight=0.9,
            use_vcol=False,
        ),
        "Pupil": _make_material(
            "Pupil", (0.003, 0.003, 0.005), roughness=0.02, metallic=0.10, coat_weight=0.95, use_vcol=False
        ),
        "Mouth": _make_material("Mouth", (0.24, 0.03, 0.04), roughness=0.24, metallic=0.04, use_vcol=False),
        "Emissive": _make_material(
            "Emissive",
            cfg.emissive_rgb,
            roughness=0.12,
            metallic=0.10,
            emissive=cfg.emissive_rgb,
            emission_strength=4.5,
            use_vcol=False,
        ),
    }


def _assign_triplanar_uvs(mesh: bpy.types.Mesh, scale: float = 0.45) -> None:
    uv_layer = mesh.uv_layers.active or mesh.uv_layers.new(name="UVMap")
    for poly in mesh.polygons:
        n = poly.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for li in poly.loop_indices:
            v = mesh.vertices[mesh.loops[li].vertex_index].co
            if az >= ax and az >= ay:
                uv_layer.data[li].uv = (v.x * scale, v.y * scale)
            elif ax >= ay and ax >= az:
                uv_layer.data[li].uv = (v.y * scale, v.z * scale)
            else:
                uv_layer.data[li].uv = (v.x * scale, v.z * scale)


def _finalize_sculpt_mesh(
    name: str,
    bm: bmesh.types.BMesh,
    mat: bpy.types.Material,
    voxel_size: float = 0.035,
    smooth_iter: int = 6,
    decimate_ratio: float = 0.40,
    vcol_mode: str = "hide",
    lm: Dict[str, object] | None = None,
) -> bpy.types.Object:
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.append(mat)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)

    rem = obj.modifiers.new("VoxelRemesh", "REMESH")
    rem.mode = "VOXEL"
    rem.voxel_size = voxel_size
    rem.adaptivity = 0.005
    rem.use_smooth_shade = True
    bpy.ops.object.modifier_apply(modifier=rem.name)

    sm = obj.modifiers.new("Smooth", "SMOOTH")
    sm.factor = 0.48
    sm.iterations = smooth_iter
    bpy.ops.object.modifier_apply(modifier=sm.name)

    if decimate_ratio < 0.99:
        dec = obj.modifiers.new("Decimate", "DECIMATE")
        dec.ratio = decimate_ratio
        bpy.ops.object.modifier_apply(modifier=dec.name)

    for poly in obj.data.polygons:
        poly.use_smooth = True
    _assign_triplanar_uvs(obj.data, scale=0.45)
    _paint_vertex_ao_and_gradient(obj, mode=vcol_mode, lm=lm)
    obj.select_set(False)
    return obj


def _new_crisp_obj(
    name: str,
    bm: bmesh.types.BMesh,
    mat: bpy.types.Material,
    subsurf: int = 1,
    smooth: bool = True,
    vcol_mode: str | None = None,
    lm: Dict[str, object] | None = None,
) -> bpy.types.Object:
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    for poly in mesh.polygons:
        poly.use_smooth = smooth
    mesh.materials.append(mat)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    if subsurf > 0:
        mod = obj.modifiers.new("Subsurf", "SUBSURF")
        mod.levels = subsurf
        mod.render_levels = subsurf
        bpy.context.view_layer.objects.active = obj
        obj.select_set(True)
        bpy.ops.object.modifier_apply(modifier=mod.name)
        obj.select_set(False)
    if not obj.data.uv_layers:
        _assign_triplanar_uvs(obj.data, scale=0.50)
    if vcol_mode:
        _paint_vertex_ao_and_gradient(obj, mode=vcol_mode, lm=lm)
    return obj


# ---------------------------------------------------------------------------
# 1. REPERES ANATOMIQUES DISTINCTS POUR LES 4 ARCHÉTYPES
# ---------------------------------------------------------------------------

def _pose_landmarks(cfg: ArchetypeConfig) -> Dict[str, object]:
    st = cfg.stance
    if st == "prowl":
        # Night Stalker : panthère furtive basse, cou tendu prêt à bondir, large assise féline
        chest = Vector((0.0, -0.78, 1.18))
        pelvis = Vector((0.0, 0.92, 0.98))
        neck_mid = Vector((0.0, -1.30, 1.56))
        head = Vector((0.0, -1.64, 1.94))
        fore_shld_x, fore_paw_y = 0.74, -1.20
        hind_hip_x, hind_paw_y = 0.62, 0.76
        cw, cd = 0.56, 0.48
        tail_pts = [
            pelvis,
            Vector((0.28, 1.72, 0.62)),
            Vector((0.92, 2.44, 0.30)),
            Vector((1.72, 2.52, 0.24)),
            Vector((2.46, 1.92, 0.40)),
        ]
    elif st == "wyvern":
        # Dragon de Givre : silhouette souveraine élancée, cou de cygne majestueux
        chest = Vector((0.0, -0.60, 1.68))
        pelvis = Vector((0.0, 0.98, 1.32))
        neck_mid = Vector((0.0, -0.96, 2.48))
        head = Vector((0.0, -1.10, 3.24))
        fore_shld_x, fore_paw_y = 0.54, -0.80
        hind_hip_x, hind_paw_y = 0.52, 0.96
        cw, cd = 0.48, 0.50
        tail_pts = [
            pelvis,
            Vector((0.26, 1.78, 0.90)),
            Vector((0.92, 2.46, 0.58)),
            Vector((1.70, 2.54, 0.86)),
            Vector((2.28, 2.02, 1.44)),
        ]
    elif st == "regal":
        # Dragon Céleste / Foudre : long cou sinueux impérial, croupe haute athlétique
        chest = Vector((0.0, -0.66, 1.74))
        pelvis = Vector((0.0, 1.06, 1.32))
        neck_mid = Vector((0.0, -1.12, 2.64))
        head = Vector((0.0, -1.20, 3.44))
        fore_shld_x, fore_paw_y = 0.60, -0.86
        hind_hip_x, hind_paw_y = 0.54, 1.06
        cw, cd = 0.52, 0.52
        tail_pts = [
            pelvis,
            Vector((0.34, 1.94, 0.86)),
            Vector((1.12, 2.74, 0.48)),
            Vector((2.04, 2.74, 0.70)),
            Vector((2.68, 2.00, 1.48)),
        ]
    elif st == "behemoth":
        # Béhémoth Blindé : colosse forteresse au poitrail énorme, cou trapu de taureau, appui ultra-large !
        chest = Vector((0.0, -0.76, 1.60))
        pelvis = Vector((0.0, 0.96, 1.24))
        neck_mid = Vector((0.0, -1.14, 2.16))
        head = Vector((0.0, -1.34, 2.66))
        fore_shld_x, fore_paw_y = 0.88, -1.10
        hind_hip_x, hind_paw_y = 0.70, 0.88
        cw, cd = 0.82, 0.76
        tail_pts = [
            pelvis,
            Vector((0.26, 1.80, 0.82)),
            Vector((0.88, 2.46, 0.44)),
            Vector((1.66, 2.50, 0.48)),
            Vector((2.24, 1.96, 0.84)),
        ]
    else:
        # Western Drake (Colosse Impérial Volcanique) : poitrail géant, épaules de titan, port royal
        chest = Vector((0.0, -0.72, 1.68))
        pelvis = Vector((0.0, 0.94, 1.24))
        neck_mid = Vector((0.0, -1.06, 2.38))
        head = Vector((0.0, -1.20, 3.02))
        fore_shld_x, fore_paw_y = 0.80, -1.06
        hind_hip_x, hind_paw_y = 0.64, 0.86
        cw, cd = 0.72, 0.68
        tail_pts = [
            pelvis,
            Vector((0.30, 1.76, 0.76)),
            Vector((0.98, 2.46, 0.36)),
            Vector((1.80, 2.52, 0.38)),
            Vector((2.38, 1.92, 0.76)),
        ]

    return {
        "chest": chest,
        "pelvis": pelvis,
        "waist": chest.lerp(pelvis, 0.56) + Vector((0.0, 0.0, -0.10)),
        "neck_mid": neck_mid,
        "head": head,
        "fore_shld_x": fore_shld_x,
        "fore_paw_y": fore_paw_y,
        "hind_hip_x": hind_hip_x,
        "hind_paw_y": hind_paw_y,
        "cw": cw,
        "cd": cd,
        "tail_pts": tail_pts,
    }


# ---------------------------------------------------------------------------
# 2. CORPS MUSCULAIRE SCULPTÉ + ARMURE D'OBSIDIENNE NETTE (`Body_Armor`) + PATTES
# ---------------------------------------------------------------------------

def _build_sculpted_body_and_limbs(
    cfg: ArchetypeConfig,
    lm: Dict[str, object],
    mats: Dict[str, bpy.types.Material],
) -> Tuple[bpy.types.Object, bpy.types.Object, bpy.types.Object, Dict[str, List[Vector]], List[Vector]]:
    bm = bmesh.new()
    bm_armor = bmesh.new()
    bm_claws = bmesh.new()

    chest: Vector = lm["chest"]
    waist: Vector = lm["waist"]
    pelvis: Vector = lm["pelvis"]
    neck_mid: Vector = lm["neck_mid"]
    head: Vector = lm["head"]
    cw: float = lm["cw"]
    cd: float = lm["cd"]
    tail_ctrl: List[Vector] = lm["tail_pts"]

    spine_ctrl = list(reversed(tail_ctrl)) + [waist, chest, neck_mid, head]
    spine_pts = _catmull_rom(spine_ctrl, 44)

    is_heavy = cfg.stance in ("heroic", "behemoth")
    is_prowl = cfg.stance == "prowl"

    # --- Cage thoracique sculptée + dorsaux + trapèzes + taille athlétique cintrée ---
    _add_ellipsoid(bm, chest + Vector((0, 0.04, 0.02)), (cw, 0.64, cd), rot_euler=(0.30, 0, 0))
    for side in (-1.0, 1.0):
        # Pectoraux galbés
        _add_ellipsoid(
            bm,
            chest + Vector((cw * 0.44 * side, -0.22, -0.04)),
            (cw * 0.48, 0.40, cd * 0.52),
            rot_euler=(0.24, 0.16 * side, -0.22 * side),
        )
        # Trapèzes puissants qui remontent le long de la base du cou
        _add_capsule(
            bm,
            chest + Vector((cw * 0.54 * side, 0.10, 0.24)),
            neck_mid + Vector((0.18 * side, 0.14, 0.10)),
            0.22 if is_heavy else 0.16,
            0.13,
            r_mid_bulge=1.10, steps=5, n_seg=10,
        )
        # Grand dorsal (latissimus) reliant l'épaule vers le flanc cintrée
        _add_capsule(
            bm,
            chest + Vector((cw * 0.62 * side, 0.12, 0.16)),
            waist + Vector((cw * 0.40 * side, 0.02, 0.08)),
            0.24 if is_heavy else 0.18,
            0.14,
            r_mid_bulge=1.08, steps=5, n_seg=10,
        )

    # Taille sèche + bassin musclé
    _add_ellipsoid(bm, waist, (cw * 0.54, 0.56, cd * 0.48), rot_euler=(-0.16, 0, 0))
    _add_ellipsoid(bm, pelvis, (cw * 0.68, 0.64, cd * 0.60), rot_euler=(-0.22, 0, 0))

    # Cou musclé en S (trachée + colonnes musculaires latérales)
    neck_pts = _catmull_rom(
        [chest + Vector((0, -0.14, 0.16)), neck_mid, head + Vector((0, 0.14, -0.06))],
        18,
    )
    n_r0 = 0.40 if is_heavy else (0.33 if is_prowl else 0.28)
    n_r1 = 0.23 if is_heavy else (0.22 if is_prowl else 0.19)
    neck_radii = [
        (
            (n_r0 * (1 - u) + n_r1 * u) * (1.06 if u < 0.35 else 0.94),
            (n_r0 * (1 - u) + n_r1 * u) * 1.12,
        )
        for u in (i / (len(neck_pts) - 1) for i in range(len(neck_pts)))
    ]
    _build_tapered_tube(bm, neck_pts, neck_radii, n_seg=16, up_hint=Vector((0, 1, 0)))

    # Queue musclée effilée en fouet
    tail_pts = _catmull_rom(tail_ctrl, 26)
    tail_radii = [
        (0.37 * ((1 - u) ** 0.88) + 0.042, 0.34 * ((1 - u) ** 0.88) + 0.038)
        for u in (i / (len(tail_pts) - 1) for i in range(len(tail_pts)))
    ]
    _build_tapered_tube(bm, tail_pts, tail_radii, n_seg=14)

    # --- 4 PATTES DE PRÉDATEUR ANCRÉES À z = 0 (PHALANGES ARTICULÉES + ERGOT + GRIFFES GAINÉES) ---
    joints: Dict[str, List[Vector]] = {}
    fx: float = lm["fore_shld_x"]
    fpy: float = lm["fore_paw_y"]
    hx: float = lm["hind_hip_x"]
    hpy: float = lm["hind_paw_y"]

    def build_paw(ankle: Vector, side: float, paw_scale: float) -> None:
        paw_hub = Vector((ankle.x, ankle.y - 0.08 * paw_scale, 0.15 * paw_scale))
        _add_ellipsoid(bm, paw_hub, (0.29 * paw_scale, 0.31 * paw_scale, 0.15 * paw_scale))
        # 4 doigts avant arqués + plaques d'écaille dorsales sur les phalanges + grosses griffes courbes
        for spread, t_len in [(-0.40, 0.34), (-0.13, 0.44), (0.15, 0.42), (0.42, 0.32)]:
            toe_dir = Vector((spread * paw_scale + 0.06 * side, -1.0, -0.14)).normalized()
            p0 = paw_hub + Vector((spread * 0.19 * paw_scale, -0.06, 0.02))
            p_kn = p0 + toe_dir * (t_len * 0.50 * paw_scale) + Vector((0, 0, 0.055 * paw_scale))
            p1 = p0 + toe_dir * (t_len * paw_scale)
            p1.z = max(0.075, p1.z)
            _add_capsule(bm, p0, p_kn, 0.098 * paw_scale, 0.086 * paw_scale, r_mid_bulge=1.10, steps=4, n_seg=10)
            _add_capsule(bm, p_kn, p1, 0.086 * paw_scale, 0.066 * paw_scale, r_mid_bulge=1.06, steps=4, n_seg=10)
            _add_curved_claw(
                bm_claws,
                p1 + Vector((0, -0.02, 0.016)),
                Vector((spread * 0.20, -0.88, -0.36)),
                Vector((0.0, -0.14, -0.95)),
                length=0.31 * paw_scale,
                r_base=0.066 * paw_scale,
                r_tip=0.008,
            )
        # Ergot interne / griffe de pouce de patte (réalisme draconique !)
        dew_base = paw_hub + Vector((-0.22 * side * paw_scale, 0.12 * paw_scale, 0.08 * paw_scale))
        _add_curved_claw(
            bm_claws,
            dew_base,
            Vector((-0.55 * side, 0.65, -0.45)),
            Vector((0, 0.2, -0.9)),
            length=0.19 * paw_scale,
            r_base=0.045 * paw_scale,
            r_tip=0.006,
        )

    # Pattes AVANT : épaules larges -> biceps -> coudes avec éperon osseux -> avant-bras blindés -> pattes
    for side, tag in ((1.0, "L"), (-1.0, "R")):
        shld = Vector((fx * side, chest.y - 0.08, chest.z - 0.04))
        elbow = Vector(((fx + 0.24) * side, chest.y + 0.18, chest.z * 0.56))
        wrist = Vector(((fx + 0.12) * side, fpy, 0.20))
        joints[f"Fore_{tag}"] = [shld, elbow, wrist]

        r_sh = 0.34 if is_heavy else (0.29 if is_prowl else 0.22)
        r_el = 0.24 if is_heavy else (0.20 if is_prowl else 0.15)
        r_wr = 0.20 if is_heavy else (0.17 if is_prowl else 0.13)
        _add_capsule(bm, shld, elbow, r_sh, r_el, r_mid_bulge=1.18)
        _add_capsule(bm, elbow, wrist, r_el * 1.04, r_wr, r_mid_bulge=1.16)
        build_paw(wrist, side, paw_scale=1.18 if is_heavy else (1.08 if is_prowl else 0.96))

        # Éperon de coude acéré (sur tous les archétypes, plus massif sur western_drake)
        _add_blade_fin(
            bm_claws,
            elbow + Vector((0.06 * side, 0.14, 0.04)),
            elbow + Vector((0.18 * side, 0.44, -0.06)),
            Vector((0, 0, -1)),
            base_width=0.22,
            thickness=0.036,
        )

    # Pattes ARRIÈRE : cuisses musclées -> genoux -> tendons du jarret -> pattes
    for side, tag in ((1.0, "L"), (-1.0, "R")):
        hip = Vector((hx * side, pelvis.y - 0.02, pelvis.z))
        knee = Vector(((hx + 0.24) * side, pelvis.y - 0.44, pelvis.z * 0.64))
        hock = Vector(((hx + 0.16) * side, pelvis.y + 0.28, 0.50))
        ankle = Vector(((hx + 0.14) * side, hpy, 0.18))
        joints[f"Hind_{tag}"] = [hip, knee, hock, ankle]

        r_hp = 0.36 if is_heavy else (0.32 if is_prowl else 0.27)
        r_kn = 0.23 if is_heavy else 0.18
        r_hk = 0.15 if is_heavy else 0.12
        _add_capsule(bm, hip, knee, r_hp, r_kn, r_mid_bulge=1.24)
        _add_capsule(bm, knee, hock, r_kn * 0.96, r_hk, r_mid_bulge=1.10)
        _add_capsule(bm, hock, ankle, r_hk * 1.02, r_hk * 1.06, r_mid_bulge=1.06)
        build_paw(ankle, side, paw_scale=1.06 if is_heavy else 0.94)

        # Éperon de jarret arrière
        _add_blade_fin(
            bm_claws,
            hock + Vector((0.04 * side, 0.08, 0.04)),
            hock + Vector((0.12 * side, 0.34, 0.10)),
            Vector((0, 0, -1)),
            base_width=0.18,
            thickness=0.028,
        )

    # --- ARMURE SUPERPOSÉE ÉLÉGANTE (`Body_Armor`) : ÉPAULIÈRES GALBÉES + BRASSARDS ÉPOUSANT L'AVANT-BRAS ---
    if cfg.shoulder_armor:
        for side in (-1.0, 1.0):
            # Épaulière principale galbée épousant le deltoïde (ancrée profondément, zéro bloc flottant)
            sp1 = chest + Vector(((fx - 0.08) * side, -0.02, 0.26))
            _add_armor_plate(
                bm_armor, sp1, (0.48, 0.56, 0.14),
                rot_euler=(0.18, 0.56 * side, -0.20 * side), taper_top=0.76, ridge_lift=0.22,
            )
            sp2 = chest + Vector(((fx + 0.08) * side, -0.06, -0.02))
            _add_armor_plate(
                bm_armor, sp2, (0.40, 0.48, 0.12),
                rot_euler=(0.14, 0.90 * side, -0.12 * side), taper_top=0.78, ridge_lift=0.18,
            )
            # Crête acérée intégrée à l'épaulière
            _add_blade_fin(
                bm_claws,
                sp1 + Vector((0.02 * side, 0.08, 0.04)),
                sp1 + Vector((0.20 * side, 0.34, 0.38)),
                Vector((0, 1, 0)), base_width=0.20, thickness=0.032,
            )
            # Brassard d'avant-bras allongé & galbé (épouse la face antérieure de l'avant-bras !)
            el_pt = joints[f"Fore_{'L' if side > 0 else 'R'}"][1]
            wr_pt = joints[f"Fore_{'L' if side > 0 else 'R'}"][2]
            fa_pts = [el_pt.lerp(wr_pt, u) + Vector((0.06 * side, -0.15, 0.0)) for u in (0.18, 0.48, 0.78)]
            fa_rings: List[List[Vector]] = []
            for idx_fa, fp in enumerate(fa_pts):
                fw = 0.18 if idx_fa == 0 else (0.16 if idx_fa == 1 else 0.13)
                fd = 0.065 if idx_fa == 1 else 0.045
                fa_rings.append([
                    fp + Vector((-fw, 0.08, 0.0)),
                    fp + Vector((-fw * 0.55, -fd * 0.7, 0.0)),
                    fp + Vector((0.0, -fd * 1.25, 0.0)),
                    fp + Vector((fw * 0.55, -fd * 0.7, 0.0)),
                    fp + Vector((fw, 0.08, 0.0)),
                    fp + Vector((0.0, 0.10, 0.0)),
                ])
            _loft_rings(bm_armor, fa_rings, cap_start=True, cap_end=True, u_repeat=1.4)
            # Plaque de cuisse blindée ajustée
            hp_pt = joints[f"Hind_{'L' if side > 0 else 'R'}"][0]
            kn_pt = joints[f"Hind_{'L' if side > 0 else 'R'}"][1]
            th_mid = hp_pt.lerp(kn_pt, 0.48) + Vector((0.14 * side, -0.04, 0.06))
            _add_armor_plate(
                bm_armor, th_mid, (0.24, 0.44, 0.12),
                rot_euler=(0.35, 1.18 * side, 0.10 * side), taper_top=0.74, ridge_lift=0.20,
            )

    # Plaques d'armure caudales (anneaux blindés sur le dos de la queue pour tous les dragons !)
    for k in range(3, len(tail_pts) - 4, 3):
        p = tail_pts[k]
        t, right, up = _frame_at(tail_pts, k)
        u = k / (len(tail_pts) - 1)
        s = (1.0 - u) ** 0.75
        yaw = math.atan2(t.x, -t.y)
        _add_armor_plate(
            bm_armor,
            p + up * (0.26 * s + 0.03),
            (0.32 * s + 0.06, 0.34 * s + 0.08, 0.08 * s + 0.02),
            rot_euler=(0.15, 0.0, yaw),
            taper_top=0.70,
            ridge_lift=0.35,
        )

    body_obj = _finalize_sculpt_mesh(
        "Body_Hide",
        bm,
        mats["Hide"],
        voxel_size=0.036,
        smooth_iter=6,
        decimate_ratio=0.40,
        vcol_mode="hide",
        lm=lm,
    )
    armor_obj = _new_crisp_obj(
        "Body_Armor", bm_armor, mats["Armor"], subsurf=0, smooth=True, vcol_mode="armor", lm=lm
    )
    claws_obj = _new_crisp_obj(
        "Legs_Claws", bm_claws, mats["Horn"], subsurf=0, smooth=True, vcol_mode="horn", lm=lm
    )
    return body_obj, armor_obj, claws_obj, joints, spine_pts


# ---------------------------------------------------------------------------
# 3. TÊTE DE PRÉDATEUR CINÉMA (+16 % PRESTANCE, PLAQUES NASALES, BARBICHES, ORBITES PROFONDES)
# ---------------------------------------------------------------------------

def _build_head_sculpt(
    cfg: ArchetypeConfig,
    head_pos: Vector,
    mats: Dict[str, bpy.types.Material],
    lm: Dict[str, object],
) -> Tuple[Dict[str, bpy.types.Object], Vector]:
    is_fury = cfg.horn_style == "fury"
    is_ice = cfg.horn_style == "crystal"
    is_antler = cfg.horn_style == "antler"

    # Prestance héroïque (+16 % par rapport à v6)
    sc = 1.16
    hw = (1.20 if is_fury else (0.96 if is_ice else 1.05)) * sc
    sl = (0.76 if is_fury else (1.08 if is_antler else 1.04)) * sc

    # --- 1. Crâne supérieur ciselé haute résolution (`voxel_size=0.017`) ---
    bm_skull = bmesh.new()
    skull_sections = [
        (0.34 * sc, 0.06 * sc, 0.22 * hw, 0.37 * hw, 0.28 * hw, 0.34 * sc, 0.14 * sc),
        (0.06 * sc, 0.11 * sc, 0.28 * hw, 0.45 * hw, 0.34 * hw, 0.38 * sc, 0.14 * sc),
        (-0.22 * sl, 0.06 * sc, 0.23 * hw, 0.30 * hw, 0.28 * hw, 0.29 * sc, 0.12 * sc),
        (-0.52 * sl, 0.00 * sc, 0.14 * hw, 0.22 * hw, 0.22 * hw, 0.21 * sc, 0.10 * sc),
        (-0.80 * sl, -0.02 * sc, 0.10 * hw, 0.17 * hw, 0.16 * hw, 0.17 * sc, 0.09 * sc),
        (-0.96 * sl, -0.07 * sc, 0.05 * hw, 0.09 * hw, 0.07 * hw, 0.09 * sc, 0.08 * sc),
    ]
    skull_rings: List[List[Vector]] = []
    for y_o, z_o, wt, wm, wb, ht, hb in skull_sections:
        c = head_pos + Vector((0, y_o, z_o))
        ring = [
            c + Vector((0.0, 0.0, ht)),
            c + Vector((wt, 0.0, ht * 0.78)),
            c + Vector((wm, 0.0, 0.02)),
            c + Vector((wb, 0.0, -hb * 0.65)),
            c + Vector((wb * 0.55, 0.0, -hb)),
            c + Vector((-wb * 0.55, 0.0, -hb)),
            c + Vector((-wb, 0.0, -hb * 0.65)),
            c + Vector((-wm, 0.0, 0.02)),
            c + Vector((-wt, 0.0, ht * 0.78)),
        ]
        skull_rings.append(ring)
    _loft_rings(bm_skull, skull_rings, cap_start=True, cap_end=True, u_repeat=2.2)

    # Bec prémaxillaire crochu & arête nasale saillante
    _add_capsule(
        bm_skull,
        head_pos + Vector((0, -0.24 * sl, 0.24 * sc)),
        head_pos + Vector((0, -0.84 * sl, 0.10 * sc)),
        0.09 * sc, 0.055 * sc, r_mid_bulge=1.08, steps=6, n_seg=8,
    )

    # Orbites profondes + paupières blindées en V féroce + narines sculptées !
    eye_r = head_pos + Vector((0.242 * hw, -0.28 * sl, 0.115 * sc))
    for side in (-1.0, 1.0):
        ep = Vector((eye_r.x * side, eye_r.y, eye_r.z))
        # Arcade sourcilière / paupière supérieure inclinée féroce en V
        _add_capsule(
            bm_skull,
            ep + Vector((0.09 * side, 0.24 * sc, 0.145 * sc)),
            ep + Vector((-0.075 * side, -0.18 * sc, 0.032 * sc)),
            0.076 * sc, 0.044 * sc, r_mid_bulge=1.14, steps=5, n_seg=8,
        )
        # Paupière inférieure / pommette ciselée
        _add_capsule(
            bm_skull,
            ep + Vector((0.11 * side, 0.20 * sc, -0.078 * sc)),
            ep + Vector((-0.05 * side, -0.18 * sc, -0.068 * sc)),
            0.072 * sc, 0.044 * sc, r_mid_bulge=1.08, steps=5, n_seg=8,
        )
        # Aile nasale sculptée (encadre la narine)
        _add_ellipsoid(
            bm_skull,
            head_pos + Vector((0.105 * hw * side, -0.76 * sl, 0.05 * sc)),
            (0.062 * sc, 0.098 * sc, 0.060 * sc),
            rot_euler=(0.18, 0.0, -0.25 * side),
        )

    skull_obj = _finalize_sculpt_mesh(
        "Head_Skull",
        bm_skull,
        mats["Hide"],
        voxel_size=0.019,
        smooth_iter=4,
        decimate_ratio=0.38,
        vcol_mode="hide",
        lm=lm,
    )

    # --- 2. Mâchoire inférieure ciselée avec éperon mentonnier ---
    jaw_pivot = head_pos + Vector((0.0, -0.04 * sc, -0.045 * sc))
    bm_jaw = bmesh.new()
    jaw_sections = [
        (0.04 * sc, 0.00, 0.25 * hw, 0.10 * sc),
        (-0.28 * sl, -0.03 * sc, 0.19 * hw, 0.092 * sc),
        (-0.60 * sl, -0.05 * sc, 0.13 * hw, 0.082 * sc),
        (-0.85 * sl, -0.06 * sc, 0.08 * hw, 0.065 * sc),
    ]
    jaw_rings: List[List[Vector]] = []
    for y_o, z_o, wj, hj in jaw_sections:
        c = jaw_pivot + Vector((0, y_o, z_o))
        jaw_rings.append([
            c + Vector((0.0, 0.0, hj * 0.45)),
            c + Vector((wj, 0.0, hj * 0.28)),
            c + Vector((wj * 0.85, 0.0, -hj * 0.65)),
            c + Vector((0.0, 0.0, -hj * 1.20)),
            c + Vector((-wj * 0.85, 0.0, -hj * 0.65)),
            c + Vector((-wj, 0.0, hj * 0.28)),
        ])
    _loft_rings(bm_jaw, jaw_rings, cap_start=True, cap_end=True, u_repeat=1.5)
    jaw_obj = _finalize_sculpt_mesh(
        "Head_Jaw", bm_jaw, mats["Hide"],
        voxel_size=0.019, smooth_iter=3, decimate_ratio=0.42, vcol_mode="hide", lm=lm,
    )

    # --- 3. Langue & gorge lumineuse (cachée bouche fermée, blazing en Roar !) ---
    bm_mouth = bmesh.new()
    _add_capsule(
        bm_mouth,
        jaw_pivot + Vector((0, -0.08 * sc, -0.02 * sc)),
        jaw_pivot + Vector((0, -0.56 * sl, -0.04 * sc)),
        0.078 * sc, 0.028 * sc, r_mid_bulge=1.04, steps=5, n_seg=8,
    )
    mouth_obj = _new_crisp_obj("Head_Mouth", bm_mouth, mats["Mouth"], subsurf=1)

    bm_throat = bmesh.new()
    _add_ellipsoid(bm_throat, jaw_pivot + Vector((0, 0.07 * sc, 0.00)), (0.095 * sc, 0.105 * sc, 0.085 * sc))
    throat_obj = _new_crisp_obj("Head_Throat_Emissive", bm_throat, mats["Emissive"], subsurf=0)

    # --- 4. Yeux lumineux bijou en amande + contour orbital sombre + pupille verticale fendue noire ---
    bm_eyes = bmesh.new()
    bm_pupils = bmesh.new()
    er = 0.078 * sc * cfg.eye_scale
    for side in (-1.0, 1.0):
        ep = Vector((eye_r.x * side, eye_r.y, eye_r.z))
        yaw = math.radians(-26 * side if is_fury else -18 * side)
        # Anneau orbital sombre subtil derrière l'œil (fait ressortir les yeux clairs sur Givre/Foudre !)
        _add_ellipsoid(
            bm_pupils,
            ep + Vector((-er * 0.14 * side, er * 0.10, 0.0)),
            (er * 0.90, er * 1.18, er * 0.94),
            rot_euler=(0.0, 0.0, yaw),
        )
        _add_ellipsoid(bm_eyes, ep, (er * 0.84, er * 1.10, er * 0.84), rot_euler=(0.0, 0.0, yaw))
        p_pos = ep + Vector((er * 0.58 * side, -er * 0.72, 0.0))
        rot_p = Matrix.Rotation(math.radians(-42 * side), 4, "Z")
        bmesh.ops.create_uvsphere(
            bm_pupils, u_segments=12, v_segments=10, radius=er * 0.74,
            matrix=Matrix.Translation(p_pos) @ rot_p @ Matrix.Diagonal((0.20, 0.22, 0.92, 1.0)),
        )
    eyes_obj = _new_crisp_obj("Head_Eyes", bm_eyes, mats["Eye"], subsurf=0)
    pupils_obj = _new_crisp_obj("Head_Pupils", bm_pupils, mats["Pupil"], subsurf=0)

    # --- 5. Cornes sculptées haute def + couronne frontale + plaques nasales + double rangée de lames de joues ---
    bm_horns = bmesh.new()
    bm_jaw_teeth = bmesh.new()

    # Plaques blindées sur l'arête nasale + petite corne nasale (sauf Night Stalker félin lisse)
    if not is_fury:
        for k, (ny, nz, nlen) in enumerate([(-0.34, 0.26, 0.14), (-0.56, 0.18, 0.12), (-0.76, 0.12, 0.16)]):
            bp = head_pos + Vector((0, ny * sl, nz * sc))
            tp = bp + Vector((0, 0.08 * sc, nlen * sc))
            _add_blade_fin(bm_horns, bp, tp, Vector((0, 1, 0)), base_width=0.14 * sc, thickness=0.026 * sc)

    for side in (-1.0, 1.0):
        # Corne supra-orbitale acérée au bout de chaque sourcil (regard ultra-agressif !)
        brow_base = head_pos + Vector((0.26 * hw * side, -0.08 * sl, 0.26 * sc))
        brow_tip = brow_base + Vector((0.26 * side, 0.28 * sc, 0.22 * sc))
        _add_blade_fin(
            bm_horns, brow_base, brow_tip, Vector((0, 1, 0)),
            base_width=0.16 * sc, thickness=0.028 * sc if not is_fury else 0.018 * sc,
        )

        if cfg.horn_style == "royal":
            # Grandes cornes impériales massives en lyre, anneaux de croissance sculptés + racine évasée !
            _add_spline_horn(
                bm_horns,
                [
                    head_pos + Vector((0.20 * side * sc, 0.06 * sc, 0.30 * sc)),
                    head_pos + Vector((0.48 * side * sc, 0.40 * sc, 0.66 * sc)),
                    head_pos + Vector((0.72 * side * sc, 0.64 * sc, 1.10 * sc)),
                    head_pos + Vector((0.62 * side * sc, 0.56 * sc, 1.56 * sc)),
                ],
                r_base=0.142 * sc, r_tip=0.016, samples=26, n_seg=14, ribbed=True, rib_freq=22.0,
            )
            # Cornes secondaires basses encadrant les tempes
            _add_spline_horn(
                bm_horns,
                [
                    head_pos + Vector((0.34 * side * sc, 0.10 * sc, 0.18 * sc)),
                    head_pos + Vector((0.62 * side * sc, 0.36 * sc, 0.34 * sc)),
                    head_pos + Vector((0.78 * side * sc, 0.54 * sc, 0.54 * sc)),
                ],
                r_base=0.068 * sc, r_tip=0.010, samples=12, n_seg=10, ribbed=True, rib_freq=10.0,
            )
            if side > 0:
                _add_blade_fin(
                    bm_horns,
                    head_pos + Vector((0, 0.04 * sc, 0.35 * sc)),
                    head_pos + Vector((0, 0.20 * sc, 0.68 * sc)),
                    Vector((0, 1, 0.1)), base_width=0.26 * sc, thickness=0.044 * sc,
                )
        elif cfg.horn_style == "crystal":
            _add_spline_horn(
                bm_horns,
                [
                    head_pos + Vector((0.18 * side * sc, 0.04 * sc, 0.30 * sc)),
                    head_pos + Vector((0.42 * side * sc, 0.28 * sc, 0.66 * sc)),
                    head_pos + Vector((0.56 * side * sc, 0.46 * sc, 1.06 * sc)),
                    head_pos + Vector((0.46 * side * sc, 0.38 * sc, 1.40 * sc)),
                ],
                r_base=0.102 * sc, r_tip=0.012, samples=18, n_seg=6, ribbed=False,
            )
            _add_spline_horn(
                bm_horns,
                [
                    head_pos + Vector((0.32 * side * sc, 0.18 * sc, 0.50 * sc)),
                    head_pos + Vector((0.52 * side * sc, 0.20 * sc, 0.78 * sc)),
                    head_pos + Vector((0.60 * side * sc, 0.14 * sc, 1.02 * sc)),
                ],
                r_base=0.050 * sc, r_tip=0.008, samples=10, n_seg=6, ribbed=False,
            )
            if side > 0:
                _add_blade_fin(
                    bm_horns,
                    head_pos + Vector((0, 0.00, 0.34 * sc)),
                    head_pos + Vector((0, 0.16 * sc, 0.64 * sc)),
                    Vector((0, 1, 0.15)), base_width=0.24 * sc, thickness=0.038 * sc,
                )
        elif cfg.horn_style == "antler":
            hb = head_pos + Vector((0.18 * side * sc, 0.04 * sc, 0.30 * sc))
            _add_spline_horn(
                bm_horns,
                [
                    hb,
                    hb + Vector((0.32 * side * sc, 0.34 * sc, 0.42 * sc)),
                    hb + Vector((0.58 * side * sc, 0.68 * sc, 0.86 * sc)),
                    hb + Vector((0.70 * side * sc, 0.78 * sc, 1.36 * sc)),
                ],
                r_base=0.094 * sc, r_tip=0.012, samples=22, n_seg=10, ribbed=True, rib_freq=16.0,
            )
            _add_spline_horn(
                bm_horns,
                [
                    hb + Vector((0.32 * side * sc, 0.34 * sc, 0.42 * sc)),
                    hb + Vector((0.50 * side * sc, 0.24 * sc, 0.72 * sc)),
                    hb + Vector((0.56 * side * sc, 0.14 * sc, 1.06 * sc)),
                ],
                r_base=0.048 * sc, r_tip=0.008, samples=10, n_seg=8, ribbed=False,
            )
            _add_spline_horn(
                bm_horns,
                [
                    hb + Vector((0.54 * side * sc, 0.62 * sc, 0.80 * sc)),
                    hb + Vector((0.82 * side * sc, 0.80 * sc, 0.96 * sc)),
                    hb + Vector((0.98 * side * sc, 0.86 * sc, 1.22 * sc)),
                ],
                r_base=0.042 * sc, r_tip=0.008, samples=10, n_seg=8, ribbed=False,
            )
            # Moustaches célestes ondulantes (signature dragon impérial !)
            _add_spline_horn(
                bm_horns,
                [
                    head_pos + Vector((0.16 * side * sc, -0.70 * sl, -0.02)),
                    head_pos + Vector((0.46 * side * sc, -0.52 * sl, -0.14)),
                    head_pos + Vector((0.68 * side * sc, -0.10 * sl, -0.06)),
                    head_pos + Vector((0.82 * side * sc, 0.34 * sl, 0.14)),
                ],
                r_base=0.028 * sc, r_tip=0.006, samples=14, n_seg=6, ribbed=False, root_flare=1.0,
            )
        elif cfg.horn_style == "ram":
            # Béhémoth Blindé : massives cornes de bélier annelées recourbées vers l'extérieur puis l'avant !
            _add_spline_horn(
                bm_horns,
                [
                    head_pos + Vector((0.22 * side * sc, 0.04 * sc, 0.30 * sc)),
                    head_pos + Vector((0.58 * side * sc, 0.32 * sc, 0.56 * sc)),
                    head_pos + Vector((0.86 * side * sc, 0.14 * sc, 0.42 * sc)),
                    head_pos + Vector((0.76 * side * sc, -0.32 * sc, 0.52 * sc)),
                ],
                r_base=0.165 * sc, r_tip=0.022, samples=24, n_seg=14, ribbed=True, rib_freq=20.0,
            )
            # Crête blindée épaisse en bouclier frontal
            if side > 0:
                _add_armor_plate(
                    bm_horns, head_pos + Vector((0, -0.06 * sc, 0.36 * sc)),
                    (0.36 * sc, 0.48 * sc, 0.16 * sc), rot_euler=(-0.22, 0, 0), taper_top=0.72, ridge_lift=0.35,
                )
        elif cfg.horn_style == "fin":
            # Léviathan Aquatique : grandes crêtes-nageoires profilées vers l'arrière + rayons osseux !
            _add_spline_horn(
                bm_horns,
                [
                    head_pos + Vector((0.18 * side * sc, 0.04 * sc, 0.28 * sc)),
                    head_pos + Vector((0.36 * side * sc, 0.44 * sc, 0.56 * sc)),
                    head_pos + Vector((0.46 * side * sc, 0.94 * sc, 0.72 * sc)),
                    head_pos + Vector((0.42 * side * sc, 1.32 * sc, 0.64 * sc)),
                ],
                r_base=0.095 * sc, r_tip=0.012, samples=18, n_seg=10, flatten_x=0.35, ribbed=False,
            )
            _add_spline_horn(
                bm_horns,
                [
                    head_pos + Vector((0.30 * side * sc, 0.08 * sc, 0.10 * sc)),
                    head_pos + Vector((0.56 * side * sc, 0.48 * sc, 0.16 * sc)),
                    head_pos + Vector((0.68 * side * sc, 0.88 * sc, 0.12 * sc)),
                ],
                r_base=0.064 * sc, r_tip=0.010, samples=12, n_seg=8, flatten_x=0.35, ribbed=False,
            )
        else:
            # Night Stalker : grandes oreilles félines plates larges en double-courbe + 2 paires d'oreillettes
            _add_spline_horn(
                bm_horns,
                [
                    head_pos + Vector((0.24 * side * sc, 0.06 * sc, 0.28 * sc)),
                    head_pos + Vector((0.44 * side * sc, 0.24 * sc, 0.60 * sc)),
                    head_pos + Vector((0.48 * side * sc, 0.44 * sc, 0.92 * sc)),
                    head_pos + Vector((0.38 * side * sc, 0.52 * sc, 1.08 * sc)),
                ],
                r_base=0.160 * sc, r_tip=0.018, samples=16, n_seg=12, flatten_x=0.36, ribbed=False,
            )
            _add_spline_horn(
                bm_horns,
                [
                    head_pos + Vector((0.38 * side * sc, 0.10 * sc, 0.08 * sc)),
                    head_pos + Vector((0.60 * side * sc, 0.28 * sc, 0.16 * sc)),
                    head_pos + Vector((0.74 * side * sc, 0.46 * sc, 0.24 * sc)),
                ],
                r_base=0.072 * sc, r_tip=0.010, samples=10, n_seg=8, flatten_x=0.38, ribbed=False,
            )

        # Crêtes de joues sculptées solidement enracinées dans la mâchoire (zéro lame flottante !)
        if cfg.cheek_frills:
            frill_defs = (
                [(0.12, 0.05, 0.34, 0.26, 0.18), (0.00, 0.06, 0.28, 0.04, 0.16)]
                if is_fury
                else [
                    (0.22, 0.04, 0.62, 0.46, 0.26),
                    (0.09, 0.06, 0.58, 0.18, 0.24),
                    (-0.03, 0.05, 0.46, -0.04, 0.20),
                ]
            )
            for fz, fy, f_len, f_up, f_w in frill_defs:
                # Base profondément ancrée à 0.22*hw (dans l'os de la joue)
                b_pt = head_pos + Vector((0.22 * hw * side, fy * sc, fz * sc))
                t_pt = b_pt + Vector((0.68 * f_len * sc * side, 0.66 * f_len * sc, f_up * f_len * sc))
                _add_blade_fin(bm_horns, b_pt, t_pt, Vector((0, 1, 0)), base_width=f_w * sc, thickness=0.036 * sc)

        # Barbiches / éperons sous la mâchoire bien enracinés le long du menton
        if not is_fury:
            chin_b = jaw_pivot + Vector((0.06 * hw * side, -0.34 * sl, -0.05 * sc))
            chin_t = chin_b + Vector((0.12 * side, 0.26 * sc, -0.15 * sc))
            _add_blade_fin(bm_jaw_teeth, chin_b, chin_t, Vector((0, 1, 0)), base_width=0.14 * sc, thickness=0.022 * sc)

        # Crocs courts et acérés nichés sous la lèvre
        for frac, f_len, f_rad in [(0.86, 0.088 * sc, 0.019 * sc), (0.68, 0.070 * sc, 0.016 * sc), (0.50, 0.058 * sc, 0.013 * sc)]:
            _add_curved_claw(
                bm_horns,
                head_pos + Vector(((0.10 + (1 - frac) * 0.09) * hw * side, -frac * 0.80 * sl, -0.065 * sc)),
                Vector((-0.05 * side, 0.08, -1.0)), Vector((0, 0.22, -0.2)),
                length=f_len, r_base=f_rad, r_tip=0.004, steps=4, n_seg=6,
            )
            _add_curved_claw(
                bm_jaw_teeth,
                jaw_pivot + Vector(((0.08 + (1 - frac) * 0.08) * hw * side, -frac * 0.74 * sl, -0.025 * sc)),
                Vector((-0.04 * side, -0.08, 1.0)), Vector((0, 0.20, 0.2)),
                length=f_len * 0.82, r_base=f_rad * 0.82, r_tip=0.004, steps=4, n_seg=6,
            )

    horns_obj = _new_crisp_obj("Head_Horns", bm_horns, mats["Horn"], subsurf=0, smooth=True, vcol_mode="horn", lm=lm)
    jaw_teeth_obj = _new_crisp_obj("Jaw_Teeth", bm_jaw_teeth, mats["Horn"], subsurf=0, smooth=True, vcol_mode="horn", lm=lm)
    return (
        {
            "skull": skull_obj,
            "jaw": jaw_obj,
            "mouth": mouth_obj,
            "throat": throat_obj,
            "eyes": eyes_obj,
            "pupils": pupils_obj,
            "horns": horns_obj,
            "jaw_teeth": jaw_teeth_obj,
        },
        jaw_pivot,
    )


# ---------------------------------------------------------------------------
# 4. PLASTRON EN CHEVRONS V-GALBÉS (CŒUR INCANDESCENT), CRÊTE & ARME CAUDALE
# ---------------------------------------------------------------------------

def _build_armor_and_crest(
    cfg: ArchetypeConfig,
    lm: Dict[str, object],
    spine_pts: List[Vector],
    mats: Dict[str, bpy.types.Material],
) -> Tuple[bpy.types.Object, bpy.types.Object, bpy.types.Object]:
    bm_belly = bmesh.new()
    bm_spines = bmesh.new()
    bm_fin = bmesh.new()

    chest: Vector = lm["chest"]
    waist: Vector = lm["waist"]
    pelvis: Vector = lm["pelvis"]
    neck_mid: Vector = lm["neck_mid"]
    head: Vector = lm["head"]
    cd: float = lm["cd"]

    belly_ctrl = [
        head + Vector((0, -0.15, -0.17)),
        neck_mid + Vector((0, -0.35 if cfg.stance in ("heroic", "behemoth") else -0.28, -0.02)),
        chest + Vector((0, -0.68 if cfg.stance == "behemoth" else -0.64, 0.16)),
        chest + Vector((0, -0.68 if cfg.stance == "behemoth" else -0.64, -0.22)),
        chest + Vector((0, -0.40, -cd * 0.78)),
        waist + Vector((0, -0.12, -cd * 0.64)),
        pelvis + Vector((0, 0.12, -cd * 0.56)),
    ]
    n_plates = 22
    belly_pts = _catmull_rom(belly_ctrl, n_plates + 1)

    width_mult = 1.06 if cfg.stance in ("heroic", "behemoth") else (0.68 if cfg.stance == "prowl" else 0.74)
    for i in range(n_plates):
        u = i / (n_plates - 1)
        p0 = belly_pts[i]
        p1 = belly_pts[i + 1]
        seg = p1 - p0
        seg_l = seg.length
        if seg_l < 1e-4:
            continue
        t = seg.normalized()
        right = Vector((1, 0, 0))
        out_n = t.cross(right).normalized()

        w = (0.11 + 0.25 * math.sin(u * math.pi)) * width_mult
        thick = 0.050 if cfg.glow_belly else 0.028
        wrap_in = -0.14 if cfg.stance in ("heroic", "behemoth") else -0.11

        def arc_row(base_p: Vector, t_push: float, crest_boost: float, w_scale: float) -> List[Vector]:
            ww = w * w_scale
            return [
                base_p - right * ww + out_n * wrap_in,
                base_p - right * (ww * 0.56) + t * (t_push * 0.48) + out_n * (thick * 0.60),
                base_p + t * t_push + out_n * (thick * crest_boost),
                base_p + right * (ww * 0.56) + t * (t_push * 0.48) + out_n * (thick * 0.60),
                base_p + right * ww + out_n * wrap_in,
            ]

        row_top = arc_row(p0 - t * (seg_l * 0.08), seg_l * 0.32, 0.88, 0.96)
        row_bot = arc_row(p1 + t * (seg_l * 0.10), seg_l * 0.34, 1.38, 1.02)
        row_lip = [v - out_n * 0.052 for v in row_bot]

        vt = [bm_belly.verts.new(v) for v in row_top]
        vb = [bm_belly.verts.new(v) for v in row_bot]
        vl = [bm_belly.verts.new(v) for v in row_lip]

        for k in range(4):
            try:
                bm_belly.faces.new((vt[k], vb[k], vb[k + 1], vt[k + 1]))
                bm_belly.faces.new((vb[k], vl[k], vl[k + 1], vb[k + 1]))
            except ValueError:
                pass

    # Crête dorsale espacée en ailerons de requin acérés + crête de nuque
    n = len(spine_pts)
    sail_bot: List[Vector] = []
    sail_top: List[Vector] = []
    step_idx = 2 if cfg.dorsal_sail else 3
    for i in range(4, n - 3, step_idx):
        p = spine_pts[i]
        t, right, up = _frame_at(spine_pts, i)
        u = i / (n - 1)
        env = math.sin(min(1.0, u * 1.04) * math.pi)
        h_off = 0.10 + 0.24 * env
        sp_len = (0.22 + 0.34 * env) * (1.30 if cfg.dorsal_sail else (0.72 if cfg.stance == "prowl" else 1.05))
        base = p + up * h_off
        tip = base + (up * 0.68 - t * 0.74).normalized() * sp_len
        _add_blade_fin(
            bm_spines,
            base - up * 0.06,
            tip,
            -t,
            base_width=0.18 + 0.20 * env,
            thickness=0.024 + 0.018 * env,
        )
        if cfg.dorsal_sail:
            sail_bot.append(base - up * 0.04)
            sail_top.append(base.lerp(tip, 0.88))

    if cfg.dorsal_sail and len(sail_top) >= 3:
        uv_f = bm_fin.loops.layers.uv.verify()
        vb = [bm_fin.verts.new(v) for v in sail_bot]
        vt = [bm_fin.verts.new(v) for v in sail_top]
        for k in range(len(sail_top) - 1):
            try:
                f = bm_fin.faces.new((vb[k], vb[k + 1], vt[k + 1], vt[k]))
                for loop, uv in zip(
                    f.loops,
                    [
                        (k / len(sail_top), 0.1),
                        ((k + 1) / len(sail_top), 0.1),
                        ((k + 1) / len(sail_top), 0.5),
                        (k / len(sail_top), 0.5),
                    ],
                ):
                    loop[uv_f].uv = uv
            except ValueError:
                pass

    # Arme caudale sculptée iconique par archétype
    tip = spine_pts[0]
    t0, right0, up0 = _frame_at(spine_pts, 1)
    for side in (-1.0, 1.0):
        if cfg.tail_fin == "twin_fins":
            pts = [
                tip + t0 * 0.90 + right0 * (0.03 * side),
                tip + t0 * 0.54 + right0 * (0.72 * side) + up0 * 0.06,
                tip + t0 * 0.04 + right0 * (0.54 * side) + up0 * 0.03,
                tip - t0 * 0.26 + right0 * (0.04 * side),
            ]
        elif cfg.tail_fin == "blade":
            pts = [
                tip + t0 * 0.78 + right0 * (0.02 * side),
                tip + t0 * 0.40 + right0 * (0.44 * side) + up0 * 0.12,
                tip - t0 * 0.54 + right0 * (0.02 * side) + up0 * 0.05,
                tip + t0 * 0.10 + right0 * (0.02 * side),
            ]
        elif cfg.tail_fin == "celestial":
            pts = [
                tip + t0 * 1.06 + right0 * (0.02 * side),
                tip + t0 * 0.60 + right0 * (0.54 * side) + up0 * 0.16,
                tip + t0 * 0.04 + right0 * (0.38 * side) + up0 * 0.10,
                tip - t0 * 0.48 + right0 * (0.03 * side) + up0 * 0.06,
            ]
        elif cfg.tail_fin == "mace":
            # Béhémoth Blindé : lourde massue caudale blindée hérissée de pointes !
            if side > 0:
                _add_ellipsoid(bm_spines, tip + t0 * 0.14, (0.30, 0.34, 0.26))
                for ang_deg in (-65, 0, 65, 130, -130):
                    ar = math.radians(ang_deg)
                    s_dir = (right0 * math.sin(ar) + up0 * math.cos(ar) - t0 * 0.35).normalized()
                    _add_blade_fin(
                        bm_spines,
                        tip + t0 * 0.12 + s_dir * 0.18,
                        tip + t0 * 0.12 + s_dir * 0.58,
                        -t0, base_width=0.18, thickness=0.045,
                    )
            pts = [
                tip + t0 * 0.44 + right0 * (0.04 * side),
                tip + t0 * 0.18 + right0 * (0.30 * side),
                tip - t0 * 0.18 + right0 * (0.16 * side),
                tip + t0 * 0.06 + right0 * (0.04 * side),
            ]
        elif cfg.tail_fin == "mermaid":
            # Léviathan Aquatique : large nageoire caudale en croissant fluide
            pts = [
                tip + t0 * 1.12 + right0 * (0.02 * side),
                tip + t0 * 0.62 + right0 * (0.68 * side) + up0 * 0.10,
                tip - t0 * 0.18 + right0 * (0.76 * side) + up0 * 0.06,
                tip - t0 * 0.36 + right0 * (0.06 * side) + up0 * 0.02,
            ]
        else:
            pts = [
                tip + t0 * 0.74 + right0 * (0.02 * side),
                tip + t0 * 0.34 + right0 * (0.48 * side) + up0 * 0.06,
                tip - t0 * 0.52 + right0 * (0.02 * side) + up0 * 0.02,
                tip + t0 * 0.12 + right0 * (0.02 * side),
            ]
        vt = [bm_fin.verts.new(v + up0 * 0.024) for v in pts]
        vb = [bm_fin.verts.new(v - up0 * 0.024) for v in pts]
        try:
            bm_fin.faces.new(vt if side > 0 else list(reversed(vt)))
            bm_fin.faces.new(list(reversed(vb)) if side > 0 else vb)
            for k in range(len(pts)):
                kn = (k + 1) % len(pts)
                bm_fin.faces.new((vt[k], vb[k], vb[kn], vt[kn]))
        except ValueError:
            pass

    belly_obj = _new_crisp_obj("Body_Belly", bm_belly, mats["Belly"], subsurf=0, smooth=True, vcol_mode="belly", lm=lm)
    spines_obj = _new_crisp_obj("Dorsal_Spines", bm_spines, mats["Horn"], subsurf=0, smooth=True, vcol_mode="horn", lm=lm)
    fin_obj = _new_crisp_obj("Tail_Fin_Membrane", bm_fin, mats["Membrane"], subsurf=1, smooth=True, vcol_mode="membrane", lm=lm)
    return belly_obj, spines_obj, fin_obj


# ---------------------------------------------------------------------------
# 5. AILES CATHÉDRALE & FURTIVES AAA (PROPATAGIUM + DOUBLE GRIFFE + SSS MEMBRANE)
# ---------------------------------------------------------------------------

def _build_cathedral_wings(
    cfg: ArchetypeConfig,
    lm: Dict[str, object],
    mats: Dict[str, bpy.types.Material],
) -> Tuple[bpy.types.Object, bpy.types.Object, bpy.types.Object, Dict[str, List[Vector]]]:
    bm_arms = bmesh.new()
    bm_web = bmesh.new()
    bm_claws = bmesh.new()
    uv_web = bm_web.loops.layers.uv.verify()
    wing_joints: Dict[str, List[Vector]] = {}

    chest: Vector = lm["chest"]
    ws = cfg.wing_scale
    is_prowl = cfg.stance == "prowl"
    is_ice = cfg.stance == "wyvern"

    for side, tag in ((1.0, "L"), (-1.0, "R")):
        shld = chest + Vector((0.46 * side, 0.16, 0.34))
        if is_prowl:
            elbow = chest + Vector((1.28 * ws * side, 0.36, 0.56))
            wrist = chest + Vector((2.38 * ws * side, 0.12, 0.90))
            tip = chest + Vector((4.36 * ws * side, 0.66, 0.30))
        elif is_ice:
            elbow = chest + Vector((0.94 * ws * side, 0.44, 1.04))
            wrist = chest + Vector((2.00 * ws * side, 0.24, 2.32 * ws))
            tip = chest + Vector((4.06 * ws * side, 0.52, 2.74 * ws))
        else:
            elbow = chest + Vector((1.00 * ws * side, 0.48, 1.06))
            wrist = chest + Vector((2.02 * ws * side, 0.26, 2.20 * ws))
            tip = chest + Vector((4.08 * ws * side, 0.58, 2.44 * ws))

        wing_joints[tag] = [shld, elbow, wrist, tip]

        # Bras musculaire épais avec nœud de coude et articulation de poignet sculptés
        arm_pts = _catmull_rom([shld, elbow, wrist], 16)
        arm_r = [
            (
                (0.22 * (1 - 0.46 * u)) * (1.0 + 0.14 * math.exp(-((u - 0.50) / 0.12) ** 2) + 0.18 * math.exp(-((u - 1.0) / 0.10) ** 2)),
                (0.20 * (1 - 0.46 * u)) * (1.0 + 0.12 * math.exp(-((u - 0.50) / 0.12) ** 2) + 0.16 * math.exp(-((u - 1.0) / 0.10) ** 2)),
            )
            for u in (k / (len(arm_pts) - 1) for k in range(len(arm_pts)))
        ]
        _build_tapered_tube(bm_arms, arm_pts, arm_r, n_seg=12, u_repeat=2.4)

        # Double griffe de pouce (alula) acérée au sommet du poignet d'aile !
        _add_curved_claw(
            bm_claws,
            wrist + Vector((0.02 * side, -0.06, 0.09)),
            Vector((0.28 * side, -0.45, 0.88)),
            Vector((0.08 * side, -0.52, -0.36)),
            length=0.52 if not is_prowl else 0.36,
            r_base=0.068, r_tip=0.008,
        )
        _add_curved_claw(
            bm_claws,
            wrist + Vector((-0.06 * side, -0.02, 0.04)),
            Vector((-0.18 * side, -0.58, 0.72)),
            Vector((0.0, -0.45, -0.45)),
            length=0.28 if not is_prowl else 0.20,
            r_base=0.042, r_tip=0.006,
        )

        # 4 phalanges courbes rigoureusement monotones + nœuds phalangiens subtils !
        if is_prowl:
            finger_defs = [
                [wrist, wrist.lerp(tip, 0.50) + Vector((0, -0.10, 0.26)), tip],
                [wrist, wrist + Vector((1.14 * ws * side, 0.32, -0.30)), wrist + Vector((1.52 * ws * side, 0.80, -0.96))],
                [wrist, wrist + Vector((0.58 * ws * side, 0.36, -0.46)), wrist + Vector((0.76 * ws * side, 0.86, -1.24))],
                [wrist, wrist + Vector((0.10 * ws * side, 0.36, -0.50)), wrist + Vector((0.18 * ws * side, 0.82, -1.24))],
            ]
        else:
            finger_defs = [
                [wrist, wrist.lerp(tip, 0.50) + Vector((0, -0.12, 0.34)), tip],
                [wrist, wrist + Vector((1.24 * ws * side, 0.26, -0.24)), wrist + Vector((1.76 * ws * side, 0.64, -1.16))],
                [wrist, wrist + Vector((0.74 * ws * side, 0.32, -0.56)), wrist + Vector((1.06 * ws * side, 0.76, -1.68))],
                [wrist, wrist + Vector((0.28 * ws * side, 0.34, -0.72)), wrist + Vector((0.44 * ws * side, 0.76, -1.80))],
            ]

        finger_curves: List[List[Vector]] = []
        for f_idx, ctrl in enumerate(finger_defs):
            curve = _catmull_rom(ctrl, 16)
            finger_curves.append(curve)
            r0 = 0.074 if f_idx == 0 else 0.048
            r1 = 0.012 if f_idx == 0 else 0.010
            radii = [
                (
                    (r0 * (1 - u) + r1 * u) * (1.0 + 0.16 * math.exp(-((u - 0.45) / 0.09) ** 2)),
                    (r0 * (1 - u) + r1 * u) * 0.90,
                )
                for u in (k / (len(curve) - 1) for k in range(len(curve)))
            ]
            _build_tapered_tube(bm_arms, curve, radii, n_seg=8, u_repeat=1.8)

        def add_panel(ca: List[Vector], cb: List[Vector], scallop_ratio: float, p_idx: int) -> None:
            nu, nv = len(ca), 11
            grid: List[List[bmesh.types.BMVert]] = []
            avg_span = 0.5 * ((ca[-1] - ca[0]).length + (cb[-1] - cb[0]).length)
            max_scallop = avg_span * scallop_ratio
            for iu in range(nu):
                u = iu / (nu - 1)
                pa, pb = ca[iu], cb[iu]
                row = []
                for iv in range(nv):
                    v = iv / (nv - 1)
                    p = pa.lerp(pb, v)
                    arch = 4.0 * v * (1.0 - v)
                    if max_scallop > 1e-4:
                        dw = wrist - p
                        if dw.length > 1e-4:
                            p = p + dw.normalized() * (max_scallop * (u ** 1.45) * arch)
                    camber = (0.058 * arch + 0.010 * math.sin(v * math.pi * 3)) * math.sin(u * math.pi)
                    p = p + Vector((0.0, -camber, camber * 0.30))
                    row.append(bm_web.verts.new(p))
                grid.append(row)
            for iu in range(nu - 1):
                u0, u1 = iu / (nu - 1), (iu + 1) / (nu - 1)
                for iv in range(nv - 1):
                    v0 = (p_idx + iv / (nv - 1)) * 0.25
                    v1 = (p_idx + (iv + 1) / (nv - 1)) * 0.25
                    v00, v01 = grid[iu][iv], grid[iu][iv + 1]
                    v11, v10 = grid[iu + 1][iv + 1], grid[iu + 1][iv]
                    try:
                        if side > 0:
                            f = bm_web.faces.new((v00, v01, v11, v10))
                            uvs = [(u0, v0), (u0, v1), (u1, v1), (u1, v0)]
                        else:
                            f = bm_web.faces.new((v00, v10, v11, v01))
                            uvs = [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]
                        for loop, uv in zip(f.loops, uvs):
                            loop[uv_web].uv = uv
                    except ValueError:
                        pass

        add_panel(finger_curves[0], finger_curves[1], 0.17, 0)
        add_panel(finger_curves[1], finger_curves[2], 0.15, 1)
        add_panel(finger_curves[2], finger_curves[3], 0.13, 2)

        flank_anchor = lm["waist"] + Vector((0.50 * side, 0.22, 0.08))
        inner_body_edge = _catmull_rom([wrist, elbow, shld, flank_anchor], 16)
        add_panel(finger_curves[3], inner_body_edge, 0.0, 3)

        # Propatagium : fine membrane tendue devant le bras d'aile (épaule -> poignet, signature anatomique !)
        lead_curve = _catmull_rom([shld, shld.lerp(wrist, 0.5) + Vector((0.0, -0.14, 0.06)), wrist], 10)
        arm_sub = _catmull_rom([shld, elbow, wrist], 10)
        add_panel(lead_curve, arm_sub, 0.0, 0)

    # Soude les coutures entre panneaux sur chaque phalange + grille haute résolution sans subsurf -> pointes gothiques RASOIR zéro pli !
    bmesh.ops.remove_doubles(bm_web, verts=bm_web.verts, dist=0.004)
    arms_obj = _new_crisp_obj("Wings_Arms", bm_arms, mats["Hide"], subsurf=1, smooth=True, vcol_mode="hide", lm=lm)
    web_obj = _new_crisp_obj("Wings_Membrane", bm_web, mats["Membrane"], subsurf=0, smooth=True, vcol_mode="membrane", lm=lm)
    claws_obj = _new_crisp_obj("Wings_Claws", bm_claws, mats["Horn"], subsurf=0, smooth=True, vcol_mode="horn", lm=lm)
    return arms_obj, web_obj, claws_obj, wing_joints


# ---------------------------------------------------------------------------
# 6. ARMATURE, SKINNING & 7 ANIMATIONS NLA
# ---------------------------------------------------------------------------

def _build_armature(
    lm: Dict[str, object],
    spine_pts: List[Vector],
    jaw_pivot: Vector,
    leg_joints: Dict[str, List[Vector]],
    wing_joints: Dict[str, List[Vector]],
) -> Tuple[bpy.types.Object, Dict[str, Tuple[Vector, Vector]]]:
    arm_data = bpy.data.armatures.new("DragonArmature")
    arm_obj = bpy.data.objects.new("DragonArmature", arm_data)
    bpy.context.collection.objects.link(arm_obj)
    bpy.context.view_layer.objects.active = arm_obj
    arm_obj.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")

    eb = arm_data.edit_bones
    bone_segs: Dict[str, Tuple[Vector, Vector]] = {}

    def add_bone(name: str, head: Vector, tail: Vector, parent: str | None = None) -> None:
        b = eb.new(name)
        b.head = head
        if (tail - head).length < 0.05:
            tail = head + Vector((0, -0.15, 0))
        b.tail = tail
        if parent and parent in eb:
            b.parent = eb[parent]
        bone_segs[name] = (head.copy(), tail.copy())

    chest: Vector = lm["chest"]
    waist: Vector = lm["waist"]
    pelvis: Vector = lm["pelvis"]
    neck_mid: Vector = lm["neck_mid"]
    head: Vector = lm["head"]

    add_bone("Root", Vector((0, 0, 0)), Vector((0, -0.4, 0)))
    add_bone("Pelvis", pelvis, waist, "Root")
    add_bone("Spine", waist, chest, "Pelvis")
    add_bone("Chest", chest, neck_mid, "Spine")
    add_bone("Neck1", neck_mid, neck_mid.lerp(head, 0.55), "Chest")
    add_bone("Neck2", neck_mid.lerp(head, 0.55), head, "Neck1")
    add_bone("Head", head, head + Vector((0, -0.82, -0.05)), "Neck2")
    add_bone("Jaw", jaw_pivot, jaw_pivot + Vector((0, -0.80, -0.05)), "Head")

    n = len(spine_pts)
    t_idx = [int(n * 0.40), int(n * 0.30), int(n * 0.20), int(n * 0.10), 0]
    parent_t = "Pelvis"
    for k in range(4):
        bname = f"Tail{k + 1}"
        add_bone(bname, spine_pts[t_idx[k]], spine_pts[t_idx[k + 1]], parent_t)
        parent_t = bname

    for tag in ("L", "R"):
        shld, elbow, wrist, tip = wing_joints[tag]
        add_bone(f"WingShoulder.{tag}", shld, elbow, "Chest")
        add_bone(f"WingElbow.{tag}", elbow, wrist, f"WingShoulder.{tag}")
        add_bone(f"WingWrist.{tag}", wrist, tip, f"WingElbow.{tag}")
        mid = wrist.lerp(tip, 0.55)
        add_bone(f"WingTip.{tag}", mid, tip + Vector((0.3 * (1 if tag == "L" else -1), 0.2, -0.15)), f"WingWrist.{tag}")

    for tag in ("L", "R"):
        hip, knee, hock, ankle = leg_joints[f"Hind_{tag}"]
        add_bone(f"HindHip.{tag}", hip, knee, "Pelvis")
        add_bone(f"HindKnee.{tag}", knee, hock, f"HindHip.{tag}")
        add_bone(f"HindAnkle.{tag}", hock, ankle, f"HindKnee.{tag}")

        fsh, fel, fwr = leg_joints[f"Fore_{tag}"]
        add_bone(f"ForeShld.{tag}", fsh, fel, "Chest")
        add_bone(f"ForeElbow.{tag}", fel, fwr, f"ForeShld.{tag}")

    bpy.ops.object.mode_set(mode="OBJECT")
    arm_obj.select_set(False)
    return arm_obj, bone_segs


def _dist_to_segment(p: Vector, a: Vector, b: Vector) -> float:
    ab = b - a
    len2 = ab.length_squared
    if len2 < 1e-8:
        return (p - a).length
    t = max(0.0, min(1.0, (p - a).dot(ab) / len2))
    return (p - (a + ab * t)).length


def _skin_object(
    obj: bpy.types.Object,
    arm_obj: bpy.types.Object,
    bone_segs: Dict[str, Tuple[Vector, Vector]],
    allowed_bones: Sequence[str],
    falloff: float = 0.34,
) -> None:
    obj.parent = arm_obj
    mod = obj.modifiers.new("Armature", "ARMATURE")
    mod.object = arm_obj
    vgroups = {b: obj.vertex_groups.new(name=b) for b in allowed_bones}
    mesh = obj.data

    if len(allowed_bones) == 1:
        vgroups[allowed_bones[0]].add([v.index for v in mesh.vertices], 1.0, "REPLACE")
        return

    segs = [(b, bone_segs[b][0], bone_segs[b][1]) for b in allowed_bones]
    for v in mesh.vertices:
        p = v.co
        scored = [(_dist_to_segment(p, a, bb), b) for b, a, bb in segs]
        scored.sort(key=lambda x: x[0])
        top = scored[:3]
        d_min = top[0][0]
        raw_w = [(math.exp(-((d - d_min) / max(0.05, falloff)) ** 1.7), b) for d, b in top]
        total = sum(w for w, _ in raw_w)
        if total <= 1e-8:
            vgroups[top[0][1]].add([v.index], 1.0, "REPLACE")
        else:
            for w, b in raw_w:
                wn = w / total
                if wn >= 0.015:
                    vgroups[b].add([v.index], wn, "REPLACE")


def _build_animations(arm_obj: bpy.types.Object) -> None:
    bpy.context.view_layer.objects.active = arm_obj
    arm_obj.select_set(True)
    bpy.ops.object.mode_set(mode="POSE")
    for pb in arm_obj.pose.bones:
        pb.rotation_mode = "XYZ"
    if not arm_obj.animation_data:
        arm_obj.animation_data_create()
    bpy.context.scene.render.fps = 24

    def record_action(name: str, frames: int, pose_fn) -> None:
        action = bpy.data.actions.new(name=name)
        arm_obj.animation_data.action = action
        for f in range(frames + 1):
            t = f / frames
            for pb in arm_obj.pose.bones:
                pb.location = (0.0, 0.0, 0.0)
                pb.rotation_euler = (0.0, 0.0, 0.0)
            pose_fn(arm_obj.pose.bones, t)
            for pb in arm_obj.pose.bones:
                if pb.location.length > 1e-6 or any(abs(a) > 1e-6 for a in pb.rotation_euler):
                    pb.keyframe_insert(data_path="rotation_euler", frame=f + 1)
                    if pb.name == "Root":
                        pb.keyframe_insert(data_path="location", frame=f + 1)
        track = arm_obj.animation_data.nla_tracks.new()
        track.name = name
        strip = track.strips.new(name, 1, action)
        strip.action_frame_start = 1
        strip.action_frame_end = frames + 1
        arm_obj.animation_data.action = None

    def set_rot(bones, name: str, rx: float = 0.0, ry: float = 0.0, rz: float = 0.0) -> None:
        pb = bones.get(name)
        if pb:
            pb.rotation_euler = Euler((rx, ry, rz), "XYZ")

    def set_wing_sym(bones, sh_x: float, sh_z: float, el_x: float, wr_x: float, tip_x: float) -> None:
        set_rot(bones, "WingShoulder.L", rx=sh_x, rz=sh_z)
        set_rot(bones, "WingShoulder.R", rx=sh_x, rz=-sh_z)
        set_rot(bones, "WingElbow.L", rx=el_x)
        set_rot(bones, "WingElbow.R", rx=el_x)
        set_rot(bones, "WingWrist.L", rx=wr_x)
        set_rot(bones, "WingWrist.R", rx=wr_x)
        set_rot(bones, "WingTip.L", rx=tip_x)
        set_rot(bones, "WingTip.R", rx=tip_x)

    def pose_idle(bones, t: float) -> None:
        w = 2 * math.pi * t
        s, c = math.sin(w), math.cos(w)
        set_rot(bones, "Chest", rx=0.03 * s)
        set_rot(bones, "Neck1", rx=-0.04 * s, rz=0.06 * math.sin(w * 0.5))
        set_rot(bones, "Head", rx=0.04 * s, rz=0.09 * s)
        set_rot(bones, "Jaw", rx=0.04 * max(0.0, s))
        set_wing_sym(bones, sh_x=0.06 * s, sh_z=0.06 * c, el_x=0.05 * c, wr_x=0.06 * s, tip_x=0.08 * c)
        for k in range(1, 5):
            set_rot(bones, f"Tail{k}", rx=0.03 * math.sin(w - k * 0.7), rz=0.10 * math.sin(w - k * 0.8))

    def pose_perch(bones, t: float) -> None:
        w = 2 * math.pi * t
        s = math.sin(w)
        set_rot(bones, "Chest", rx=0.04 + 0.025 * s)
        set_rot(bones, "Neck1", rx=-0.05 + 0.03 * s)
        set_rot(bones, "Head", rx=0.05, rz=0.12 * s)
        set_wing_sym(bones, sh_x=-0.10 + 0.04 * s, sh_z=0.18, el_x=-0.18, wr_x=-0.08, tip_x=0.05 * s)
        for k in range(1, 5):
            set_rot(bones, f"Tail{k}", rx=-0.05 + 0.03 * math.sin(w - k * 0.6), rz=0.08 * math.sin(w - k * 0.8))

    def pose_fly(bones, t: float) -> None:
        w = 2 * math.pi * t
        stroke = math.sin(w) + 0.20 * math.sin(2 * w)
        lag1 = math.sin(w - 0.65)
        lag2 = math.sin(w - 1.25)
        lift = math.sin(w - 1.35)
        bones["Root"].location = Vector((0, 0, 0.24 * lift))
        set_rot(bones, "Pelvis", rx=-0.10 + 0.07 * lift)
        set_rot(bones, "Chest", rx=0.08 - 0.06 * stroke)
        set_rot(bones, "Neck1", rx=-0.08 + 0.07 * lag1)
        set_wing_sym(
            bones,
            sh_x=0.12 + 0.56 * stroke,
            sh_z=-0.06 + 0.14 * math.cos(w),
            el_x=-0.10 + 0.36 * lag1,
            wr_x=0.04 + 0.32 * lag2,
            tip_x=0.28 * math.sin(w - 1.6),
        )
        for tag in ("L", "R"):
            set_rot(bones, f"HindHip.{tag}", rx=0.45)
            set_rot(bones, f"HindKnee.{tag}", rx=-0.35)
            set_rot(bones, f"ForeShld.{tag}", rx=0.48)
            set_rot(bones, f"ForeElbow.{tag}", rx=-0.50)
        for k in range(1, 5):
            set_rot(bones, f"Tail{k}", rx=0.10 * math.sin(w - 1.0 - k * 0.7), rz=0.08 * math.sin(w - k * 0.8))

    def pose_spawn(bones, t: float) -> None:
        e = 1.0 - (1.0 - t) ** 3
        flare = math.sin(t * math.pi)
        bones["Root"].location = Vector((0, 0.30 * (1 - e), 0.42 * (1 - e)))
        set_rot(bones, "Chest", rx=0.16 * flare)
        set_rot(bones, "Head", rx=0.10 * flare)
        set_wing_sym(bones, sh_x=0.48 * math.sin(t * math.pi * 2) * (1 - 0.5 * t), sh_z=-0.20 * flare, el_x=0.18 * flare, wr_x=0.16 * flare, tip_x=0.16 * flare)

    def pose_alert(bones, t: float) -> None:
        snap = math.sin(t * math.pi)
        set_rot(bones, "Chest", rx=0.08 * snap)
        set_rot(bones, "Neck1", rx=-0.10 * snap)
        set_rot(bones, "Head", rx=0.08 * snap, rz=0.14 * math.sin(t * math.pi * 2))
        set_rot(bones, "Jaw", rx=0.22 * snap)
        set_wing_sym(bones, sh_x=0.22 * snap, sh_z=-0.12 * snap, el_x=0.12 * snap, wr_x=0.10 * snap, tip_x=0.10 * snap)

    def pose_roar(bones, t: float) -> None:
        if t < 0.28:
            amp = math.sin((t / 0.28) * math.pi * 0.5)
        elif t < 0.74:
            amp = 1.0
        else:
            amp = math.cos(((t - 0.74) / 0.26) * math.pi * 0.5)
        tremor = 0.035 * math.sin(t * math.pi * 16.0) * amp
        set_rot(bones, "Chest", rx=-0.06 * amp)
        set_rot(bones, "Neck1", rx=0.10 * amp + tremor)
        set_rot(bones, "Neck2", rx=-0.08 * amp)
        set_rot(bones, "Head", rx=-0.14 * amp + tremor * 1.2, rz=tremor * 1.4)
        set_rot(bones, "Jaw", rx=0.76 * amp + abs(tremor) * 0.5)
        set_wing_sym(bones, sh_x=0.26 * amp, sh_z=-0.22 * amp, el_x=0.16 * amp, wr_x=0.14 * amp, tip_x=0.12 * amp + tremor)

    def pose_fly_away(bones, t: float) -> None:
        w = 2 * math.pi * (t * 2.0)
        stroke = math.sin(w)
        bones["Root"].location = Vector((0, -0.3 * t, 0.55 * t * t))
        set_rot(bones, "Chest", rx=0.12 - 0.10 * stroke)
        set_wing_sym(bones, sh_x=0.16 + 0.60 * stroke, sh_z=-0.10, el_x=-0.10 + 0.40 * math.sin(w - 0.6), wr_x=0.34 * math.sin(w - 1.2), tip_x=0.28 * math.sin(w - 1.5))

    def pose_breath(bones, t: float) -> None:
        # Souffle élémentaire : inspiration profonde puis projection du cou vers l'avant, gueule grande ouverte + ailes déployées !
        if t < 0.24:
            # Inspiration (recul poitrail + cou)
            k = math.sin((t / 0.24) * math.pi * 0.5)
            set_rot(bones, "Chest", rx=-0.16 * k)
            set_rot(bones, "Neck1", rx=-0.22 * k)
            set_rot(bones, "Head", rx=-0.10 * k)
            set_rot(bones, "Jaw", rx=0.18 * k)
            set_wing_sym(bones, sh_x=-0.18 * k, sh_z=0.18 * k, el_x=-0.12 * k, wr_x=-0.08 * k, tip_x=-0.06 * k)
        elif t < 0.80:
            # Souffle intense vers l'avant
            u = (t - 0.24) / 0.56
            amp = math.sin(min(1.0, u * 4.0) * math.pi * 0.5)
            vib = 0.03 * math.sin(t * math.pi * 24.0) * amp
            set_rot(bones, "Chest", rx=0.14 * amp)
            set_rot(bones, "Neck1", rx=0.22 * amp + vib)
            set_rot(bones, "Neck2", rx=0.14 * amp)
            set_rot(bones, "Head", rx=-0.26 * amp + vib * 1.4, rz=0.10 * math.sin(u * math.pi * 2.0))
            set_rot(bones, "Jaw", rx=0.84 * amp + abs(vib))
            set_wing_sym(bones, sh_x=0.34 * amp, sh_z=-0.28 * amp, el_x=0.22 * amp, wr_x=0.18 * amp, tip_x=0.16 * amp + vib)
        else:
            k = math.cos(((t - 0.80) / 0.20) * math.pi * 0.5)
            set_rot(bones, "Chest", rx=0.14 * k)
            set_rot(bones, "Neck1", rx=0.22 * k)
            set_rot(bones, "Head", rx=-0.26 * k)
            set_rot(bones, "Jaw", rx=0.84 * k)
            set_wing_sym(bones, sh_x=0.34 * k, sh_z=-0.28 * k, el_x=0.22 * k, wr_x=0.18 * k, tip_x=0.16 * k)

    def pose_sleep(bones, t: float) -> None:
        # Mode Gardien Focus / Veille calme : posé bas, ailes repliées, tête baissée, respiration lente
        w = 2 * math.pi * t
        br = math.sin(w)
        bones["Root"].location = Vector((0, 0, -0.34 + 0.02 * br))
        set_rot(bones, "Chest", rx=0.18 + 0.03 * br)
        set_rot(bones, "Neck1", rx=0.36 + 0.03 * br)
        set_rot(bones, "Neck2", rx=0.34)
        set_rot(bones, "Head", rx=0.22 + 0.02 * br, rz=0.22)
        set_wing_sym(bones, sh_x=-0.38 + 0.02 * br, sh_z=0.38, el_x=-0.36, wr_x=-0.24, tip_x=-0.12)
        for tag in ("L", "R"):
            set_rot(bones, f"ForeShld.{tag}", rx=-0.32)
            set_rot(bones, f"ForeElbow.{tag}", rx=0.45)
            set_rot(bones, f"HindHip.{tag}", rx=-0.28)
        for k in range(1, 5):
            set_rot(bones, f"Tail{k}", rx=-0.06, rz=0.22)

    def pose_happy(bones, t: float) -> None:
        # Joie (caresse / friandise) : petits sauts joyeux, battements d'ailes rapides et queue qui remue !
        w = 2 * math.pi * t
        hop = abs(math.sin(w * 2.0))
        bones["Root"].location = Vector((0, 0, 0.22 * hop))
        set_rot(bones, "Chest", rx=-0.10 * hop)
        set_rot(bones, "Neck1", rx=-0.08 * hop, rz=0.14 * math.sin(w * 2.0))
        set_rot(bones, "Head", rx=-0.06 * hop, ry=0.18 * math.sin(w * 2.0), rz=0.18 * math.sin(w * 2.0))
        set_rot(bones, "Jaw", rx=0.26 * hop)
        set_wing_sym(bones, sh_x=0.32 * math.sin(w * 3.0), sh_z=-0.10, el_x=0.20 * math.sin(w * 3.0 - 0.4), wr_x=0.16 * math.sin(w * 3.0 - 0.8), tip_x=0.14 * math.sin(w * 3.0 - 1.1))
        for k in range(1, 5):
            set_rot(bones, f"Tail{k}", rx=0.06 * hop, rz=0.28 * math.sin(w * 3.0 - k * 0.5))

    record_action("Idle", 48, pose_idle)
    record_action("Perch", 48, pose_perch)
    record_action("Fly", 32, pose_fly)
    record_action("Spawn", 36, pose_spawn)
    record_action("Alert", 28, pose_alert)
    record_action("Roar", 42, pose_roar)
    record_action("FlyAway", 36, pose_fly_away)
    record_action("Breath", 48, pose_breath)
    record_action("Sleep", 48, pose_sleep)
    record_action("Happy", 36, pose_happy)

    bpy.ops.object.mode_set(mode="OBJECT")
    arm_obj.select_set(False)


# ---------------------------------------------------------------------------
# Assemblage complet, export GLB & rendu studio Cycles HQ
# ---------------------------------------------------------------------------

def build_dragon_scene(archetype: str = "western_drake") -> bpy.types.Object:
    if archetype not in ARCHETYPES:
        raise ValueError(f"Archétype inconnu : {archetype} (choix : {list(ARCHETYPES)})")
    cfg = ARCHETYPES[archetype]

    bpy.ops.wm.read_factory_settings(use_empty=True)
    mats = _create_materials(cfg)
    lm = _pose_landmarks(cfg)

    body_obj, armor_obj, claws_obj, leg_joints, spine_pts = _build_sculpted_body_and_limbs(cfg, lm, mats)
    head_objs, jaw_pivot = _build_head_sculpt(cfg, lm["head"], mats, lm)
    belly_obj, spines_obj, fin_obj = _build_armor_and_crest(cfg, lm, spine_pts, mats)
    wing_arms_obj, wing_web_obj, wing_claws_obj, wing_joints = _build_cathedral_wings(cfg, lm, mats)

    arm_obj, bone_segs = _build_armature(lm, spine_pts, jaw_pivot, leg_joints, wing_joints)

    body_bones = [
        "Pelvis", "Spine", "Chest", "Neck1", "Neck2",
        "Tail1", "Tail2", "Tail3", "Tail4",
        "HindHip.L", "HindKnee.L", "HindAnkle.L",
        "HindHip.R", "HindKnee.R", "HindAnkle.R",
        "ForeShld.L", "ForeElbow.L", "ForeShld.R", "ForeElbow.R",
    ]
    leg_bones = [b for b in bone_segs if b.startswith(("Hind", "Fore"))]
    wing_bones = [b for b in bone_segs if b.startswith("Wing")]
    spine_bones = ["Pelvis", "Spine", "Chest", "Neck1", "Neck2", "Tail1", "Tail2", "Tail3", "Tail4"]

    _skin_object(body_obj, arm_obj, bone_segs, body_bones, falloff=0.38)
    _skin_object(armor_obj, arm_obj, bone_segs, body_bones, falloff=0.28)
    _skin_object(claws_obj, arm_obj, bone_segs, leg_bones + ["Chest"], falloff=0.26)
    _skin_object(belly_obj, arm_obj, bone_segs, ["Pelvis", "Spine", "Chest", "Neck1", "Neck2"], falloff=0.36)
    _skin_object(spines_obj, arm_obj, bone_segs, spine_bones + ["Head"], falloff=0.30)
    _skin_object(fin_obj, arm_obj, bone_segs, spine_bones if cfg.dorsal_sail else ["Tail3", "Tail4"], falloff=0.36)

    for k in ("skull", "eyes", "pupils", "horns", "throat"):
        _skin_object(head_objs[k], arm_obj, bone_segs, ["Head"], falloff=0.2)
    for k in ("jaw", "mouth", "jaw_teeth"):
        _skin_object(head_objs[k], arm_obj, bone_segs, ["Jaw"], falloff=0.2)

    _skin_object(wing_arms_obj, arm_obj, bone_segs, wing_bones + ["Chest"], falloff=0.34)
    _skin_object(wing_claws_obj, arm_obj, bone_segs, ["WingWrist.L", "WingWrist.R"], falloff=0.22)
    _skin_object(wing_web_obj, arm_obj, bone_segs, wing_bones + ["Chest"], falloff=0.42)

    _build_animations(arm_obj)
    return arm_obj


def export_dragon_glb(archetype: str, out_path: str) -> Dict[str, object]:
    arm_obj = build_dragon_scene(archetype)
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.export_scene.gltf(
        filepath=out_path,
        export_format="GLB",
        export_yup=True,
        export_animations=True,
        export_skins=True,
        export_materials="EXPORT",
        export_normals=True,
        export_texcoords=True,
        export_vertex_color="MATERIAL",
        export_apply=False,
    )
    verts = sum(len(o.data.vertices) for o in bpy.data.objects if o.type == "MESH")
    tris = sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in bpy.data.objects if o.type == "MESH")
    return {
        "archetype": archetype,
        "out": out_path,
        "bytes": os.path.getsize(out_path),
        "bones": len(arm_obj.data.bones),
        "animations": [t.name for t in arm_obj.animation_data.nla_tracks],
        "verts": verts,
        "tris": tris,
    }


def render_preview_png(
    archetype: str,
    out_png: str,
    res: int = 512,
    samples: int = 48,
    cam_mode: str = "hero",
    action_frame: Tuple[str, int] | None = None,
) -> str:
    arm_obj = build_dragon_scene(archetype)
    sc = bpy.context.scene

    if action_frame:
        act_name, frame_num = action_frame
        for tr in arm_obj.animation_data.nla_tracks:
            tr.mute = tr.name != act_name
        sc.frame_set(frame_num)
    else:
        for tr in arm_obj.animation_data.nla_tracks:
            tr.mute = True
        sc.frame_set(1)

    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    sc.render.resolution_x = res
    sc.render.resolution_y = res
    sc.render.film_transparent = True
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGBA"
    sc.view_settings.view_transform = "AgX"

    world = bpy.data.worlds.new("PreviewWorld")
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.04, 0.05, 0.08, 1.0)
        bg.inputs["Strength"].default_value = 0.68
    sc.world = world

    def add_light(name: str, loc: Vec3, energy: float, size: float, color: Tuple[float, float, float]) -> None:
        ld = bpy.data.lights.new(name, type="AREA")
        ld.energy = energy
        ld.size = size
        ld.color = color
        lo = bpy.data.objects.new(name, ld)
        bpy.context.collection.objects.link(lo)
        lo.location = loc
        lo.rotation_euler = (Vector((0, -0.4, 1.8)) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()

    add_light("Key", (5.4, -9.0, 6.6), 2400, 3.6, (1.0, 0.94, 0.86))
    add_light("Fill", (-6.4, -6.0, 3.4), 820, 4.8, (0.68, 0.82, 1.0))
    add_light("Rim", (-1.8, 7.2, 6.0), 2100, 3.2, (0.88, 0.95, 1.0))

    cam_d = bpy.data.cameras.new("PreviewCam")
    cam_d.lens = 50 if cam_mode == "closeup" else 44
    cam_o = bpy.data.objects.new("PreviewCam", cam_d)
    bpy.context.collection.objects.link(cam_o)

    if cam_mode == "closeup":
        lm = _pose_landmarks(ARCHETYPES[archetype])
        hp: Vector = lm["head"]
        cam_o.location = (hp.x + 1.65, hp.y - 3.25, hp.z + 0.18)
        cam_o.rotation_euler = (hp + Vector((0, -0.22, 0.14)) - cam_o.location).to_track_quat("-Z", "Y").to_euler()
    else:
        cam_o.location = (3.4, -10.8, 2.75)
        cam_o.rotation_euler = (Vector((0.05, -0.1, 1.88)) - cam_o.location).to_track_quat("-Z", "Y").to_euler()
    sc.camera = cam_o

    os.makedirs(os.path.dirname(os.path.abspath(out_png)), exist_ok=True)
    sc.render.filepath = out_png
    bpy.ops.render.render(write_still=True)
    return out_png


def _hex_to_rgb01(h: str) -> Tuple[float, float, float]:
    s = h.lstrip("#")
    return (int(s[0:2], 16) / 255.0, int(s[2:4], 16) / 255.0, int(s[4:6], 16) / 255.0)


def render_portrait_for_palette(
    archetype: str,
    palette: Dict[str, object],
    out_path: str,
    res: int = 384,
) -> str:
    base_cfg = ARCHETYPES[archetype]
    primary = _hex_to_rgb01(str(palette.get("primary", "#333333")))
    secondary = _hex_to_rgb01(str(palette.get("secondary", "#666666")))
    horn = _hex_to_rgb01(str(palette.get("horn", "#888888")))
    eye = _hex_to_rgb01(str(palette.get("eye", "#ffcc44")))
    emissive = _hex_to_rgb01(str(palette.get("emissive", palette.get("eye", "#ff8822"))))

    temp_key = f"_portrait_{archetype}"
    mem_rgb = (
        (secondary[0] * 0.45, secondary[1] * 0.38, secondary[2] * 0.42)
        if base_cfg.glow_belly
        else secondary
    )
    armor_rgb = (primary[0] * 0.68, primary[1] * 0.68, primary[2] * 0.76)
    ARCHETYPES[temp_key] = replace(
        base_cfg,
        hide_rgb=primary,
        armor_rgb=armor_rgb,
        belly_rgb=secondary,
        membrane_rgb=mem_rgb,
        horn_rgb=horn,
        eye_rgb=eye,
        emissive_rgb=emissive,
    )
    try:
        png_tmp = out_path if out_path.lower().endswith(".png") else out_path + ".tmp.png"
        render_preview_png(temp_key, png_tmp, res=res, samples=44)
        if not out_path.lower().endswith(".png"):
            from PIL import Image
            img = Image.open(png_tmp)
            bbox = img.getbbox()
            if bbox:
                bw = bbox[2] - bbox[0]
                bh = bbox[3] - bbox[1]
                side = int(max(bw, bh) * 1.10)
                cx = (bbox[0] + bbox[2]) // 2
                cy = (bbox[1] + bbox[3]) // 2
                crop = Image.new("RGBA", (side, side), (0, 0, 0, 0))
                crop.paste(img, (side // 2 - cx, side // 2 - cy))
                img = crop.resize((res, res), Image.Resampling.LANCZOS)
            img.save(out_path, "WEBP", quality=92, method=6)
            os.remove(png_tmp)
    finally:
        ARCHETYPES.pop(temp_key, None)
    return out_path


if __name__ == "__main__":
    import argparse
    import json

    ap = argparse.ArgumentParser(description="Sculpte v7 (AAA Creature Artist / Baked AO) et exporte les 4 GLB.")
    ap.add_argument("--archetype", default="all", choices=["all", *ARCHETYPES.keys()])
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--preview-dir", default=None)
    ap.add_argument("--extra-checks", action="store_true", help="Rend aussi gros plans tête & pose Roar.")
    args = ap.parse_args()

    targets = list(ARCHETYPES.keys()) if args.archetype == "all" else [args.archetype]
    results = []
    for arch in targets:
        glb_path = os.path.join(args.out_dir, f"{arch}.glb")
        info = export_dragon_glb(arch, glb_path)
        if args.preview_dir:
            png_path = os.path.join(args.preview_dir, f"{arch}_v7.png")
            render_preview_png(arch, png_path, res=640, samples=48)
            info["preview"] = png_path
            if args.extra_checks:
                cu_path = os.path.join(args.preview_dir, f"{arch}_v7_closeup.png")
                render_preview_png(arch, cu_path, res=512, samples=40, cam_mode="closeup")
                info["closeup"] = cu_path
            if args.extra_checks and arch == "western_drake":
                roar_path = os.path.join(args.preview_dir, f"{arch}_v7_roar.png")
                render_preview_png(arch, roar_path, res=512, samples=36, action_frame=("Roar", 20))
                info["roar"] = roar_path
        results.append(info)
    print(json.dumps(results, indent=2))
