"""Sculpteur procédural haute définition de dragons riggés & animés → export GLB temps réel (v2).

Améliorations majeures v2 (« Maître Sculpteur ») :
- 4 archétypes distincts :
  1. `western_drake`   : Colosse impérial cuirassé (double crête d'ostéodermes, grandes cornes royales)
  2. `wyvern_predator` : Wyverne cristalline/glaciale (2 pattes, couronne de cristaux, queue-lame)
  3. `night_stalker`   : Ombre nocturne féline (6 plaques auriculaires, grands yeux fendus, doubles ailerons)
  4. `storm_serpent`   : Dragon céleste / foudre & astral (long cou sinueux, bois ramifiés, voile dorsal lumineux)
- UV anatomiques propres générées dans BMesh sur chaque maille (corps, crâne, pattes, ailes)
  → permet des Normal Maps d'écailles 1024 px, nervures d'ailes et fissures émissives dans Three.js !
- Yeux reptiliens réalistes : iris lumineux + pupille verticale fendue noire (`Pupil`) sous arcades massives
- Ailes 5 phalanges courbes, éperon de coude, griffe de pouce, membranes cambrées avec plis radiaux 3D
- Armure dorsale à double rangée d'ostéodermes, épines de mâchoire/barbe, pattes musclées avec coussinets
- Armature squelettique complète (26–32 os) + 7 animations NLA fluides (`Idle`, `Perch`, `Fly`, `Spawn`, `Alert`, `Roar`, `FlyAway`)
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
    body_width: float = 1.0
    body_depth: float = 1.0
    neck_length: float = 1.0
    tail_length: float = 1.0
    head_width: float = 1.0
    snout_length: float = 1.0
    wing_span: float = 1.0
    wing_chord: float = 1.0
    horn_style: str = "royal"  # "royal" | "crystal" | "fury" | "antler"
    tail_fin: str = "spade"  # "spade" | "blade" | "twin_fins" | "celestial"
    spine_height: float = 1.0
    eye_scale: float = 1.0
    dorsal_sail: bool = False
    jaw_beard: bool = True
    hide_rgb: Tuple[float, float, float] = (0.14, 0.13, 0.14)
    belly_rgb: Tuple[float, float, float] = (0.36, 0.22, 0.16)
    membrane_rgb: Tuple[float, float, float] = (0.28, 0.12, 0.10)
    horn_rgb: Tuple[float, float, float] = (0.18, 0.16, 0.15)
    eye_rgb: Tuple[float, float, float] = (1.0, 0.58, 0.08)
    emissive_rgb: Tuple[float, float, float] = (1.0, 0.32, 0.05)


ARCHETYPES: Dict[str, ArchetypeConfig] = {
    "western_drake": ArchetypeConfig(
        name="western_drake",
        quadruped=True,
        body_width=1.12,
        body_depth=1.10,
        neck_length=1.02,
        tail_length=1.12,
        head_width=1.04,
        snout_length=1.04,
        wing_span=1.10,
        wing_chord=1.08,
        horn_style="royal",
        tail_fin="spade",
        spine_height=1.15,
        eye_scale=1.0,
        dorsal_sail=False,
        jaw_beard=True,
        hide_rgb=(0.11, 0.075, 0.085),
        belly_rgb=(0.48, 0.19, 0.09),
        membrane_rgb=(0.36, 0.10, 0.06),
        horn_rgb=(0.24, 0.20, 0.18),
        eye_rgb=(1.0, 0.56, 0.06),
        emissive_rgb=(1.0, 0.30, 0.04),
    ),
    "wyvern_predator": ArchetypeConfig(
        name="wyvern_predator",
        quadruped=False,
        body_width=0.86,
        body_depth=0.94,
        neck_length=1.24,
        tail_length=1.28,
        head_width=0.88,
        snout_length=1.16,
        wing_span=1.24,
        wing_chord=1.12,
        horn_style="crystal",
        tail_fin="blade",
        spine_height=1.35,
        eye_scale=0.98,
        dorsal_sail=False,
        jaw_beard=True,
        hide_rgb=(0.44, 0.56, 0.68),
        belly_rgb=(0.72, 0.84, 0.92),
        membrane_rgb=(0.30, 0.52, 0.72),
        horn_rgb=(0.78, 0.92, 0.98),
        eye_rgb=(0.40, 0.92, 1.0),
        emissive_rgb=(0.35, 0.85, 1.0),
    ),
    "night_stalker": ArchetypeConfig(
        name="night_stalker",
        quadruped=True,
        body_width=1.04,
        body_depth=0.94,
        neck_length=0.88,
        tail_length=1.22,
        head_width=1.22,
        snout_length=0.84,
        wing_span=1.16,
        wing_chord=1.12,
        horn_style="fury",
        tail_fin="twin_fins",
        spine_height=0.76,
        eye_scale=1.24,
        dorsal_sail=False,
        jaw_beard=False,
        hide_rgb=(0.045, 0.05, 0.065),
        belly_rgb=(0.085, 0.095, 0.13),
        membrane_rgb=(0.055, 0.065, 0.10),
        horn_rgb=(0.08, 0.09, 0.12),
        eye_rgb=(0.24, 1.0, 0.36),
        emissive_rgb=(0.22, 0.92, 0.45),
    ),
    "storm_serpent": ArchetypeConfig(
        name="storm_serpent",
        quadruped=True,
        body_width=0.90,
        body_depth=0.92,
        neck_length=1.38,
        tail_length=1.40,
        head_width=0.94,
        snout_length=1.08,
        wing_span=1.26,
        wing_chord=1.06,
        horn_style="antler",
        tail_fin="celestial",
        spine_height=1.18,
        eye_scale=1.06,
        dorsal_sail=True,
        jaw_beard=True,
        hide_rgb=(0.18, 0.22, 0.42),
        belly_rgb=(0.40, 0.42, 0.78),
        membrane_rgb=(0.28, 0.30, 0.68),
        horn_rgb=(0.82, 0.88, 1.0),
        eye_rgb=(0.55, 0.78, 1.0),
        emissive_rgb=(0.48, 0.68, 1.0),
    ),
}


# ---------------------------------------------------------------------------
# Utilitaires géométriques BMesh + génération d'UV anatomiques propres
# ---------------------------------------------------------------------------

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
        v = 0.5 * (
            (2 * p1)
            + (-p0 + p2) * t
            + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2
            + (-p0 + 3 * p1 - 3 * p2 + p3) * t3
        )
        out.append(v)
    return out


def _make_material(
    name: str,
    rgb: Tuple[float, float, float],
    roughness: float = 0.5,
    metallic: float = 0.1,
    emissive: Tuple[float, float, float] | None = None,
    emission_strength: float = 0.0,
    alpha: float = 1.0,
    bump_scale: float = 0.0,
    bump_strength: float = 0.0,
) -> bpy.types.Material:
    mat = bpy.data.materials.new(name=name)
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (*rgb, 1.0)
        bsdf.inputs["Roughness"].default_value = roughness
        bsdf.inputs["Metallic"].default_value = metallic
        if emissive and emission_strength > 0:
            bsdf.inputs["Emission Color"].default_value = (*emissive, 1.0)
            bsdf.inputs["Emission Strength"].default_value = emission_strength
        if alpha < 0.99:
            bsdf.inputs["Alpha"].default_value = alpha
        # Micro-écailles Voronoi dans Cycles pour les portraits haute qualité
        if bump_scale > 0 and bump_strength > 0:
            tex_coord = nt.nodes.new("ShaderNodeTexCoord")
            vor = nt.nodes.new("ShaderNodeTexVoronoi")
            vor.feature = "DISTANCE_TO_EDGE"
            vor.inputs["Scale"].default_value = bump_scale
            bump = nt.nodes.new("ShaderNodeBump")
            bump.inputs["Strength"].default_value = bump_strength
            bump.inputs["Distance"].default_value = 0.04
            nt.links.new(tex_coord.outputs["Object"], vor.inputs["Vector"])
            nt.links.new(vor.outputs["Distance"], bump.inputs["Height"])
            nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def _create_materials(cfg: ArchetypeConfig) -> Dict[str, bpy.types.Material]:
    return {
        "Hide": _make_material(
            "Hide", cfg.hide_rgb, roughness=0.44, metallic=0.14,
            bump_scale=22.0, bump_strength=0.42,
        ),
        "Belly": _make_material(
            "Belly", cfg.belly_rgb, roughness=0.50, metallic=0.10,
            bump_scale=14.0, bump_strength=0.25,
        ),
        "Membrane": _make_material(
            "Membrane", cfg.membrane_rgb, roughness=0.52, metallic=0.06,
            alpha=0.92, bump_scale=10.0, bump_strength=0.20,
        ),
        "Horn": _make_material(
            "Horn", cfg.horn_rgb, roughness=0.28, metallic=0.20,
            bump_scale=18.0, bump_strength=0.18,
        ),
        "Eye": _make_material(
            "Eye", cfg.eye_rgb, roughness=0.06, metallic=0.12,
            emissive=cfg.eye_rgb, emission_strength=3.4,
        ),
        "Pupil": _make_material(
            "Pupil", (0.01, 0.01, 0.015), roughness=0.04, metallic=0.15,
        ),
        "Mouth": _make_material("Mouth", (0.24, 0.04, 0.06), roughness=0.32, metallic=0.04),
        "Emissive": _make_material(
            "Emissive", cfg.emissive_rgb, roughness=0.18, metallic=0.18,
            emissive=cfg.emissive_rgb, emission_strength=2.6,
        ),
    }


def _new_mesh_obj(
    name: str, bm: bmesh.types.BMesh, mat: bpy.types.Material, subsurf: int = 1
) -> bpy.types.Object:
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    # Garantit l'existence d'une couche UV sur chaque maille (pour Three.js bump/normal/emissive)
    uv_layer = bm.loops.layers.uv.verify()
    for face in bm.faces:
        has_uv = any(loop[uv_layer].uv.length_squared > 1e-8 for loop in face.loops)
        if not has_uv:
            for loop in face.loops:
                co = loop.vert.co
                loop[uv_layer].uv = (co.y * 0.35 + co.x * 0.2, co.z * 0.35 + co.x * 0.25)

    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    for poly in mesh.polygons:
        poly.use_smooth = True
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
    return obj


def _loft_rings(
    bm: bmesh.types.BMesh,
    rings: List[List[Vector]],
    cap_start: bool = True,
    cap_end: bool = True,
    u_repeat: float = 3.0,
    v_repeat: float = 1.0,
) -> None:
    """Connecte des anneaux en tube organique avec UV cylindriques propres (sans couture moche)."""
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
                uvs = [(u0, v0), (u0, v1), (u1, v1), (u1, v0)]
                for loop, uv in zip(f.loops, uvs):
                    loop[uv_layer].uv = uv
            except ValueError:
                pass
    if cap_start:
        c = sum(rings[0], Vector()) / n_seg
        vc = bm.verts.new(c)
        for j in range(n_seg):
            jn = (j + 1) % n_seg
            try:
                f = bm.faces.new((vc, bm_rings[0][jn], bm_rings[0][j]))
                for loop in f.loops:
                    loop[uv_layer].uv = (0.0, j / n_seg)
            except ValueError:
                pass
    if cap_end:
        c = sum(rings[-1], Vector()) / n_seg
        vc = bm.verts.new(c)
        for j in range(n_seg):
            jn = (j + 1) % n_seg
            try:
                f = bm.faces.new((vc, bm_rings[-1][j], bm_rings[-1][jn]))
                for loop in f.loops:
                    loop[uv_layer].uv = (u_repeat, j / n_seg)
            except ValueError:
                pass


def _frame_at(pts: Sequence[Vector], i: int, up_hint: Vector = Vector((0, 0, 1))) -> Tuple[Vector, Vector, Vector]:
    if i == 0:
        t = (pts[1] - pts[0]).normalized()
    elif i == len(pts) - 1:
        t = (pts[-1] - pts[-2]).normalized()
    else:
        t = (pts[i + 1] - pts[i - 1]).normalized()
    if t.length < 1e-6:
        t = Vector((0, -1, 0))
    right = t.cross(up_hint)
    if right.length < 1e-5:
        right = t.cross(Vector((1, 0, 0)))
    right.normalize()
    up = right.cross(t).normalized()
    return t, right, up


def _dragon_section(
    center: Vector,
    right: Vector,
    up: Vector,
    rx: float,
    rz_top: float,
    rz_bot: float,
    dorsal_keel: float = 0.16,
    muscle_flare: float = 0.0,
    rib_ripple: float = 0.0,
    belly_flat: float = 0.80,
    n_pts: int = 20,
) -> List[Vector]:
    """Section anatomique 20 pts : crête dorsale saillante, deltoïdes/côtes, carène ventrale."""
    ring: List[Vector] = []
    for k in range(n_pts):
        ang = 2.0 * math.pi * k / n_pts  # 0 = dos (+up), pi/2 = flanc (+right), pi = ventre
        s = math.sin(ang)
        c = math.cos(ang)
        # Galbe musculaire sur les épaules / hanches (autour de 45°..110°)
        lat = abs(s)
        shoulder_bulge = muscle_flare * (lat ** 2) * max(0.0, 0.35 + c)
        # Relief subtil de cage thoracique sur les flancs
        ribs = rib_ripple * math.sin(ang * 4.0) * (lat ** 2)
        x = s * (rx * (1.0 + 0.10 * c) + shoulder_bulge + ribs)
        if c >= 0:
            keel = dorsal_keel * (c ** 6)
            z = (c ** 0.86) * rz_top + keel * rz_top
        else:
            # Ventre caréné avec légère arête sternale
            sternum = 0.08 * ((-c) ** 5)
            z = -(((-c) ** belly_flat) * rz_bot + sternum * rz_bot)
        ring.append(center + right * x + up * z)
    return ring


def _build_tapered_tube(
    bm: bmesh.types.BMesh,
    pts: Sequence[Vector],
    radii: Sequence[Tuple[float, float]],
    n_seg: int = 10,
    up_hint: Vector = Vector((0, 0, 1)),
    u_repeat: float = 1.6,
) -> None:
    rings: List[List[Vector]] = []
    for i, p in enumerate(pts):
        _, right, up = _frame_at(pts, i, up_hint)
        rx, rz = radii[i]
        ring: List[Vector] = []
        for k in range(n_seg):
            a = 2.0 * math.pi * k / n_seg
            ring.append(p + right * (math.sin(a) * rx) + up * (math.cos(a) * rz))
        rings.append(ring)
    _loft_rings(bm, rings, cap_start=True, cap_end=True, u_repeat=u_repeat, v_repeat=1.0)


def _add_curved_spike(
    bm: bmesh.types.BMesh,
    base: Vector,
    direction: Vector,
    curve_dir: Vector,
    length: float,
    r_base: float,
    r_tip: float = 0.006,
    steps: int = 7,
    n_seg: int = 8,
    flatten_x: float = 1.0,
    ribbed: bool = True,
) -> None:
    d0 = direction.normalized()
    c0 = curve_dir.normalized()
    pts: List[Vector] = []
    radii: List[Tuple[float, float]] = []
    for i in range(steps):
        u = i / (steps - 1)
        p = base + d0 * (length * u) + c0 * (length * 0.30 * u * u)
        r = r_base * ((1.0 - u) ** 0.82) + r_tip * u
        rib = 1.0 + (0.08 * math.sin(u * math.pi * 8) if ribbed and length > 0.32 and u < 0.82 else 0.0)
        pts.append(p)
        radii.append((r * flatten_x * rib, r * rib))
    _build_tapered_tube(bm, pts, radii, n_seg=n_seg, u_repeat=1.2)


# ---------------------------------------------------------------------------
# Construction anatomique haute définition
# ---------------------------------------------------------------------------

def _spine_stations(cfg: ArchetypeConfig) -> Tuple[List[Vector], List[Tuple[float, float, float, float, float]]]:
    tl = cfg.tail_length
    nl = cfg.neck_length
    bw = cfg.body_width
    bd = cfg.body_depth

    # (x, y, z, rx, rz_top, rz_bot, keel, muscle_flare)
    raw = [
        (1.08 * tl, 4.05 * tl, 1.48, 0.024, 0.024, 0.022, 0.08, 0.0),
        (0.76 * tl, 3.45 * tl, 1.02, 0.064, 0.068, 0.058, 0.16, 0.0),
        (0.42 * tl, 2.82 * tl, 0.80, 0.115, 0.125, 0.105, 0.20, 0.0),
        (0.16 * tl, 2.15 * tl, 0.86, 0.185, 0.195, 0.165, 0.22, 0.0),
        (0.04 * tl, 1.52 * tl, 1.02, 0.280, 0.270, 0.240, 0.22, 0.04),
        # Bassin / croupe musclée
        (0.0, 0.96, 1.18, 0.48 * bw, 0.41 * bd, 0.37 * bd, 0.20, 0.11 * bw),
        (0.0, 0.56, 1.24, 0.42 * bw, 0.36 * bd, 0.32 * bd, 0.18, 0.04 * bw),
        # Taille affinée (silhouette prédatrice en sablier)
        (0.0, 0.14, 1.21, 0.33 * bw, 0.31 * bd, 0.26 * bd, 0.18, 0.0),
        # Cage thoracique profonde & muscles pectoraux/deltoïdes
        (0.0, -0.36, 1.29, 0.56 * bw, 0.50 * bd, 0.49 * bd, 0.24, 0.12 * bw),
        (0.0, -0.84, 1.40, 0.64 * bw, 0.54 * bd, 0.58 * bd, 0.26, 0.15 * bw),
        (0.0, -1.22, 1.50, 0.46 * bw, 0.42 * bd, 0.43 * bd, 0.22, 0.05 * bw),
        # Cou en S majestueux
        (0.0, -1.22 - 0.32 * nl, 1.66, 0.34 * bw, 0.33 * bd, 0.30 * bd, 0.22, 0.02),
        (0.0, -1.22 - 0.66 * nl, 2.02, 0.26 * bw, 0.27 * bd, 0.24 * bd, 0.20, 0.0),
        (0.0, -1.22 - 0.94 * nl, 2.32, 0.24 * bw, 0.24 * bd, 0.22 * bd, 0.18, 0.0),
        (0.0, -1.22 - 1.14 * nl, 2.46, 0.25 * bw, 0.24 * bd, 0.21 * bd, 0.12, 0.0),
    ]

    ctrl_pts = [Vector((r[0], r[1], r[2])) for r in raw]
    n_samples = 46
    pts = _catmull_rom(ctrl_pts, n_samples)

    params: List[Tuple[float, float, float, float, float]] = []
    segs = len(raw) - 1
    for i in range(n_samples):
        u = i / (n_samples - 1) * segs
        idx = min(int(u), segs - 1)
        f = u - idx
        a, b = raw[idx], raw[idx + 1]
        params.append((
            a[3] * (1 - f) + b[3] * f,
            a[4] * (1 - f) + b[4] * f,
            a[5] * (1 - f) + b[5] * f,
            a[6] * (1 - f) + b[6] * f,
            a[7] * (1 - f) + b[7] * f,
        ))
    return pts, params


def _build_body_and_belly(
    cfg: ArchetypeConfig,
    spine_pts: List[Vector],
    spine_params: List[Tuple[float, float, float, float, float]],
    mats: Dict[str, bpy.types.Material],
) -> Tuple[bpy.types.Object, bpy.types.Object]:
    bm_body = bmesh.new()
    rings: List[List[Vector]] = []
    for i, p in enumerate(spine_pts):
        _, right, up = _frame_at(spine_pts, i)
        rx, rzt, rzb, keel, flare = spine_params[i]
        # Relief subtil de côtes dans la zone thoracique (i 18..30)
        rib = 0.018 * math.sin(i * 1.4) if 18 <= i <= 31 else 0.0
        rings.append(
            _dragon_section(
                p, right, up, rx, rzt, rzb,
                dorsal_keel=keel, muscle_flare=flare, rib_ripple=rib, n_pts=20,
            )
        )
    _loft_rings(bm_body, rings, cap_start=True, cap_end=True, u_repeat=5.0, v_repeat=2.0)
    body_obj = _new_mesh_obj("Body_Hide", bm_body, mats["Hide"], subsurf=1)

    # Plaques d'armure ventrales chevauchantes (gorge -> poitrail -> ventre -> base queue)
    bm_belly = bmesh.new()
    for i in range(6, len(spine_pts) - 1):
        p = spine_pts[i]
        t, right, up = _frame_at(spine_pts, i)
        rx, _, rzb, _, _ = spine_params[i]
        plate_w = rx * 0.70
        plate_len = (spine_pts[i] - spine_pts[i - 1]).length * 0.92
        c = p - up * (rzb * 0.90)
        thick = max(0.028, rzb * 0.15)
        # Plaque chevauchante inclinée vers l'arrière (écaille blindée de dragon)
        v_top = [
            bm_belly.verts.new(c - right * plate_w - t * (plate_len * 0.45) + up * thick),
            bm_belly.verts.new(c + right * plate_w - t * (plate_len * 0.45) + up * thick),
            bm_belly.verts.new(c + right * (plate_w * 0.86) + t * (plate_len * 0.56) + up * (thick * 0.85)),
            bm_belly.verts.new(c - right * (plate_w * 0.86) + t * (plate_len * 0.56) + up * (thick * 0.85)),
        ]
        v_bot = [
            bm_belly.verts.new(c - right * (plate_w * 0.76) - t * (plate_len * 0.36) - up * (thick * 0.65)),
            bm_belly.verts.new(c + right * (plate_w * 0.76) - t * (plate_len * 0.36) - up * (thick * 0.65)),
            bm_belly.verts.new(c + right * (plate_w * 0.62) + t * (plate_len * 0.44) - up * (thick * 0.92)),
            bm_belly.verts.new(c - right * (plate_w * 0.62) + t * (plate_len * 0.44) - up * (thick * 0.92)),
        ]
        bm_belly.faces.new(v_top)
        bm_belly.faces.new(list(reversed(v_bot)))
        for k in range(4):
            kn = (k + 1) % 4
            bm_belly.faces.new((v_top[k], v_bot[k], v_bot[kn], v_top[kn]))
    belly_obj = _new_mesh_obj("Body_Belly", bm_belly, mats["Belly"], subsurf=1)
    return body_obj, belly_obj


def _build_head_assembly(
    cfg: ArchetypeConfig,
    neck_tip: Vector,
    mats: Dict[str, bpy.types.Material],
) -> Tuple[Dict[str, bpy.types.Object], Vector]:
    """Tête reptilienne haute définition : crâne cuirassé à stop frontal prononcé,
    yeux lumineux + pupille fendue verticale noire, cornes/bois par archétype,
    épines de barbe, mâchoire articulée, crocs acérés et gorge incandescente."""
    hw = cfg.head_width * 0.94
    sl = cfg.snout_length * 0.82
    base = neck_tip + Vector((0.0, -0.02, 0.04))

    # --- 1. CRÂNE SUPÉRIEUR SCULPTÉ (20 pts/anneau + orbites creusées + plaques nasales) ---
    skull_spec = [
        (0.14, 0.02, 0.26 * hw, 0.22, 0.11, 0.00, 0.04),
        (-0.06, 0.09, 0.38 * hw, 0.30, 0.10, 0.09, 0.07),       # Crâne arrière massif
        (-0.24 * sl, 0.08, 0.33 * hw, 0.27, 0.07, 0.13, 0.09),  # Arcade sourcilière / stop frontal
        (-0.42 * sl, -0.02, 0.22 * hw, 0.17, 0.05, 0.02, 0.08), # Décrochement marqué
        (-0.72 * sl, -0.05, 0.18 * hw, 0.14, 0.04, 0.02, 0.07), # Pont nasal anguleux
        (-0.94 * sl, -0.06, 0.17 * hw, 0.14, 0.04, 0.05, 0.06), # Renflement narines
        (-1.12 * sl, -0.11, 0.09 * hw, 0.08, 0.04, 0.00, 0.03), # Bec prémaxillaire crochu
    ]

    bm_skull = bmesh.new()
    rings: List[List[Vector]] = []
    n_seg = 20
    for idx_s, (dy, dz, wx, tz, bz, brow, ridge) in enumerate(skull_spec):
        c = base + Vector((0.0, dy, dz))
        ring: List[Vector] = []
        for k in range(n_seg):
            a = 2.0 * math.pi * k / n_seg
            s, co = math.sin(a), math.cos(a)
            in_orbit = idx_s == 2 and abs(s) > 0.68 and -0.18 < co < 0.46
            orbit_pinch = 0.76 if in_orbit else 1.0
            brow_bump = brow * max(0.0, math.sin(abs(a) * 2.0)) * (1.0 if co > 0.30 else 0.0)
            x = s * (wx * orbit_pinch + brow_bump)
            if co >= 0:
                z = (co ** 0.76) * tz + ridge * (co ** 6) + brow_bump * 0.52
            else:
                z = -((-co) ** 0.65) * bz
            ring.append(c + Vector((x, 0.0, z)))
        rings.append(ring)
    _loft_rings(bm_skull, rings, cap_start=True, cap_end=True, u_repeat=1.8, v_repeat=1.5)

    eye_pos_r = base + Vector((0.268 * hw, -0.29 * sl, 0.075))
    for side in (-1.0, 1.0):
        ep = Vector((eye_pos_r.x * side, eye_pos_r.y, eye_pos_r.z))
        # Double arcade sourcilière cuirassée qui fronce férocement au-dessus de l'œil
        brow_pts = [
            ep + Vector((-0.03 * side, 0.16, 0.115)),
            ep + Vector((0.05 * side, 0.03, 0.095)),
            ep + Vector((0.04 * side, -0.09, 0.052)),
            ep + Vector((-0.02 * side, -0.18, 0.005)),
        ]
        _build_tapered_tube(
            bm_skull, brow_pts,
            [(0.044, 0.042), (0.052, 0.042), (0.040, 0.032), (0.020, 0.016)],
            n_seg=8, u_repeat=0.8,
        )
        # Paupière inférieure / pommette tranchante
        cheek_pts = [
            ep + Vector((0.04 * side, 0.15, -0.062)),
            ep + Vector((0.05 * side, -0.01, -0.076)),
            ep + Vector((-0.02 * side, -0.14, -0.066)),
        ]
        _build_tapered_tube(
            bm_skull, cheek_pts,
            [(0.040, 0.032), (0.038, 0.028), (0.020, 0.018)],
            n_seg=8, u_repeat=0.6,
        )
        # Narine sculptée en capuchon
        np = base + Vector((0.11 * hw * side, -0.92 * sl, 0.018))
        _add_curved_spike(
            bm_skull, np, Vector((0.25 * side, 0.85, 0.36)), Vector((0, 0, -0.5)),
            length=0.105, r_base=0.040, r_tip=0.014, steps=4, n_seg=6, ribbed=False,
        )

    # Crête nasale osseuse sur le dessus du museau
    _add_curved_spike(
        bm_skull,
        base + Vector((0.0, -0.92 * sl, 0.085)),
        Vector((0.0, 0.88, 0.36)),
        Vector((0.0, 0.2, -0.35)),
        length=0.42 * sl, r_base=0.048, r_tip=0.014, steps=5, n_seg=6, flatten_x=0.45, ribbed=False,
    )

    skull_obj = _new_mesh_obj("Head_Skull", bm_skull, mats["Hide"], subsurf=1)

    # --- 2. MÂCHOIRE INFÉRIEURE ARTICULÉE ---
    jaw_pivot = base + Vector((0.0, -0.12, -0.03))
    jaw_spec = [
        (0.04, 0.00, 0.25 * hw, 0.06, 0.105),
        (-0.18 * sl, -0.04, 0.22 * hw, 0.055, 0.110),
        (-0.48 * sl, -0.055, 0.16 * hw, 0.045, 0.088),
        (-0.76 * sl, -0.06, 0.118 * hw, 0.040, 0.072),
        (-0.96 * sl, -0.055, 0.068 * hw, 0.035, 0.052),
    ]
    bm_jaw = bmesh.new()
    j_rings: List[List[Vector]] = []
    for dy, dz, wx, tz, bz in jaw_spec:
        c = jaw_pivot + Vector((0.0, dy, dz))
        ring = []
        for k in range(14):
            a = 2.0 * math.pi * k / 14
            s, co = math.sin(a), math.cos(a)
            ring.append(c + Vector((s * wx, 0.0, co * (tz if co >= 0 else bz))))
        j_rings.append(ring)
    _loft_rings(bm_jaw, j_rings, cap_start=True, cap_end=True, u_repeat=1.2, v_repeat=1.0)
    jaw_obj = _new_mesh_obj("Head_Jaw", bm_jaw, mats["Hide"], subsurf=1)

    # --- 3. BOUCHE, LANGUE FOURCHUE & GORGE LUMINEUSE ---
    bm_mouth = bmesh.new()
    tongue_pts = [
        jaw_pivot + Vector((0.0, -0.08, -0.02)),
        jaw_pivot + Vector((0.0, -0.40 * sl, -0.04)),
        jaw_pivot + Vector((0.0, -0.70 * sl, -0.045)),
    ]
    _build_tapered_tube(bm_mouth, tongue_pts, [(0.088, 0.032), (0.068, 0.024), (0.024, 0.012)], n_seg=8)
    mouth_obj = _new_mesh_obj("Head_Mouth", bm_mouth, mats["Mouth"], subsurf=1)

    bm_throat = bmesh.new()
    bmesh.ops.create_icosphere(
        bm_throat, subdivisions=2, radius=0.105,
        matrix=Matrix.Translation(jaw_pivot + Vector((0.0, -0.09, 0.01))),
    )
    throat_obj = _new_mesh_obj("Head_Throat_Emissive", bm_throat, mats["Emissive"], subsurf=0)

    # --- 4. YEUX REPTILIENS : IRIS LUMINEUX + PUPILLE FENDUE VERTICALE NOIRE ! ---
    bm_eyes = bmesh.new()
    bm_pupils = bmesh.new()
    er = 0.066 * cfg.eye_scale
    for side in (-1.0, 1.0):
        ep = Vector((eye_pos_r.x * side, eye_pos_r.y, eye_pos_r.z))
        bmesh.ops.create_uvsphere(
            bm_eyes, u_segments=16, v_segments=12, radius=er,
            matrix=Matrix.Translation(ep) @ Matrix.Diagonal((0.92, 1.08, 0.96, 1.0)),
        )
        # Pupille fendue verticale (losange effilé plaqué sur la face visible de l'iris)
        pupil_pos = ep + Vector((er * 0.80 * side, -er * 0.42, 0.0))
        rot_p = Matrix.Rotation(math.radians(-26 * side), 4, "Z")
        bmesh.ops.create_uvsphere(
            bm_pupils, u_segments=10, v_segments=8, radius=er * 0.72,
            matrix=Matrix.Translation(pupil_pos) @ rot_p @ Matrix.Diagonal((0.28, 0.24, 0.96, 1.0)),
        )
    eyes_obj = _new_mesh_obj("Head_Eyes", bm_eyes, mats["Eye"], subsurf=0)
    pupils_obj = _new_mesh_obj("Head_Pupils", bm_pupils, mats["Pupil"], subsurf=0)

    # --- 5. CORNES / BOIS / PLAQUES AURICULAIRES, ÉPINES DE BARBE & CROCS ---
    bm_horns = bmesh.new()
    bm_jaw_teeth = bmesh.new()

    for side in (-1.0, 1.0):
        if cfg.horn_style == "royal":
            # Grandes cornes royales spiralées-annelées balayées vers l'arrière
            _add_curved_spike(
                bm_horns,
                base + Vector((0.18 * hw * side, -0.08, 0.25)),
                Vector((0.34 * side, 0.94, 0.26)),
                Vector((0.14 * side, 0.32, 0.56)),
                length=1.24, r_base=0.078, r_tip=0.010, steps=11, n_seg=10,
            )
            # Cornes temporales + couronne de joues
            _add_curved_spike(
                bm_horns,
                base + Vector((0.28 * hw * side, -0.04, 0.09)),
                Vector((0.46 * side, 0.88, 0.05)),
                Vector((0.10 * side, 0.35, 0.22)),
                length=0.62, r_base=0.046, r_tip=0.008, steps=7, n_seg=8,
            )
            _add_curved_spike(
                bm_horns,
                base + Vector((0.26 * hw * side, -0.10, -0.02)),
                Vector((0.54 * side, 0.82, -0.14)),
                Vector((0, 0.3, -0.06)),
                length=0.38, r_base=0.032, r_tip=0.006, steps=6, n_seg=6,
            )
        elif cfg.horn_style == "crystal":
            # Couronne cristalline à 3 étages de pointes facettées acérées
            _add_curved_spike(
                bm_horns,
                base + Vector((0.16 * hw * side, -0.10, 0.25)),
                Vector((0.26 * side, 0.94, 0.30)),
                Vector((0.06 * side, 0.35, 0.28)),
                length=1.32, r_base=0.070, r_tip=0.005, steps=9, n_seg=6, ribbed=False,
            )
            _add_curved_spike(
                bm_horns,
                base + Vector((0.25 * hw * side, -0.06, 0.14)),
                Vector((0.40 * side, 0.90, 0.14)),
                Vector((0.06 * side, 0.35, 0.10)),
                length=0.84, r_base=0.048, r_tip=0.005, steps=7, n_seg=6, ribbed=False,
            )
            _add_curved_spike(
                bm_horns,
                base + Vector((0.23 * hw * side, -0.12, -0.01)),
                Vector((0.48 * side, 0.86, -0.10)),
                Vector((0, 0.35, 0)),
                length=0.48, r_base=0.032, r_tip=0.004, steps=6, n_seg=6, ribbed=False,
            )
        elif cfg.horn_style == "antler":
            # Bois célestes / foudre majestueux ramifiés (2 fourches par côté !)
            h_base = base + Vector((0.16 * hw * side, -0.08, 0.25))
            _add_curved_spike(
                bm_horns,
                h_base,
                Vector((0.30 * side, 0.92, 0.34)),
                Vector((0.12 * side, 0.25, 0.62)),
                length=1.42, r_base=0.062, r_tip=0.008, steps=11, n_seg=8,
            )
            # Fourche supérieure
            fork1 = h_base + Vector((0.20 * side, 0.52, 0.28))
            _add_curved_spike(
                bm_horns,
                fork1,
                Vector((0.42 * side, 0.65, 0.68)),
                Vector((0.15 * side, 0.1, 0.5)),
                length=0.64, r_base=0.036, r_tip=0.006, steps=6, n_seg=6,
            )
            # Corne joue basse
            _add_curved_spike(
                bm_horns,
                base + Vector((0.26 * hw * side, -0.08, 0.03)),
                Vector((0.52 * side, 0.84, -0.08)),
                Vector((0.1 * side, 0.2, -0.15)),
                length=0.52, r_base=0.034, r_tip=0.006, steps=6, n_seg=6,
            )
        else:
            # Style "fury" : 3 paires de plaques auriculaires / nubs sensoriels balayés
            _add_curved_spike(
                bm_horns,
                base + Vector((0.22 * hw * side, -0.06, 0.22)),
                Vector((0.42 * side, 0.90, 0.26)),
                Vector((0.08 * side, 0.25, -0.18)),
                length=0.88, r_base=0.102, r_tip=0.020, steps=8, n_seg=8, flatten_x=0.40, ribbed=False,
            )
            _add_curved_spike(
                bm_horns,
                base + Vector((0.30 * hw * side, -0.04, 0.09)),
                Vector((0.56 * side, 0.82, 0.06)),
                Vector((0.05 * side, 0.25, -0.12)),
                length=0.56, r_base=0.066, r_tip=0.014, steps=6, n_seg=8, flatten_x=0.44, ribbed=False,
            )
            _add_curved_spike(
                bm_horns,
                base + Vector((0.30 * hw * side, -0.10, -0.01)),
                Vector((0.68 * side, 0.72, -0.08)),
                Vector((0, 0.2, -0.08)),
                length=0.36, r_base=0.044, r_tip=0.010, steps=5, n_seg=6, flatten_x=0.50, ribbed=False,
            )

        # Crocs supérieurs
        for frac, f_len, f_rad in [
            (0.92, 0.115, 0.021),
            (0.76, 0.088, 0.017),
            (0.60, 0.072, 0.015),
            (0.45, 0.060, 0.013),
        ]:
            fx = (0.09 + (1.0 - frac) * 0.11) * hw * side
            fy = -frac * 0.98 * sl
            fz = -0.045 - frac * 0.035
            _add_curved_spike(
                bm_horns,
                base + Vector((fx, fy, fz)),
                Vector((-0.06 * side, 0.14, -1.0)),
                Vector((0.0, 0.30, -0.2)),
                length=f_len, r_base=f_rad, r_tip=0.004, steps=4, n_seg=6, ribbed=False,
            )

        # Crocs inférieurs + épines de barbe sous la mâchoire
        for frac, f_len, f_rad in [
            (0.86, 0.092, 0.017),
            (0.68, 0.072, 0.014),
            (0.50, 0.058, 0.012),
        ]:
            fx = (0.075 + (1.0 - frac) * 0.095) * hw * side
            fy = -frac * 0.84 * sl
            fz = -0.045
            _add_curved_spike(
                bm_jaw_teeth,
                jaw_pivot + Vector((fx, fy, fz)),
                Vector((-0.05 * side, -0.08, 1.0)),
                Vector((0.0, 0.25, 0.2)),
                length=f_len, r_base=f_rad, r_tip=0.004, steps=4, n_seg=6, ribbed=False,
            )

        if cfg.jaw_beard:
            # Rangée d'épines de mâchoire balayées sous le menton (silhouette de dragon féroce !)
            for idx_b, (by, b_len) in enumerate([(-0.18, 0.24), (-0.42, 0.19), (-0.64, 0.14)]):
                _add_curved_spike(
                    bm_jaw_teeth,
                    jaw_pivot + Vector(((0.14 - idx_b * 0.03) * hw * side, by * sl, -0.10)),
                    Vector((0.35 * side, 0.82, -0.45)),
                    Vector((0.0, 0.2, -0.3)),
                    length=b_len, r_base=0.026 - idx_b * 0.004, r_tip=0.004,
                    steps=4, n_seg=6, ribbed=False,
                )

    horns_obj = _new_mesh_obj("Head_Horns", bm_horns, mats["Horn"], subsurf=0)
    jaw_teeth_obj = _new_mesh_obj("Jaw_Teeth", bm_jaw_teeth, mats["Horn"], subsurf=0)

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


def _build_dorsal_spines_and_tail_fin(
    cfg: ArchetypeConfig,
    spine_pts: List[Vector],
    spine_params: List[Tuple[float, float, float, float, float]],
    mats: Dict[str, bpy.types.Material],
) -> Tuple[bpy.types.Object, bpy.types.Object]:
    """Crête dorsale centrale + double rangée d'ostéodermes latéraux + voile dorsal optionnel + aileron caudal."""
    bm_spines = bmesh.new()
    bm_fin = bmesh.new()
    n = len(spine_pts)

    sail_top: List[Vector] = []
    sail_bot: List[Vector] = []

    for i in range(2, n - 1):
        p = spine_pts[i]
        t, right, up = _frame_at(spine_pts, i)
        rx, rzt, _, _, _ = spine_params[i]
        u = i / (n - 1)
        envelope = math.sin(min(1.0, u * 1.15) * math.pi * 0.85)
        length = (0.14 + 0.42 * envelope) * cfg.spine_height
        r_base = 0.028 + 0.048 * envelope
        base = p + up * (rzt * 0.90)
        direction = (up * 0.80 - t * 0.60).normalized()
        _add_curved_spike(
            bm_spines, base, direction, -t,
            length=length, r_base=r_base, r_tip=0.005,
            steps=5, n_seg=6, flatten_x=0.34, ribbed=False,
        )

        # Double rangée d'ostéodermes cuirassés le long du dos et du cou (signature épique !)
        if 8 <= i <= n - 4 and i % 2 == 0:
            for side in (-1.0, 1.0):
                sc_base = p + right * (rx * 0.42 * side) + up * (rzt * 0.72)
                sc_dir = (up * 0.65 + right * (0.35 * side) - t * 0.66).normalized()
                _add_curved_spike(
                    bm_spines, sc_base, sc_dir, -t,
                    length=length * 0.46, r_base=r_base * 0.62, r_tip=0.008,
                    steps=4, n_seg=5, flatten_x=0.45, ribbed=False,
                )

        if cfg.dorsal_sail and 5 <= i <= n - 3:
            sail_bot.append(base)
            sail_top.append(base + direction * (length * 0.82))

    # Voile dorsal translucide reliant les épines pour le Dragon Céleste (`storm_serpent`)
    if cfg.dorsal_sail and len(sail_top) >= 3:
        uv_layer = bm_fin.loops.layers.uv.verify()
        b_verts = [bm_fin.verts.new(v) for v in sail_bot]
        t_verts = [bm_fin.verts.new(v) for v in sail_top]
        for k in range(len(sail_top) - 1):
            try:
                f = bm_fin.faces.new((b_verts[k], b_verts[k + 1], t_verts[k + 1], t_verts[k]))
                u0 = k / (len(sail_top) - 1)
                u1 = (k + 1) / (len(sail_top) - 1)
                for loop, uv in zip(f.loops, [(u0, 0), (u1, 0), (u1, 1), (u0, 1)]):
                    loop[uv_layer].uv = uv
            except ValueError:
                pass

    spines_obj = _new_mesh_obj("Dorsal_Spines", bm_spines, mats["Horn"], subsurf=0)

    # Aileron caudal par archétype
    tip = spine_pts[0]
    t0, right0, up0 = _frame_at(spine_pts, 1)
    if cfg.tail_fin == "twin_fins":
        for side in (-1.0, 1.0):
            pts = [
                tip + t0 * 0.64 + right0 * (0.03 * side),
                tip + t0 * 0.40 + right0 * (0.48 * side) + up0 * 0.03,
                tip + t0 * 0.08 + right0 * (0.56 * side) + up0 * 0.01,
                tip - t0 * 0.24 + right0 * (0.34 * side) - up0 * 0.02,
                tip - t0 * 0.12 + right0 * (0.02 * side),
            ]
            vt = [bm_fin.verts.new(v + up0 * 0.015) for v in pts]
            vb = [bm_fin.verts.new(v - up0 * 0.015) for v in pts]
            bm_fin.faces.new(vt if side > 0 else list(reversed(vt)))
            bm_fin.faces.new(list(reversed(vb)) if side > 0 else vb)
            for k in range(len(pts)):
                kn = (k + 1) % len(pts)
                bm_fin.faces.new((vt[k], vb[k], vb[kn], vt[kn]))
    elif cfg.tail_fin == "blade":
        pts = [
            tip + t0 * 0.84,
            tip + t0 * 0.36 + up0 * 0.38,
            tip - t0 * 0.22 + up0 * 0.20,
            tip - t0 * 0.40,
            tip + t0 * 0.20 - up0 * 0.18,
        ]
        vl = [bm_fin.verts.new(v + right0 * 0.016) for v in pts]
        vr = [bm_fin.verts.new(v - right0 * 0.016) for v in pts]
        bm_fin.faces.new(vl)
        bm_fin.faces.new(list(reversed(vr)))
        for k in range(len(pts)):
            kn = (k + 1) % len(pts)
            bm_fin.faces.new((vl[k], vr[k], vr[kn], vl[kn]))
    elif cfg.tail_fin == "celestial":
        # Double panache caudal en éventail céleste
        for side in (-1.0, 1.0):
            pts = [
                tip + t0 * 0.90 + right0 * (0.02 * side),
                tip + t0 * 0.55 + right0 * (0.34 * side) + up0 * 0.22,
                tip - t0 * 0.05 + right0 * (0.46 * side) + up0 * 0.10,
                tip - t0 * 0.42 + right0 * (0.12 * side),
                tip + t0 * 0.10 + right0 * (0.02 * side),
            ]
            vt = [bm_fin.verts.new(v + up0 * 0.012) for v in pts]
            vb = [bm_fin.verts.new(v - up0 * 0.012) for v in pts]
            bm_fin.faces.new(vt if side > 0 else list(reversed(vt)))
            bm_fin.faces.new(list(reversed(vb)) if side > 0 else vb)
            for k in range(len(pts)):
                kn = (k + 1) % len(pts)
                bm_fin.faces.new((vt[k], vb[k], vb[kn], vt[kn]))
    else:
        # Fer de lance barbelé impérial
        for side in (-1.0, 1.0):
            pts = [
                tip + t0 * 0.72 + right0 * (0.02 * side),
                tip + t0 * 0.42 + right0 * (0.38 * side),
                tip + t0 * 0.18 + right0 * (0.16 * side),
                tip - t0 * 0.42,
                tip + t0 * 0.15 + right0 * (0.02 * side),
            ]
            vt = [bm_fin.verts.new(v + up0 * 0.018) for v in pts]
            vb = [bm_fin.verts.new(v - up0 * 0.018) for v in pts]
            bm_fin.faces.new(vt if side > 0 else list(reversed(vt)))
            bm_fin.faces.new(list(reversed(vb)) if side > 0 else vb)
            for k in range(len(pts)):
                kn = (k + 1) % len(pts)
                bm_fin.faces.new((vt[k], vb[k], vb[kn], vt[kn]))

    fin_obj = _new_mesh_obj("Tail_Fin_Membrane", bm_fin, mats["Membrane"], subsurf=1)
    return spines_obj, fin_obj


def _build_legs(
    cfg: ArchetypeConfig,
    mats: Dict[str, bpy.types.Material],
) -> Tuple[bpy.types.Object, bpy.types.Object, Dict[str, List[Vector]]]:
    bm_legs = bmesh.new()
    bm_claws = bmesh.new()
    joints: Dict[str, List[Vector]] = {}
    bw = cfg.body_width

    def add_foot(ankle: Vector, side: float, scale: float) -> None:
        bmesh.ops.create_icosphere(
            bm_legs,
            subdivisions=2,
            radius=0.12 * scale,
            matrix=Matrix.Translation(ankle + Vector((0.0, -0.03 * scale, 0.01 * scale)))
            @ Matrix.Diagonal((1.18, 1.38, 0.72, 1.0)),
        )
        for spread_x, length in [(-0.25, 0.38), (0.0, 0.46), (0.25, 0.38)]:
            toe_dir = Vector((spread_x * scale + 0.04 * side, -1.0, -0.14)).normalized()
            p0 = ankle + Vector((spread_x * 0.14 * scale, 0.02 * scale, 0.01 * scale))
            p1 = p0 + toe_dir * (length * 0.56 * scale)
            p2 = p1 + Vector((toe_dir.x * 0.45, -0.95, -0.10)).normalized() * (length * 0.46 * scale)
            _build_tapered_tube(
                bm_legs, [p0, p1, p2],
                [(0.075 * scale, 0.066 * scale), (0.056 * scale, 0.050 * scale), (0.040 * scale, 0.036 * scale)],
                n_seg=8, u_repeat=0.8,
            )
            _add_curved_spike(
                bm_claws, p2,
                Vector((spread_x * 0.15, -0.92, -0.35)),
                Vector((0.0, -0.1, -0.9)),
                length=0.22 * scale, r_base=0.034 * scale, r_tip=0.004, steps=5, n_seg=6, ribbed=False,
            )
        dew = ankle + Vector((0.0, 0.09 * scale, 0.04 * scale))
        _add_curved_spike(
            bm_claws, dew, Vector((0, 0.85, -0.48)), Vector((0, 0, -0.8)),
            length=0.16 * scale, r_base=0.028 * scale, r_tip=0.004, steps=4, n_seg=6, ribbed=False,
        )

    # Pattes arrière digitigrades puissantes + éperon de jarret
    for side, tag in ((1.0, "L"), (-1.0, "R")):
        hip = Vector((0.42 * bw * side, 0.92, 1.16))
        knee = Vector((0.56 * bw * side, 0.50, 0.78))
        hock = Vector((0.52 * bw * side, 1.08, 0.42))
        ankle = Vector((0.48 * bw * side, 0.78, 0.08))
        joints[f"Hind_{tag}"] = [hip, knee, hock, ankle]

        leg_pts = _catmull_rom([hip, knee, hock, ankle], 14)
        r_prof = [
            (0.26, 0.30), (0.27, 0.29), (0.22, 0.24), (0.17, 0.18),
            (0.15, 0.16), (0.14, 0.15), (0.115, 0.125), (0.098, 0.11),
            (0.090, 0.10), (0.086, 0.094), (0.082, 0.088), (0.080, 0.082),
            (0.085, 0.078), (0.098, 0.070),
        ]
        _build_tapered_tube(bm_legs, leg_pts, r_prof, n_seg=12, up_hint=Vector((0, -1, 0)), u_repeat=2.2)
        # Éperon de jarret osseux
        _add_curved_spike(
            bm_claws, hock + Vector((0.02 * side, 0.08, 0.02)),
            Vector((0.15 * side, 0.92, 0.30)), Vector((0, 0.2, 0.5)),
            length=0.18, r_base=0.032, r_tip=0.005, steps=4, n_seg=6, ribbed=False,
        )
        add_foot(ankle, side, scale=1.08)

    if cfg.quadruped:
        for side, tag in ((1.0, "L"), (-1.0, "R")):
            shld = Vector((0.50 * bw * side, -0.78, 1.26))
            elbow = Vector((0.60 * bw * side, -0.44, 0.72))
            wrist = Vector((0.54 * bw * side, -0.76, 0.10))
            joints[f"Fore_{tag}"] = [shld, elbow, wrist]

            fore_pts = _catmull_rom([shld, elbow, wrist], 12)
            r_prof = [
                (0.24, 0.26), (0.23, 0.24), (0.18, 0.19), (0.15, 0.16),
                (0.135, 0.14), (0.125, 0.13), (0.11, 0.115), (0.098, 0.102),
                (0.088, 0.092), (0.084, 0.085), (0.088, 0.080), (0.098, 0.070),
            ]
            _build_tapered_tube(bm_legs, fore_pts, r_prof, n_seg=12, up_hint=Vector((0, -1, 0)), u_repeat=2.0)
            _add_curved_spike(
                bm_claws, elbow + Vector((0.03 * side, 0.08, 0.02)),
                Vector((0.18 * side, 0.90, 0.25)), Vector((0, 0.2, 0.4)),
                length=0.16, r_base=0.028, r_tip=0.005, steps=4, n_seg=6, ribbed=False,
            )
            add_foot(wrist, side, scale=0.98)

    legs_obj = _new_mesh_obj("Legs_Hide", bm_legs, mats["Hide"], subsurf=1)
    claws_obj = _new_mesh_obj("Legs_Claws", bm_claws, mats["Horn"], subsurf=0)
    return legs_obj, claws_obj, joints


def _build_wings(
    cfg: ArchetypeConfig,
    mats: Dict[str, bpy.types.Material],
) -> Tuple[bpy.types.Object, bpy.types.Object, bpy.types.Object, Dict[str, List[Vector]]]:
    """Ailes majestueuses à 5 phalanges courbes, éperon de coude, griffe de pouce
    et membranes cambrées à plis radiaux 3D + UV propres."""
    bm_arms = bmesh.new()
    bm_web = bmesh.new()
    bm_claws = bmesh.new()
    uv_web = bm_web.loops.layers.uv.verify()
    wing_joints: Dict[str, List[Vector]] = {}

    ws = cfg.wing_span
    wc = cfg.wing_chord
    bw = cfg.body_width

    for side, tag in ((1.0, "L"), (-1.0, "R")):
        shld = Vector((0.42 * bw * side, -0.68, 1.56))
        elbow = Vector((1.22 * ws * side, -0.20, 1.98))
        wrist = Vector((2.32 * ws * side, -0.78, 2.68))
        wing_tip = Vector((4.25 * ws * side, -0.14, 2.34))
        wing_joints[tag] = [shld, elbow, wrist, wing_tip]

        arm_pts = _catmull_rom([shld, elbow, wrist], 12)
        arm_r = [
            (0.19, 0.18), (0.17, 0.16), (0.15, 0.14), (0.135, 0.125),
            (0.12, 0.11), (0.115, 0.105), (0.105, 0.098), (0.096, 0.090),
            (0.088, 0.082), (0.082, 0.078), (0.086, 0.082), (0.096, 0.090),
        ]
        _build_tapered_tube(bm_arms, arm_pts, arm_r, n_seg=10, u_repeat=2.0)

        # Griffe de pouce puissante au poignet + éperon au coude
        _add_curved_spike(
            bm_claws,
            wrist + Vector((0.02 * side, -0.09, 0.06)),
            Vector((0.26 * side, -0.88, 0.38)),
            Vector((0.0, -0.25, -0.78)),
            length=0.40, r_base=0.054, r_tip=0.006, steps=6, n_seg=6,
        )
        _add_curved_spike(
            bm_claws,
            elbow + Vector((0.04 * side, 0.08, -0.04)),
            Vector((0.25 * side, 0.90, -0.22)),
            Vector((0.0, 0.25, -0.4)),
            length=0.24, r_base=0.036, r_tip=0.006, steps=5, n_seg=6, ribbed=False,
        )

        # 5 phalanges courbes en éventail (grande envergure + arches gothiques !)
        finger_defs = [
            [wrist, Vector((3.30 * ws * side, -0.66, 2.64)), wing_tip],
            [wrist, Vector((3.12 * ws * side, -0.04 * wc, 2.18)), Vector((3.72 * ws * side, 0.68 * wc, 1.56))],
            [wrist, Vector((2.68 * ws * side, 0.28 * wc, 1.88)), Vector((2.98 * ws * side, 1.18 * wc, 1.14))],
            [wrist, Vector((2.16 * ws * side, 0.42 * wc, 1.66)), Vector((2.18 * ws * side, 1.38 * wc, 0.88))],
            [wrist, Vector((1.62 * ws * side, 0.44 * wc, 1.48)), Vector((1.38 * ws * side, 1.28 * wc, 0.80))],
        ]

        finger_curves: List[List[Vector]] = []
        for f_idx, ctrl in enumerate(finger_defs):
            curve = _catmull_rom(ctrl, 10)
            finger_curves.append(curve)
            r0 = 0.062 if f_idx == 0 else 0.042
            r1 = 0.012 if f_idx == 0 else 0.009
            radii = [
                (r0 * (1 - u) + r1 * u, (r0 * (1 - u) + r1 * u) * 0.88)
                for u in (k / (len(curve) - 1) for k in range(len(curve)))
            ]
            _build_tapered_tube(bm_arms, curve, radii, n_seg=7, u_repeat=1.5)

        def add_web_panel(
            curve_a: List[Vector],
            curve_b: List[Vector],
            scallop: float,
            camber: float,
            panel_idx: int,
        ) -> None:
            nu = len(curve_a)
            nv = 8
            grid: List[List[bmesh.types.BMVert]] = []
            for iu in range(nu):
                u = iu / (nu - 1)
                pa = curve_a[iu]
                pb = curve_b[iu]
                row: List[bmesh.types.BMVert] = []
                for iv in range(nv):
                    v = iv / (nv - 1)
                    p = pa.lerp(pb, v)
                    arch = 4.0 * v * (1.0 - v)
                    pull_in = scallop * (u ** 2.2) * arch
                    dir_wrist = wrist - p
                    if dir_wrist.length > 1e-4:
                        p = p + dir_wrist.normalized() * pull_in
                    # Cambrure aérodynamique + fins plis radiaux 3D (attrapent la lumière rasante !)
                    pleat = 0.018 * math.sin(v * math.pi * 3.0) * math.sin(u * math.pi)
                    lift = (camber * arch + pleat) * math.sin(u * math.pi)
                    p = p + Vector((0.0, -lift * 0.22, lift))
                    row.append(bm_web.verts.new(p))
                grid.append(row)
            for iu in range(nu - 1):
                u0 = iu / (nu - 1)
                u1 = (iu + 1) / (nu - 1)
                for iv in range(nv - 1):
                    v0 = (panel_idx + iv / (nv - 1)) * 0.25
                    v1 = (panel_idx + (iv + 1) / (nv - 1)) * 0.25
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

        # 4 panneaux inter-digitaux gothiques
        add_web_panel(finger_curves[0], finger_curves[1], scallop=0.40, camber=0.14, panel_idx=0)
        add_web_panel(finger_curves[1], finger_curves[2], scallop=0.38, camber=0.13, panel_idx=1)
        add_web_panel(finger_curves[2], finger_curves[3], scallop=0.34, camber=0.12, panel_idx=2)
        add_web_panel(finger_curves[3], finger_curves[4], scallop=0.28, camber=0.10, panel_idx=3)

        # Panneau interne (doigt 5 -> coude -> flanc/bassin)
        flank_curve = _catmull_rom(
            [
                wrist,
                elbow + Vector((0.0, 0.06, -0.05)),
                Vector((0.48 * bw * side, 0.16, 1.34)),
                Vector((0.36 * bw * side, 0.88, 1.16)),
            ],
            10,
        )
        add_web_panel(finger_curves[4], flank_curve, scallop=0.14, camber=0.07, panel_idx=4)

        # Patagium avant
        pat_a = _catmull_rom([shld, elbow + Vector((0.0, 0.04, -0.04))], 6)
        pat_b = _catmull_rom([shld + Vector((0.0, -0.04, 0.02)), wrist + Vector((0.0, 0.04, -0.03))], 6)
        add_web_panel(pat_a, pat_b, scallop=0.04, camber=0.03, panel_idx=5)

    arms_obj = _new_mesh_obj("Wings_Arms", bm_arms, mats["Hide"], subsurf=1)
    web_obj = _new_mesh_obj("Wings_Membrane", bm_web, mats["Membrane"], subsurf=1)
    claws_obj = _new_mesh_obj("Wings_Claws", bm_claws, mats["Horn"], subsurf=0)
    return arms_obj, web_obj, claws_obj, wing_joints


# ---------------------------------------------------------------------------
# Armature hiérarchique, skinning analytique & 7 animations glTF
# ---------------------------------------------------------------------------

def _build_armature(
    cfg: ArchetypeConfig,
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

    n = len(spine_pts)
    p_pelvis = spine_pts[int(n * 0.36)]
    p_waist = spine_pts[int(n * 0.50)]
    p_chest = spine_pts[int(n * 0.68)]
    p_neck1 = spine_pts[int(n * 0.80)]
    p_neck2 = spine_pts[int(n * 0.91)]
    p_head_base = spine_pts[-1]
    p_snout = p_head_base + Vector((0.0, -1.05 * cfg.snout_length, -0.05))

    add_bone("Root", Vector((0, 0, 0)), Vector((0, -0.4, 0)))
    add_bone("Pelvis", p_pelvis, p_waist, "Root")
    add_bone("Spine", p_waist, p_chest, "Pelvis")
    add_bone("Chest", p_chest, p_neck1, "Spine")
    add_bone("Neck1", p_neck1, p_neck2, "Chest")
    add_bone("Neck2", p_neck2, p_head_base, "Neck1")
    add_bone("Head", p_head_base, p_snout, "Neck2")
    add_bone("Jaw", jaw_pivot, jaw_pivot + Vector((0, -0.90 * cfg.snout_length, -0.08)), "Head")

    t_idx = [int(n * 0.36), int(n * 0.27), int(n * 0.18), int(n * 0.09), 0]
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
        mid_tip = wrist.lerp(tip, 0.55)
        add_bone(f"WingTip.{tag}", mid_tip, tip + Vector((0.3 * (1 if tag == "L" else -1), 0.2, -0.15)), f"WingWrist.{tag}")

    for tag in ("L", "R"):
        hip, knee, hock, ankle = leg_joints[f"Hind_{tag}"]
        add_bone(f"HindHip.{tag}", hip, knee, "Pelvis")
        add_bone(f"HindKnee.{tag}", knee, hock, f"HindHip.{tag}")
        add_bone(f"HindAnkle.{tag}", hock, ankle, f"HindKnee.{tag}")

    if cfg.quadruped:
        for tag in ("L", "R"):
            shld, elbow, wrist = leg_joints[f"Fore_{tag}"]
            add_bone(f"ForeShld.{tag}", shld, elbow, "Chest")
            add_bone(f"ForeElbow.{tag}", elbow, wrist, f"ForeShld.{tag}")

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
    falloff: float = 0.28,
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
        raw_w = [(math.exp(-((d - d_min) / max(0.04, falloff)) ** 1.7), b) for d, b in top]
        total = sum(w for w, _ in raw_w)
        if total <= 1e-8:
            vgroups[top[0][1]].add([v.index], 1.0, "REPLACE")
        else:
            for w, b in raw_w:
                wn = w / total
                if wn >= 0.015:
                    vgroups[b].add([v.index], wn, "REPLACE")


def _build_animations(arm_obj: bpy.types.Object, cfg: ArchetypeConfig) -> None:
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
        bones["Root"].location = Vector((0, 0, 0.03 * s))
        set_rot(bones, "Chest", rx=0.04 * s)
        set_rot(bones, "Neck1", rx=-0.05 * s, rz=0.06 * math.sin(w * 0.5))
        set_rot(bones, "Neck2", rx=0.04 * c)
        set_rot(bones, "Head", rx=0.05 * s, rz=0.10 * s)
        set_rot(bones, "Jaw", rx=0.04 * max(0.0, s))
        set_wing_sym(bones, sh_x=-0.12 + 0.08 * s, sh_z=0.22, el_x=-0.20 + 0.06 * c, wr_x=0.08 * s, tip_x=0.10 * c)
        for k in range(1, 5):
            set_rot(bones, f"Tail{k}", rx=0.04 * math.sin(w - k * 0.7), rz=0.12 * math.sin(w - k * 0.85))

    def pose_perch(bones, t: float) -> None:
        w = 2 * math.pi * t
        s = math.sin(w)
        set_rot(bones, "Chest", rx=0.05 + 0.03 * s)
        set_rot(bones, "Neck1", rx=-0.08 + 0.04 * s)
        set_rot(bones, "Head", rx=0.06, rz=0.14 * s)
        set_wing_sym(bones, sh_x=-0.22 + 0.04 * s, sh_z=0.38, el_x=-0.34, wr_x=-0.12, tip_x=0.05 * s)
        for k in range(1, 5):
            set_rot(bones, f"Tail{k}", rx=-0.08 + 0.03 * math.sin(w - k * 0.6), rz=0.09 * math.sin(w - k * 0.8))

    def pose_fly(bones, t: float) -> None:
        w = 2 * math.pi * t
        stroke = math.sin(w) + 0.22 * math.sin(2 * w)
        lag1 = math.sin(w - 0.65)
        lag2 = math.sin(w - 1.25)
        lift = math.sin(w - 1.35)

        bones["Root"].location = Vector((0, 0, 0.22 * lift))
        set_rot(bones, "Pelvis", rx=-0.12 + 0.08 * lift)
        set_rot(bones, "Spine", rx=0.06 * lift)
        set_rot(bones, "Chest", rx=0.10 - 0.07 * stroke)
        set_rot(bones, "Neck1", rx=-0.10 + 0.09 * lag1)
        set_rot(bones, "Neck2", rx=0.08 - 0.07 * lag2)
        set_rot(bones, "Head", rx=-0.06 + 0.05 * lag2)
        set_wing_sym(
            bones,
            sh_x=0.10 + 0.64 * stroke,
            sh_z=-0.08 + 0.14 * math.cos(w),
            el_x=-0.14 + 0.44 * lag1,
            wr_x=0.05 + 0.38 * lag2,
            tip_x=0.34 * math.sin(w - 1.65),
        )
        for tag in ("L", "R"):
            set_rot(bones, f"HindHip.{tag}", rx=0.58 + 0.06 * lift)
            set_rot(bones, f"HindKnee.{tag}", rx=-0.45)
            set_rot(bones, f"HindAnkle.{tag}", rx=0.38)
            if cfg.quadruped:
                set_rot(bones, f"ForeShld.{tag}", rx=0.65)
                set_rot(bones, f"ForeElbow.{tag}", rx=-0.65)
        for k in range(1, 5):
            set_rot(bones, f"Tail{k}", rx=0.12 * math.sin(w - 1.0 - k * 0.75), rz=0.08 * math.sin(w - k * 0.8))

    def pose_spawn(bones, t: float) -> None:
        e = 1.0 - (1.0 - t) ** 3
        flare = math.sin(t * math.pi)
        bones["Root"].location = Vector((0, 0.35 * (1 - e), 0.45 * (1 - e)))
        set_rot(bones, "Pelvis", rx=-0.25 * (1 - e))
        set_rot(bones, "Chest", rx=0.20 * flare)
        set_rot(bones, "Neck1", rx=-0.18 * flare)
        set_rot(bones, "Head", rx=0.12 * flare)
        set_wing_sym(
            bones,
            sh_x=0.55 * math.sin(t * math.pi * 2.0) * (1 - 0.5 * t),
            sh_z=-0.25 * flare + 0.22 * e,
            el_x=0.25 * flare - 0.18 * e,
            wr_x=0.18 * flare,
            tip_x=0.20 * flare,
        )
        for k in range(1, 5):
            set_rot(bones, f"Tail{k}", rx=0.14 * math.sin(t * math.pi * 2 - k * 0.5))

    def pose_alert(bones, t: float) -> None:
        snap = math.sin(t * math.pi)
        set_rot(bones, "Chest", rx=0.14 * snap)
        set_rot(bones, "Neck1", rx=-0.22 * snap)
        set_rot(bones, "Head", rx=0.18 * snap, rz=0.18 * math.sin(t * math.pi * 2))
        set_rot(bones, "Jaw", rx=0.24 * snap)
        set_wing_sym(bones, sh_x=0.28 * snap, sh_z=-0.15 * snap, el_x=0.15 * snap, wr_x=0.12 * snap, tip_x=0.12 * snap)
        for k in range(1, 5):
            set_rot(bones, f"Tail{k}", rz=0.18 * snap * (1 if k % 2 == 0 else -0.6))

    def pose_roar(bones, t: float) -> None:
        if t < 0.28:
            amp = math.sin((t / 0.28) * math.pi * 0.5)
        elif t < 0.74:
            amp = 1.0
        else:
            amp = math.cos(((t - 0.74) / 0.26) * math.pi * 0.5)
        tremor = 0.045 * math.sin(t * math.pi * 16.0) * amp

        bones["Root"].location = Vector((0, 0, 0.12 * amp))
        set_rot(bones, "Pelvis", rx=-0.14 * amp)
        set_rot(bones, "Spine", rx=-0.12 * amp)
        set_rot(bones, "Chest", rx=-0.16 * amp)
        set_rot(bones, "Neck1", rx=-0.24 * amp + tremor)
        set_rot(bones, "Neck2", rx=-0.18 * amp)
        set_rot(bones, "Head", rx=-0.16 * amp + tremor * 1.4, rz=tremor * 1.8)
        set_rot(bones, "Jaw", rx=0.76 * amp + abs(tremor) * 0.5)
        set_wing_sym(
            bones,
            sh_x=0.38 * amp,
            sh_z=-0.30 * amp,
            el_x=0.24 * amp,
            wr_x=0.18 * amp,
            tip_x=0.15 * amp + tremor,
        )
        for k in range(1, 5):
            set_rot(bones, f"Tail{k}", rx=0.12 * amp, rz=0.16 * math.sin(t * math.pi * 4 - k * 0.6) * amp)

    def pose_fly_away(bones, t: float) -> None:
        w = 2 * math.pi * (t * 2.0)
        stroke = math.sin(w)
        bones["Root"].location = Vector((0, -0.3 * t, 0.55 * t * t))
        set_rot(bones, "Pelvis", rx=-0.22 * t)
        set_rot(bones, "Chest", rx=0.15 - 0.12 * stroke)
        set_rot(bones, "Neck1", rx=-0.12 * t)
        set_wing_sym(
            bones,
            sh_x=0.18 + 0.68 * stroke,
            sh_z=-0.12,
            el_x=-0.12 + 0.44 * math.sin(w - 0.6),
            wr_x=0.38 * math.sin(w - 1.2),
            tip_x=0.30 * math.sin(w - 1.5),
        )
        for tag in ("L", "R"):
            set_rot(bones, f"HindHip.{tag}", rx=0.65 * t)
            set_rot(bones, f"HindKnee.{tag}", rx=-0.45 * t)

    record_action("Idle", 48, pose_idle)
    record_action("Perch", 48, pose_perch)
    record_action("Fly", 32, pose_fly)
    record_action("Spawn", 36, pose_spawn)
    record_action("Alert", 28, pose_alert)
    record_action("Roar", 42, pose_roar)
    record_action("FlyAway", 36, pose_fly_away)

    bpy.ops.object.mode_set(mode="OBJECT")
    arm_obj.select_set(False)


# ---------------------------------------------------------------------------
# Assemblage complet, export GLB & rendu portrait Cycles HQ
# ---------------------------------------------------------------------------

def build_dragon_scene(archetype: str = "western_drake") -> bpy.types.Object:
    if archetype not in ARCHETYPES:
        raise ValueError(f"Archétype inconnu : {archetype} (choix : {list(ARCHETYPES)})")
    cfg = ARCHETYPES[archetype]

    bpy.ops.wm.read_factory_settings(use_empty=True)
    mats = _create_materials(cfg)

    spine_pts, spine_params = _spine_stations(cfg)
    body_obj, belly_obj = _build_body_and_belly(cfg, spine_pts, spine_params, mats)
    head_objs, jaw_pivot = _build_head_assembly(cfg, spine_pts[-1], mats)
    spines_obj, fin_obj = _build_dorsal_spines_and_tail_fin(cfg, spine_pts, spine_params, mats)
    legs_obj, claws_obj, leg_joints = _build_legs(cfg, mats)
    wing_arms_obj, wing_web_obj, wing_claws_obj, wing_joints = _build_wings(cfg, mats)

    arm_obj, bone_segs = _build_armature(cfg, spine_pts, jaw_pivot, leg_joints, wing_joints)

    spine_bones = ["Pelvis", "Spine", "Chest", "Neck1", "Neck2", "Tail1", "Tail2", "Tail3", "Tail4"]
    leg_bones = [b for b in bone_segs if b.startswith(("Hind", "Fore"))]
    wing_bones = [b for b in bone_segs if b.startswith("Wing")]

    _skin_object(body_obj, arm_obj, bone_segs, spine_bones, falloff=0.38)
    _skin_object(belly_obj, arm_obj, bone_segs, spine_bones, falloff=0.34)
    _skin_object(spines_obj, arm_obj, bone_segs, spine_bones + ["Head"], falloff=0.28)
    _skin_object(fin_obj, arm_obj, bone_segs, spine_bones if cfg.dorsal_sail else ["Tail3", "Tail4"], falloff=0.35)

    _skin_object(head_objs["skull"], arm_obj, bone_segs, ["Head"], falloff=0.2)
    _skin_object(head_objs["eyes"], arm_obj, bone_segs, ["Head"], falloff=0.2)
    _skin_object(head_objs["pupils"], arm_obj, bone_segs, ["Head"], falloff=0.2)
    _skin_object(head_objs["horns"], arm_obj, bone_segs, ["Head"], falloff=0.2)
    _skin_object(head_objs["throat"], arm_obj, bone_segs, ["Head"], falloff=0.2)
    _skin_object(head_objs["jaw"], arm_obj, bone_segs, ["Jaw"], falloff=0.2)
    _skin_object(head_objs["mouth"], arm_obj, bone_segs, ["Jaw"], falloff=0.2)
    _skin_object(head_objs["jaw_teeth"], arm_obj, bone_segs, ["Jaw"], falloff=0.2)

    _skin_object(legs_obj, arm_obj, bone_segs, leg_bones + ["Pelvis", "Chest"], falloff=0.28)
    _skin_object(claws_obj, arm_obj, bone_segs, leg_bones, falloff=0.22)

    _skin_object(wing_arms_obj, arm_obj, bone_segs, wing_bones + ["Chest"], falloff=0.32)
    _skin_object(wing_claws_obj, arm_obj, bone_segs, ["WingWrist.L", "WingWrist.R", "WingElbow.L", "WingElbow.R"], falloff=0.22)
    _skin_object(wing_web_obj, arm_obj, bone_segs, wing_bones + ["Spine", "Pelvis", "Chest"], falloff=0.55)

    _build_animations(arm_obj, cfg)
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


def render_preview_png(archetype: str, out_png: str, res: int = 512, samples: int = 36) -> str:
    build_dragon_scene(archetype)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = samples
    sc.cycles.use_denoising = False
    sc.render.resolution_x = res
    sc.render.resolution_y = res
    sc.render.film_transparent = True
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGBA"
    sc.view_settings.view_transform = "AgX"

    world = bpy.data.worlds.new("PreviewWorld")
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.05, 0.06, 0.09, 1.0)
        bg.inputs["Strength"].default_value = 0.72
    sc.world = world

    def add_light(name: str, loc: Vec3, energy: float, size: float, color: Tuple[float, float, float]) -> None:
        ld = bpy.data.lights.new(name, type="AREA")
        ld.energy = energy
        ld.size = size
        ld.color = color
        lo = bpy.data.objects.new(name, ld)
        bpy.context.collection.objects.link(lo)
        lo.location = loc
        direction = Vector((0, -0.3, 1.5)) - Vector(loc)
        lo.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()

    add_light("Key", (5.5, -7.8, 6.2), 1650, 3.8, (1.0, 0.93, 0.84))
    add_light("Fill", (-6.2, -4.5, 3.2), 540, 4.8, (0.68, 0.82, 1.0))
    add_light("Rim", (-2.0, 7.2, 5.4), 1500, 3.2, (0.86, 0.94, 1.0))

    cam_d = bpy.data.cameras.new("PreviewCam")
    cam_d.lens = 45
    cam_o = bpy.data.objects.new("PreviewCam", cam_d)
    bpy.context.collection.objects.link(cam_o)
    cam_o.location = (6.3, -9.4, 3.6)
    cam_o.rotation_euler = (Vector((0.2, 0.0, 1.55)) - cam_o.location).to_track_quat("-Z", "Y").to_euler()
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
    ARCHETYPES[temp_key] = replace(
        base_cfg,
        hide_rgb=primary,
        belly_rgb=secondary,
        membrane_rgb=secondary,
        horn_rgb=horn,
        eye_rgb=eye,
        emissive_rgb=emissive,
    )
    try:
        png_tmp = out_path if out_path.lower().endswith(".png") else out_path + ".tmp.png"
        render_preview_png(temp_key, png_tmp, res=res, samples=32)
        if not out_path.lower().endswith(".png"):
            from PIL import Image
            img = Image.open(png_tmp)
            bbox = img.getbbox()
            if bbox:
                bw = bbox[2] - bbox[0]
                bh = bbox[3] - bbox[1]
                side = int(max(bw, bh) * 1.12)
                cx = (bbox[0] + bbox[2]) // 2
                cy = (bbox[1] + bbox[3]) // 2
                crop = Image.new("RGBA", (side, side), (0, 0, 0, 0))
                crop.paste(img, (side // 2 - cx, side // 2 - cy))
                img = crop.resize((res, res), Image.Resampling.LANCZOS)
            img.save(out_path, "WEBP", quality=90, method=6)
            os.remove(png_tmp)
    finally:
        ARCHETYPES.pop(temp_key, None)
    return out_path


if __name__ == "__main__":
    import argparse
    import json

    ap = argparse.ArgumentParser(description="Sculpte et exporte les 4 archétypes de dragons riggés v2 en GLB.")
    ap.add_argument("--archetype", default="all", choices=["all", *ARCHETYPES.keys()])
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--preview-dir", default=None)
    args = ap.parse_args()

    targets = list(ARCHETYPES.keys()) if args.archetype == "all" else [args.archetype]
    results = []
    for arch in targets:
        glb_path = os.path.join(args.out_dir, f"{arch}.glb")
        info = export_dragon_glb(arch, glb_path)
        if args.preview_dir:
            png_path = os.path.join(args.preview_dir, f"{arch}_v2_preview.png")
            render_preview_png(arch, png_path, res=640, samples=36)
            info["preview"] = png_path
        results.append(info)
    print(json.dumps(results, indent=2))
