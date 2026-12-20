"""Sculpteur procédural de dragons riggés & animés → export GLB temps réel.

Conçu pour remplacer les modèles low-poly/tubulaires par 3 archétypes sculptés
à l'anatomie reptilienne crédible, avec armature squelettique complète,
peau lissée, 7 animations (Idle, Perch, Fly, Spawn, Alert, Roar, FlyAway)
et matériaux PBR nommés consommables directement par Three.js (dragon-overlay).

Archétypes :
- `western_drake`   : quadrupède impérial puissant, cornes royales, crête osseuse.
- `wyvern_predator` : wyverne svelte à grande envergure, crête acérée, long cou.
- `night_stalker`   : prédateur nocturne félin, plaques auriculaires, doubles ailerons caudaux.
"""

from __future__ import annotations

import math
import os
from dataclasses import dataclass, field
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
    horn_style: str = "royal"  # "royal" | "crystal" | "fury"
    tail_fin: str = "spade"  # "spade" | "blade" | "twin_fins"
    spine_height: float = 1.0
    eye_scale: float = 1.0
    # Couleurs Cycles par défaut pour les rendus de contrôle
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
        body_width=1.08,
        body_depth=1.06,
        neck_length=1.0,
        tail_length=1.05,
        head_width=1.02,
        snout_length=1.05,
        wing_span=1.05,
        wing_chord=1.05,
        horn_style="royal",
        tail_fin="spade",
        spine_height=1.05,
        eye_scale=1.0,
        hide_rgb=(0.13, 0.09, 0.10),
        belly_rgb=(0.42, 0.18, 0.11),
        membrane_rgb=(0.35, 0.11, 0.07),
        horn_rgb=(0.24, 0.21, 0.19),
        eye_rgb=(1.0, 0.55, 0.06),
        emissive_rgb=(1.0, 0.30, 0.04),
    ),
    "wyvern_predator": ArchetypeConfig(
        name="wyvern_predator",
        quadruped=False,
        body_width=0.84,
        body_depth=0.90,
        neck_length=1.22,
        tail_length=1.25,
        head_width=0.86,
        snout_length=1.22,
        wing_span=1.24,
        wing_chord=1.10,
        horn_style="crystal",
        tail_fin="blade",
        spine_height=1.30,
        eye_scale=0.95,
        hide_rgb=(0.44, 0.56, 0.66),
        belly_rgb=(0.68, 0.80, 0.88),
        membrane_rgb=(0.34, 0.52, 0.68),
        horn_rgb=(0.76, 0.88, 0.96),
        eye_rgb=(0.45, 0.90, 1.0),
        emissive_rgb=(0.38, 0.82, 1.0),
    ),
    "night_stalker": ArchetypeConfig(
        name="night_stalker",
        quadruped=True,
        body_width=1.02,
        body_depth=0.92,
        neck_length=0.86,
        tail_length=1.18,
        head_width=1.22,
        snout_length=0.82,
        wing_span=1.16,
        wing_chord=1.12,
        horn_style="fury",
        tail_fin="twin_fins",
        spine_height=0.72,
        eye_scale=1.22,
        hide_rgb=(0.05, 0.055, 0.07),
        belly_rgb=(0.09, 0.10, 0.13),
        membrane_rgb=(0.06, 0.07, 0.10),
        horn_rgb=(0.08, 0.09, 0.11),
        eye_rgb=(0.25, 1.0, 0.35),
        emissive_rgb=(0.22, 0.92, 0.45),
    ),
}


# ---------------------------------------------------------------------------
# Utilitaires géométriques purs (BMesh)
# ---------------------------------------------------------------------------

def _catmull_rom(pts: Sequence[Vector], samples: int) -> List[Vector]:
    """Interpole une spline lisse passant par les points de contrôle."""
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
) -> bpy.types.Material:
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (*rgb, 1.0)
        bsdf.inputs["Roughness"].default_value = roughness
        bsdf.inputs["Metallic"].default_value = metallic
        if emissive and emission_strength > 0:
            bsdf.inputs["Emission Color"].default_value = (*emissive, 1.0)
            bsdf.inputs["Emission Strength"].default_value = emission_strength
        if alpha < 0.99:
            bsdf.inputs["Alpha"].default_value = alpha
    return mat


def _create_materials(cfg: ArchetypeConfig) -> Dict[str, bpy.types.Material]:
    return {
        "Hide": _make_material("Hide", cfg.hide_rgb, roughness=0.48, metallic=0.12),
        "Belly": _make_material("Belly", cfg.belly_rgb, roughness=0.56, metallic=0.08),
        "Membrane": _make_material(
            "Membrane", cfg.membrane_rgb, roughness=0.58, metallic=0.05, alpha=0.92
        ),
        "Horn": _make_material("Horn", cfg.horn_rgb, roughness=0.32, metallic=0.18),
        "Eye": _make_material(
            "Eye", cfg.eye_rgb, roughness=0.08, metallic=0.1,
            emissive=cfg.eye_rgb, emission_strength=3.0,
        ),
        "Mouth": _make_material("Mouth", (0.24, 0.05, 0.07), roughness=0.35, metallic=0.04),
        "Emissive": _make_material(
            "Emissive", cfg.emissive_rgb, roughness=0.22, metallic=0.15,
            emissive=cfg.emissive_rgb, emission_strength=2.2,
        ),
    }


def _new_mesh_obj(
    name: str, bm: bmesh.types.BMesh, mat: bpy.types.Material, subsurf: int = 1
) -> bpy.types.Object:
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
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
        # Applique le subsurf avant skinning pour des poids précis et rapides en WebGL.
        bpy.context.view_layer.objects.active = obj
        obj.select_set(True)
        bpy.ops.object.modifier_apply(modifier=mod.name)
        obj.select_set(False)
    return obj


def _loft_rings(
    bm: bmesh.types.BMesh, rings: List[List[Vector]], cap_start: bool = True, cap_end: bool = True
) -> None:
    """Connecte une liste d'anneaux de même cardinalité en tube organique fermé."""
    if len(rings) < 2:
        return
    n_seg = len(rings[0])
    bm_rings = [[bm.verts.new(p) for p in r] for r in rings]
    for i in range(len(bm_rings) - 1):
        r0, r1 = bm_rings[i], bm_rings[i + 1]
        for j in range(n_seg):
            jn = (j + 1) % n_seg
            try:
                bm.faces.new((r0[j], r0[jn], r1[jn], r1[j]))
            except ValueError:
                pass
    if cap_start:
        c = sum(rings[0], Vector()) / n_seg
        vc = bm.verts.new(c)
        for j in range(n_seg):
            jn = (j + 1) % n_seg
            try:
                bm.faces.new((vc, bm_rings[0][jn], bm_rings[0][j]))
            except ValueError:
                pass
    if cap_end:
        c = sum(rings[-1], Vector()) / n_seg
        vc = bm.verts.new(c)
        for j in range(n_seg):
            jn = (j + 1) % n_seg
            try:
                bm.faces.new((vc, bm_rings[-1][j], bm_rings[-1][jn]))
            except ValueError:
                pass


def _frame_at(pts: Sequence[Vector], i: int, up_hint: Vector = Vector((0, 0, 1))) -> Tuple[Vector, Vector, Vector]:
    """Repère orthonormé (tangent, right, up) le long d'une polyligne."""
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
    dorsal_keel: float = 0.14,
    belly_flat: float = 0.84,
    n_pts: int = 16,
) -> List[Vector]:
    """Section anatomique reptilienne : crête dorsale pincée, flancs musclés, ventre aplati."""
    ring: List[Vector] = []
    for k in range(n_pts):
        ang = 2.0 * math.pi * k / n_pts  # 0 = haut (+up), pi/2 = droite (+right), pi = bas (-up)
        s = math.sin(ang)
        c = math.cos(ang)
        # Flanc légèrement renflé en haut (côtes/épaule), effilé vers le ventre
        x = s * rx * (1.0 + 0.08 * c)
        if c >= 0:
            # Crête dorsale pincée au sommet
            keel = dorsal_keel * (c ** 5)
            z = (c ** 0.88) * rz_top + keel * rz_top
        else:
            # Ventre légèrement aplati / caréné
            z = -((-c) ** belly_flat) * rz_bot
        ring.append(center + right * x + up * z)
    return ring


def _build_tapered_tube(
    bm: bmesh.types.BMesh,
    pts: Sequence[Vector],
    radii: Sequence[Tuple[float, float]],
    n_seg: int = 10,
    up_hint: Vector = Vector((0, 0, 1)),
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
    _loft_rings(bm, rings, cap_start=True, cap_end=True)


def _add_curved_spike(
    bm: bmesh.types.BMesh,
    base: Vector,
    direction: Vector,
    curve_dir: Vector,
    length: float,
    r_base: float,
    r_tip: float = 0.008,
    steps: int = 7,
    n_seg: int = 8,
    flatten_x: float = 1.0,
) -> None:
    """Corne, croc, griffe ou épine dorsale courbée et effilée."""
    d0 = direction.normalized()
    c0 = curve_dir.normalized()
    pts: List[Vector] = []
    radii: List[Tuple[float, float]] = []
    for i in range(steps):
        u = i / (steps - 1)
        p = base + d0 * (length * u) + c0 * (length * 0.28 * u * u)
        r = r_base * ((1.0 - u) ** 0.85) + r_tip * u
        # Légères annelures sur la corne
        rib = 1.0 + (0.06 * math.sin(u * math.pi * 6) if length > 0.35 and u < 0.8 else 0.0)
        pts.append(p)
        radii.append((r * flatten_x * rib, r * rib))
    _build_tapered_tube(bm, pts, radii, n_seg=n_seg)


# ---------------------------------------------------------------------------
# Construction anatomique du dragon
# ---------------------------------------------------------------------------

def _spine_stations(cfg: ArchetypeConfig) -> Tuple[List[Vector], List[Tuple[float, float, float, float]]]:
    """Retourne les stations (position, (rx, rz_top, rz_bot, dorsal_keel)) de la queue à la nuque."""
    tl = cfg.tail_length
    nl = cfg.neck_length
    bw = cfg.body_width
    bd = cfg.body_depth

    # (y, z, rx, rz_top, rz_bot, keel) — -Y = avant, +Y = arrière (queue)
    # Queue courbée gracieusement sur le côté (+X) pour être bien lisible au 3/4 !
    raw = [
        # (x, y, z, rx, rz_top, rz_bot, keel)
        (0.95 * tl, 3.85 * tl, 1.32, 0.028, 0.028, 0.024, 0.06),
        (0.68 * tl, 3.30 * tl, 0.96, 0.068, 0.072, 0.062, 0.14),
        (0.38 * tl, 2.70 * tl, 0.80, 0.115, 0.122, 0.105, 0.18),
        (0.14 * tl, 2.08 * tl, 0.86, 0.180, 0.188, 0.162, 0.20),
        (0.04 * tl, 1.48 * tl, 1.02, 0.265, 0.260, 0.230, 0.20),
        # Bassin / croupe musclée
        (0.0, 0.96, 1.18, 0.45 * bw, 0.39 * bd, 0.36 * bd, 0.18),
        (0.0, 0.56, 1.24, 0.42 * bw, 0.36 * bd, 0.32 * bd, 0.16),
        # Taille affinée (silhouette prédatrice !)
        (0.0, 0.14, 1.22, 0.34 * bw, 0.32 * bd, 0.28 * bd, 0.16),
        # Cage thoracique profonde & garrot puissant
        (0.0, -0.34, 1.28, 0.52 * bw, 0.48 * bd, 0.46 * bd, 0.22),
        (0.0, -0.82, 1.38, 0.60 * bw, 0.52 * bd, 0.54 * bd, 0.24),
        (0.0, -1.20, 1.48, 0.46 * bw, 0.42 * bd, 0.42 * bd, 0.20),
        # Cou en S musclé (plonge légèrement puis se redresse fièrement)
        (0.0, -1.20 - 0.30 * nl, 1.66, 0.33 * bw, 0.32 * bd, 0.29 * bd, 0.20),
        (0.0, -1.20 - 0.62 * nl, 1.98, 0.26 * bw, 0.26 * bd, 0.24 * bd, 0.18),
        (0.0, -1.20 - 0.90 * nl, 2.26, 0.24 * bw, 0.24 * bd, 0.22 * bd, 0.16),
        (0.0, -1.20 - 1.10 * nl, 2.40, 0.25 * bw, 0.24 * bd, 0.21 * bd, 0.10),
    ]

    ctrl_pts = [Vector((r[0], r[1], r[2])) for r in raw]
    n_samples = 42
    pts = _catmull_rom(ctrl_pts, n_samples)

    # Interpolation linéaire des rayons le long des stations
    params: List[Tuple[float, float, float, float]] = []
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
        ))
    return pts, params


def _build_body_and_belly(
    cfg: ArchetypeConfig,
    spine_pts: List[Vector],
    spine_params: List[Tuple[float, float, float, float]],
    mats: Dict[str, bpy.types.Material],
) -> Tuple[bpy.types.Object, bpy.types.Object]:
    # Corps principal (peau continue queue -> thorax -> cou)
    bm_body = bmesh.new()
    rings: List[List[Vector]] = []
    for i, p in enumerate(spine_pts):
        _, right, up = _frame_at(spine_pts, i)
        rx, rzt, rzb, keel = spine_params[i]
        rings.append(_dragon_section(p, right, up, rx, rzt, rzb, dorsal_keel=keel, n_pts=16))
    _loft_rings(bm_body, rings, cap_start=True, cap_end=True)
    body_obj = _new_mesh_obj("Body_Hide", bm_body, mats["Hide"], subsurf=1)

    # Plaques ventrales segmentées (gorge, poitrail, ventre, début de queue)
    bm_belly = bmesh.new()
    for i in range(6, len(spine_pts) - 1):
        p = spine_pts[i]
        t, right, up = _frame_at(spine_pts, i)
        rx, _, rzb, _ = spine_params[i]
        plate_w = rx * 0.66
        plate_len = (spine_pts[i] - spine_pts[i - 1]).length * 0.82
        c = p - up * (rzb * 0.92)
        thick = max(0.025, rzb * 0.14)
        # Plaque hexagonale biseautée épousant le ventre
        v_top = [
            bm_belly.verts.new(c - right * plate_w - t * (plate_len * 0.45) + up * thick),
            bm_belly.verts.new(c + right * plate_w - t * (plate_len * 0.45) + up * thick),
            bm_belly.verts.new(c + right * (plate_w * 0.88) + t * (plate_len * 0.52) + up * thick),
            bm_belly.verts.new(c - right * (plate_w * 0.88) + t * (plate_len * 0.52) + up * thick),
        ]
        v_bot = [
            bm_belly.verts.new(c - right * (plate_w * 0.78) - t * (plate_len * 0.35) - up * (thick * 0.6)),
            bm_belly.verts.new(c + right * (plate_w * 0.78) - t * (plate_len * 0.35) - up * (thick * 0.6)),
            bm_belly.verts.new(c + right * (plate_w * 0.68) + t * (plate_len * 0.42) - up * (thick * 0.75)),
            bm_belly.verts.new(c - right * (plate_w * 0.68) + t * (plate_len * 0.42) - up * (thick * 0.75)),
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
    """Construit une tête reptilienne sculptée : crâne supérieur avec décrochement
    frontal marqué, mâchoire articulée ajustée, yeux lumineux bien visibles sous
    arcades sourcilières, cornes balayées vers l'arrière, crocs, bouche/langue."""
    hw = cfg.head_width * 0.92
    sl = cfg.snout_length * 0.80
    base = neck_tip + Vector((0.0, -0.02, 0.04))

    # --- 1. CRÂNE SUPÉRIEUR (décrochement crâne/museau net + orbites creusées) ---
    skull_spec = [
        # (dy, dz, width_x, top_z, bot_z, brow_flare, ridge_h)
        (0.14, 0.02, 0.25 * hw, 0.22, 0.12, 0.00, 0.03),
        (-0.06, 0.08, 0.36 * hw, 0.29, 0.10, 0.07, 0.06),       # Crâne arrière large + haut
        (-0.24 * sl, 0.07, 0.31 * hw, 0.26, 0.07, 0.11, 0.08),  # Arcade sourcilière (stop frontal !)
        (-0.42 * sl, -0.02, 0.21 * hw, 0.17, 0.05, 0.01, 0.07), # Décrochement marqué vers le museau
        (-0.70 * sl, -0.05, 0.17 * hw, 0.13, 0.04, 0.01, 0.06), # Pont nasal effilé
        (-0.92 * sl, -0.06, 0.16 * hw, 0.13, 0.04, 0.04, 0.05), # Renflement des narines
        (-1.08 * sl, -0.10, 0.09 * hw, 0.08, 0.04, 0.00, 0.02), # Bout du museau légèrement crochu
    ]

    bm_skull = bmesh.new()
    rings: List[List[Vector]] = []
    n_seg = 16
    for idx_s, (dy, dz, wx, tz, bz, brow, ridge) in enumerate(skull_spec):
        c = base + Vector((0.0, dy, dz))
        ring: List[Vector] = []
        for k in range(n_seg):
            a = 2.0 * math.pi * k / n_seg
            s, co = math.sin(a), math.cos(a)
            # Creuse légèrement l'orbite oculaire sur la station des yeux (idx_s == 2)
            # pour que le globe oculaire lumineux ressorte nettement sous l'arcade !
            in_orbit = idx_s == 2 and abs(s) > 0.72 and -0.15 < co < 0.45
            orbit_pinch = 0.80 if in_orbit else 1.0
            brow_bump = brow * max(0.0, math.sin(abs(a) * 2.0)) * (1.0 if co > 0.32 else 0.0)
            x = s * (wx * orbit_pinch + brow_bump)
            if co >= 0:
                z = (co ** 0.76) * tz + ridge * (co ** 6) + brow_bump * 0.50
            else:
                z = -((-co) ** 0.65) * bz
            ring.append(c + Vector((x, 0.0, z)))
        rings.append(ring)
    _loft_rings(bm_skull, rings, cap_start=True, cap_end=True)

    # Yeux bien visibles, légèrement inclinés vers l'avant (regard de prédateur !)
    eye_pos_r = base + Vector((0.268 * hw, -0.29 * sl, 0.075))
    for side in (-1.0, 1.0):
        ep = Vector((eye_pos_r.x * side, eye_pos_r.y, eye_pos_r.z))
        # Arcade sourcilière sculptée qui fronce AU-DESSUS de l'œil sans le cacher
        brow_pts = [
            ep + Vector((-0.02 * side, 0.14, 0.11)),
            ep + Vector((0.04 * side, 0.02, 0.095)),
            ep + Vector((0.03 * side, -0.09, 0.055)),
            ep + Vector((-0.02 * side, -0.16, 0.01)),
        ]
        _build_tapered_tube(
            bm_skull, brow_pts,
            [(0.038, 0.038), (0.046, 0.038), (0.036, 0.030), (0.018, 0.016)],
            n_seg=8,
        )
        # Paupière inférieure / pommette anguleuse sous l'œil
        cheek_pts = [
            ep + Vector((0.03 * side, 0.14, -0.06)),
            ep + Vector((0.04 * side, -0.01, -0.075)),
            ep + Vector((-0.02 * side, -0.13, -0.065)),
        ]
        _build_tapered_tube(
            bm_skull, cheek_pts,
            [(0.038, 0.032), (0.036, 0.028), (0.020, 0.018)],
            n_seg=8,
        )
        # Capuchon de narine sculpté
        np = base + Vector((0.105 * hw * side, -0.89 * sl, 0.015))
        _add_curved_spike(
            bm_skull, np, Vector((0.25 * side, 0.85, 0.35)), Vector((0, 0, -0.5)),
            length=0.095, r_base=0.036, r_tip=0.012, steps=4, n_seg=6,
        )

    skull_obj = _new_mesh_obj("Head_Skull", bm_skull, mats["Hide"], subsurf=1)

    # --- 2. MÂCHOIRE INFÉRIEURE ARTICULÉE (jointive au repos, s'ouvre à 42° en ROAR !) ---
    jaw_pivot = base + Vector((0.0, -0.12, -0.03))
    jaw_spec = [
        (0.04, 0.00, 0.24 * hw, 0.06, 0.10),
        (-0.18 * sl, -0.04, 0.21 * hw, 0.055, 0.105),
        (-0.46 * sl, -0.055, 0.155 * hw, 0.045, 0.085),
        (-0.74 * sl, -0.06, 0.115 * hw, 0.040, 0.068),
        (-0.92 * sl, -0.055, 0.065 * hw, 0.035, 0.050),
    ]
    bm_jaw = bmesh.new()
    j_rings: List[List[Vector]] = []
    for dy, dz, wx, tz, bz in jaw_spec:
        c = jaw_pivot + Vector((0.0, dy, dz))
        ring = []
        for k in range(12):
            a = 2.0 * math.pi * k / 12
            s, co = math.sin(a), math.cos(a)
            x = s * wx
            z = co * (tz if co >= 0 else bz)
            ring.append(c + Vector((x, 0.0, z)))
        j_rings.append(ring)
    _loft_rings(bm_jaw, j_rings, cap_start=True, cap_end=True)
    jaw_obj = _new_mesh_obj("Head_Jaw", bm_jaw, mats["Hide"], subsurf=1)

    # --- 3. INTÉRIEUR DE GUEULE, LANGUE & GORGE LUMINEUSE (bien rentrés au repos) ---
    bm_mouth = bmesh.new()
    tongue_pts = [
        jaw_pivot + Vector((0.0, -0.08, -0.02)),
        jaw_pivot + Vector((0.0, -0.40 * sl, -0.04)),
        jaw_pivot + Vector((0.0, -0.68 * sl, -0.045)),
    ]
    _build_tapered_tube(bm_mouth, tongue_pts, [(0.085, 0.032), (0.065, 0.024), (0.025, 0.012)], n_seg=8)
    mouth_obj = _new_mesh_obj("Head_Mouth", bm_mouth, mats["Mouth"], subsurf=1)

    bm_throat = bmesh.new()
    bmesh.ops.create_icosphere(
        bm_throat, subdivisions=2, radius=0.095,
        matrix=Matrix.Translation(jaw_pivot + Vector((0.0, -0.08, 0.01))),
    )
    throat_obj = _new_mesh_obj("Head_Throat_Emissive", bm_throat, mats["Emissive"], subsurf=0)

    # --- 4. YEUX LUMINEUX (+ pupille sombre fendue sur l'iris !) ---
    bm_eyes = bmesh.new()
    er = 0.066 * cfg.eye_scale
    for side in (-1.0, 1.0):
        ep = Vector((eye_pos_r.x * side, eye_pos_r.y, eye_pos_r.z))
        bmesh.ops.create_uvsphere(
            bm_eyes, u_segments=14, v_segments=10, radius=er,
            matrix=Matrix.Translation(ep) @ Matrix.Diagonal((0.92, 1.08, 0.96, 1.0)),
        )
    eyes_obj = _new_mesh_obj("Head_Eyes", bm_eyes, mats["Eye"], subsurf=0)

    # --- 5. CORNES BALAYÉES VERS L'ARRIÈRE, PLAQUES AURICULAIRES & CROCS ---
    bm_horns = bmesh.new()
    bm_jaw_teeth = bmesh.new()

    for side in (-1.0, 1.0):
        if cfg.horn_style == "royal":
            # Cornes royales balayées FIÈREMENT vers l'arrière (style Drogon/Smaug)
            _add_curved_spike(
                bm_horns,
                base + Vector((0.18 * hw * side, -0.08, 0.24)),
                Vector((0.32 * side, 0.94, 0.24)),
                Vector((0.10 * side, 0.35, 0.48)),
                length=1.08, r_base=0.072, r_tip=0.010, steps=9, n_seg=10,
            )
            _add_curved_spike(
                bm_horns,
                base + Vector((0.28 * hw * side, -0.04, 0.08)),
                Vector((0.44 * side, 0.89, 0.04)),
                Vector((0.08 * side, 0.35, 0.18)),
                length=0.52, r_base=0.042, r_tip=0.008, steps=6, n_seg=8,
            )
            _add_curved_spike(
                bm_horns,
                base + Vector((0.25 * hw * side, -0.10, -0.03)),
                Vector((0.50 * side, 0.84, -0.15)),
                Vector((0, 0.3, -0.05)),
                length=0.30, r_base=0.028, r_tip=0.006, steps=5, n_seg=6,
            )
        elif cfg.horn_style == "crystal":
            # Couronne cristalline balayée arrière (wyverne de glace/cristal)
            _add_curved_spike(
                bm_horns,
                base + Vector((0.16 * hw * side, -0.10, 0.24)),
                Vector((0.26 * side, 0.94, 0.28)),
                Vector((0.06 * side, 0.35, 0.25)),
                length=1.18, r_base=0.064, r_tip=0.006, steps=8, n_seg=6,
            )
            _add_curved_spike(
                bm_horns,
                base + Vector((0.24 * hw * side, -0.06, 0.14)),
                Vector((0.38 * side, 0.91, 0.12)),
                Vector((0.05 * side, 0.35, 0.08)),
                length=0.72, r_base=0.042, r_tip=0.005, steps=6, n_seg=6,
            )
            _add_curved_spike(
                bm_horns,
                base + Vector((0.22 * hw * side, -0.12, -0.01)),
                Vector((0.44 * side, 0.88, -0.10)),
                Vector((0, 0.35, 0)),
                length=0.40, r_base=0.028, r_tip=0.005, steps=5, n_seg=6,
            )
        else:
            # Style "fury" (Nocturnyx) : larges plaques auriculaires balayées + nubs
            _add_curved_spike(
                bm_horns,
                base + Vector((0.22 * hw * side, -0.06, 0.21)),
                Vector((0.40 * side, 0.90, 0.26)),
                Vector((0.08 * side, 0.25, -0.18)),
                length=0.82, r_base=0.095, r_tip=0.020, steps=7, n_seg=8, flatten_x=0.42,
            )
            _add_curved_spike(
                bm_horns,
                base + Vector((0.30 * hw * side, -0.04, 0.09)),
                Vector((0.55 * side, 0.83, 0.06)),
                Vector((0.05 * side, 0.25, -0.12)),
                length=0.52, r_base=0.062, r_tip=0.015, steps=6, n_seg=8, flatten_x=0.46,
            )
            _add_curved_spike(
                bm_horns,
                base + Vector((0.30 * hw * side, -0.10, -0.01)),
                Vector((0.66 * side, 0.74, -0.08)),
                Vector((0, 0.2, -0.08)),
                length=0.32, r_base=0.040, r_tip=0.010, steps=5, n_seg=6, flatten_x=0.52,
            )

        # Crocs supérieurs acérés et resserrés
        for frac, f_len, f_rad in [
            (0.92, 0.105, 0.020),
            (0.76, 0.080, 0.016),
            (0.60, 0.068, 0.014),
            (0.45, 0.058, 0.013),
        ]:
            fx = (0.09 + (1.0 - frac) * 0.11) * hw * side
            fy = -frac * 0.98 * sl
            fz = -0.045 - frac * 0.035
            _add_curved_spike(
                bm_horns,
                base + Vector((fx, fy, fz)),
                Vector((-0.06 * side, 0.14, -1.0)),
                Vector((0.0, 0.30, -0.2)),
                length=f_len, r_base=f_rad, r_tip=0.004, steps=4, n_seg=6,
            )

        # Crocs inférieurs (sur la mâchoire articulée)
        for frac, f_len, f_rad in [
            (0.86, 0.085, 0.016),
            (0.68, 0.068, 0.014),
            (0.50, 0.055, 0.012),
        ]:
            fx = (0.075 + (1.0 - frac) * 0.095) * hw * side
            fy = -frac * 0.84 * sl
            fz = -0.045
            _add_curved_spike(
                bm_jaw_teeth,
                jaw_pivot + Vector((fx, fy, fz)),
                Vector((-0.05 * side, -0.08, 1.0)),
                Vector((0.0, 0.25, 0.2)),
                length=f_len, r_base=f_rad, r_tip=0.004, steps=4, n_seg=6,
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
            "horns": horns_obj,
            "jaw_teeth": jaw_teeth_obj,
        },
        jaw_pivot,
    )


def _build_dorsal_spines_and_tail_fin(
    cfg: ArchetypeConfig,
    spine_pts: List[Vector],
    spine_params: List[Tuple[float, float, float, float]],
    mats: Dict[str, bpy.types.Material],
) -> Tuple[bpy.types.Object, bpy.types.Object]:
    """Crête d'épines dorsales courbées le long du cou/dos/queue + aileron caudal."""
    bm_spines = bmesh.new()
    n = len(spine_pts)
    # Une épine toutes les stations du cou jusqu'au bout de la queue
    for i in range(2, n - 1):
        p = spine_pts[i]
        t, right, up = _frame_at(spine_pts, i)
        _, rzt, _, _ = spine_params[i]
        # Hauteur maximale sur la nuque et le garrot, décroissante vers la queue
        u = i / (n - 1)  # 0 = bout de queue, 1 = tête
        envelope = math.sin(min(1.0, u * 1.15) * math.pi * 0.85)
        length = (0.12 + 0.36 * envelope) * cfg.spine_height
        r_base = 0.025 + 0.042 * envelope
        base = p + up * (rzt * 0.92)
        # Inclinée vers l'arrière (-t car spine va de la queue +Y vers tête -Y)
        direction = (up * 0.82 - t * 0.58).normalized()
        _add_curved_spike(
            bm_spines, base, direction, -t,
            length=length, r_base=r_base, r_tip=0.005,
            steps=5, n_seg=6, flatten_x=0.35,
        )
    spines_obj = _new_mesh_obj("Dorsal_Spines", bm_spines, mats["Horn"], subsurf=0)

    # Aileron caudal sculpté au bout de la queue (index 0..4)
    bm_fin = bmesh.new()
    tip = spine_pts[0]
    t0, right0, up0 = _frame_at(spine_pts, 1)
    if cfg.tail_fin == "twin_fins":
        # Doubles ailerons horizontaux façon Fury nocturne
        for side in (-1.0, 1.0):
            pts = [
                tip + t0 * 0.55 + right0 * (0.03 * side),
                tip + t0 * 0.35 + right0 * (0.42 * side) + up0 * 0.03,
                tip + t0 * 0.08 + right0 * (0.50 * side) + up0 * 0.01,
                tip - t0 * 0.22 + right0 * (0.30 * side) - up0 * 0.02,
                tip - t0 * 0.10 + right0 * (0.02 * side),
            ]
            verts_top = [bm_fin.verts.new(v + up0 * 0.014) for v in pts]
            verts_bot = [bm_fin.verts.new(v - up0 * 0.014) for v in pts]
            bm_fin.faces.new(verts_top if side > 0 else list(reversed(verts_top)))
            bm_fin.faces.new(list(reversed(verts_bot)) if side > 0 else verts_bot)
            for k in range(len(pts)):
                kn = (k + 1) % len(pts)
                bm_fin.faces.new((verts_top[k], verts_bot[k], verts_bot[kn], verts_top[kn]))
    elif cfg.tail_fin == "blade":
        # Lame verticale acérée (wyverne)
        pts = [
            tip + t0 * 0.72,
            tip + t0 * 0.32 + up0 * 0.30,
            tip - t0 * 0.18 + up0 * 0.16,
            tip - t0 * 0.32,
            tip + t0 * 0.18 - up0 * 0.14,
        ]
        verts_l = [bm_fin.verts.new(v + right0 * 0.014) for v in pts]
        verts_r = [bm_fin.verts.new(v - right0 * 0.014) for v in pts]
        bm_fin.faces.new(verts_l)
        bm_fin.faces.new(list(reversed(verts_r)))
        for k in range(len(pts)):
            kn = (k + 1) % len(pts)
            bm_fin.faces.new((verts_l[k], verts_r[k], verts_r[kn], verts_l[kn]))
    else:
        # Fer de lance barbelé (western drake)
        for side in (-1.0, 1.0):
            pts = [
                tip + t0 * 0.62 + right0 * (0.02 * side),
                tip + t0 * 0.38 + right0 * (0.32 * side),
                tip - t0 * 0.34,
                tip + t0 * 0.15 + right0 * (0.02 * side),
            ]
            verts_t = [bm_fin.verts.new(v + up0 * 0.016) for v in pts]
            verts_b = [bm_fin.verts.new(v - up0 * 0.016) for v in pts]
            bm_fin.faces.new(verts_t if side > 0 else list(reversed(verts_t)))
            bm_fin.faces.new(list(reversed(verts_b)) if side > 0 else verts_b)
            for k in range(len(pts)):
                kn = (k + 1) % len(pts)
                bm_fin.faces.new((verts_t[k], verts_b[k], verts_b[kn], verts_t[kn]))

    fin_obj = _new_mesh_obj("Tail_Fin_Membrane", bm_fin, mats["Membrane"], subsurf=1)
    return spines_obj, fin_obj


def _build_legs(
    cfg: ArchetypeConfig,
    mats: Dict[str, bpy.types.Material],
) -> Tuple[bpy.types.Object, bpy.types.Object, Dict[str, List[Vector]]]:
    """Construit des pattes digitigrades articulées (cuisses puissantes, genoux, jarrets, griffes)."""
    bm_legs = bmesh.new()
    bm_claws = bmesh.new()
    joints: Dict[str, List[Vector]] = {}

    bw = cfg.body_width

    def add_foot(ankle: Vector, side: float, scale: float) -> None:
        # Coussinet / métatarse soudé à la cheville (supprime tout interstice !)
        bmesh.ops.create_icosphere(
            bm_legs,
            subdivisions=2,
            radius=0.115 * scale,
            matrix=Matrix.Translation(ankle + Vector((0.0, -0.03 * scale, 0.01 * scale)))
            @ Matrix.Diagonal((1.15, 1.35, 0.72, 1.0)),
        )
        # 3 orteils déployés vers l'avant (-Y) ancrés DANS le coussinet
        for spread_x, length in [(-0.24, 0.36), (0.0, 0.44), (0.24, 0.36)]:
            toe_dir = Vector((spread_x * scale + 0.04 * side, -1.0, -0.14)).normalized()
            p0 = ankle + Vector((spread_x * 0.14 * scale, 0.02 * scale, 0.01 * scale))
            p1 = p0 + toe_dir * (length * 0.56 * scale)
            p2 = p1 + Vector((toe_dir.x * 0.45, -0.95, -0.10)).normalized() * (length * 0.46 * scale)
            _build_tapered_tube(
                bm_legs, [p0, p1, p2],
                [(0.072 * scale, 0.064 * scale), (0.055 * scale, 0.050 * scale), (0.038 * scale, 0.035 * scale)],
                n_seg=8,
            )
            # Griffe recourbée
            _add_curved_spike(
                bm_claws, p2,
                Vector((spread_x * 0.15, -0.92, -0.35)),
                Vector((0.0, -0.1, -0.9)),
                length=0.20 * scale, r_base=0.032 * scale, r_tip=0.004, steps=5, n_seg=6,
            )
        # Ergot arrière
        dew = ankle + Vector((0.0, 0.08 * scale, 0.03 * scale))
        _add_curved_spike(
            bm_claws, dew, Vector((0, 0.85, -0.48)), Vector((0, 0, -0.8)),
            length=0.14 * scale, r_base=0.026 * scale, r_tip=0.004, steps=4, n_seg=6,
        )

    # --- PATTES ARRIÈRE DIGITIGRADES (tous archétypes) ---
    for side, tag in ((1.0, "L"), (-1.0, "R")):
        hip = Vector((0.40 * bw * side, 0.92, 1.15))
        knee = Vector((0.54 * bw * side, 0.52, 0.78))
        hock = Vector((0.50 * bw * side, 1.05, 0.42))
        ankle = Vector((0.48 * bw * side, 0.78, 0.08))
        joints[f"Hind_{tag}"] = [hip, knee, hock, ankle]

        leg_pts = _catmull_rom([hip, knee, hock, ankle], 14)
        # Cuisse musclée -> genou -> tibia tendu -> jarret fin -> métatarse
        r_prof = [
            (0.24, 0.28), (0.25, 0.27), (0.21, 0.23), (0.16, 0.17),
            (0.14, 0.15), (0.13, 0.14), (0.11, 0.12), (0.095, 0.105),
            (0.088, 0.098), (0.085, 0.092), (0.080, 0.085), (0.078, 0.080),
            (0.082, 0.075), (0.095, 0.068),
        ]
        _build_tapered_tube(bm_legs, leg_pts, r_prof, n_seg=10, up_hint=Vector((0, -1, 0)))
        add_foot(ankle, side, scale=1.05)

    # --- PATTES AVANT (quadrupèdes uniquement : western_drake & night_stalker) ---
    if cfg.quadruped:
        for side, tag in ((1.0, "L"), (-1.0, "R")):
            shld = Vector((0.48 * bw * side, -0.78, 1.24))
            elbow = Vector((0.58 * bw * side, -0.44, 0.72))
            wrist = Vector((0.52 * bw * side, -0.76, 0.10))
            joints[f"Fore_{tag}"] = [shld, elbow, wrist]

            fore_pts = _catmull_rom([shld, elbow, wrist], 12)
            r_prof = [
                (0.22, 0.24), (0.21, 0.22), (0.17, 0.18), (0.14, 0.15),
                (0.13, 0.13), (0.12, 0.12), (0.105, 0.108), (0.095, 0.098),
                (0.085, 0.088), (0.082, 0.082), (0.085, 0.078), (0.095, 0.068),
            ]
            _build_tapered_tube(bm_legs, fore_pts, r_prof, n_seg=10, up_hint=Vector((0, -1, 0)))
            add_foot(wrist, side, scale=0.95)

    legs_obj = _new_mesh_obj("Legs_Hide", bm_legs, mats["Hide"], subsurf=1)
    claws_obj = _new_mesh_obj("Legs_Claws", bm_claws, mats["Horn"], subsurf=0)
    return legs_obj, claws_obj, joints


def _build_wings(
    cfg: ArchetypeConfig,
    mats: Dict[str, bpy.types.Material],
) -> Tuple[bpy.types.Object, bpy.types.Object, bpy.types.Object, Dict[str, List[Vector]]]:
    """Ailes articulées de dragon : humérus, coude, avant-bras, griffe de pouce,
    4 phalanges courbes et membranes cambrées festonnées."""
    bm_arms = bmesh.new()
    bm_web = bmesh.new()
    bm_claws = bmesh.new()
    wing_joints: Dict[str, List[Vector]] = {}

    ws = cfg.wing_span
    wc = cfg.wing_chord
    bw = cfg.body_width

    for side, tag in ((1.0, "L"), (-1.0, "R")):
        # Articulations du bras alaire (pose déployée majestueuse)
        shld = Vector((0.40 * bw * side, -0.68, 1.54))
        elbow = Vector((1.18 * ws * side, -0.22, 1.92))
        wrist = Vector((2.28 * ws * side, -0.78, 2.58))
        wing_tip = Vector((4.15 * ws * side, -0.18, 2.28))
        wing_joints[tag] = [shld, elbow, wrist, wing_tip]

        # Bras + avant-bras musclé
        arm_pts = _catmull_rom([shld, elbow, wrist], 12)
        arm_r = [
            (0.17, 0.16), (0.16, 0.15), (0.14, 0.13), (0.125, 0.115),
            (0.115, 0.105), (0.11, 0.10), (0.10, 0.095), (0.092, 0.088),
            (0.085, 0.080), (0.080, 0.075), (0.082, 0.078), (0.090, 0.084),
        ]
        _build_tapered_tube(bm_arms, arm_pts, arm_r, n_seg=10)

        # Griffe de pouce au poignet (signature dragon !)
        _add_curved_spike(
            bm_claws,
            wrist + Vector((0.02 * side, -0.08, 0.05)),
            Vector((0.28 * side, -0.88, 0.36)),
            Vector((0.0, -0.25, -0.75)),
            length=0.34, r_base=0.048, r_tip=0.006, steps=6, n_seg=6,
        )

        # 4 doigts (phalanges) en éventail courbe depuis le poignet
        finger_defs = [
            # Doigt 1 : bord d'attaque principal (très long, élégante arche vers l'extérieur)
            [
                wrist,
                Vector((3.25 * ws * side, -0.64, 2.54)),
                wing_tip,
            ],
            # Doigt 2 : grande envergure arrière-extérieur
            [
                wrist,
                Vector((3.00 * ws * side, 0.06 * wc, 2.02)),
                Vector((3.48 * ws * side, 0.88 * wc, 1.44)),
            ],
            # Doigt 3 : milieu de voilure
            [
                wrist,
                Vector((2.40 * ws * side, 0.34 * wc, 1.72)),
                Vector((2.48 * ws * side, 1.28 * wc, 0.96)),
            ],
            # Doigt 4 : bord interne proche du flanc
            [
                wrist,
                Vector((1.72 * ws * side, 0.42 * wc, 1.48)),
                Vector((1.48 * ws * side, 1.26 * wc, 0.82)),
            ],
        ]

        finger_curves: List[List[Vector]] = []
        for f_idx, ctrl in enumerate(finger_defs):
            curve = _catmull_rom(ctrl, 9)
            finger_curves.append(curve)
            r0 = 0.058 if f_idx == 0 else 0.042
            r1 = 0.012 if f_idx == 0 else 0.010
            radii = [
                (r0 * (1 - u) + r1 * u, (r0 * (1 - u) + r1 * u) * 0.88)
                for u in (k / (len(curve) - 1) for k in range(len(curve)))
            ]
            _build_tapered_tube(bm_arms, curve, radii, n_seg=7)

        # Panneaux de membrane cambrés et festonnés entre les doigts + attache flanc
        def add_web_panel(curve_a: List[Vector], curve_b: List[Vector], scallop: float, camber: float) -> None:
            nu = len(curve_a)  # radial (poignet -> bout)
            nv = 6             # transversal (doigt A -> doigt B)
            grid: List[List[bmesh.types.BMVert]] = []
            for iu in range(nu):
                u = iu / (nu - 1)
                pa = curve_a[iu]
                pb = curve_b[iu]
                row: List[bmesh.types.BMVert] = []
                for iv in range(nv):
                    v = iv / (nv - 1)
                    # Interpolation de base
                    p = pa.lerp(pb, v)
                    # Feston parabolique prononcé près du bord de fuite (u proche de 1)
                    arch = 4.0 * v * (1.0 - v)  # 0 aux doigts, 1 au milieu du panneau
                    pull_in = scallop * (u ** 2.1) * arch
                    # Ramène légèrement le bord libre vers le poignet (courbe concave élégante)
                    dir_wrist = (wrist - p)
                    if dir_wrist.length > 1e-4:
                        p = p + dir_wrist.normalized() * pull_in
                    # Cambrure aérodynamique (léger bombé vers le haut/avant)
                    p = p + Vector((0.0, -camber * 0.25 * arch * math.sin(u * math.pi), camber * arch * math.sin(u * math.pi)))
                    row.append(bm_web.verts.new(p))
                grid.append(row)
            for iu in range(nu - 1):
                for iv in range(nv - 1):
                    v00, v01 = grid[iu][iv], grid[iu][iv + 1]
                    v11, v10 = grid[iu + 1][iv + 1], grid[iu + 1][iv]
                    try:
                        if side > 0:
                            bm_web.faces.new((v00, v01, v11, v10))
                        else:
                            bm_web.faces.new((v00, v10, v11, v01))
                    except ValueError:
                        pass

        # 3 panneaux inter-digitaux
        add_web_panel(finger_curves[0], finger_curves[1], scallop=0.38, camber=0.14)
        add_web_panel(finger_curves[1], finger_curves[2], scallop=0.34, camber=0.13)
        add_web_panel(finger_curves[2], finger_curves[3], scallop=0.30, camber=0.12)

        # Panneau interne (doigt 4 -> coude -> flanc/bassin, même sens radial poignet->corps !)
        flank_curve = _catmull_rom(
            [
                wrist,
                elbow + Vector((0.0, 0.06, -0.05)),
                Vector((0.48 * bw * side, 0.16, 1.32)),
                Vector((0.36 * bw * side, 0.88, 1.16)),
            ],
            9,
        )
        add_web_panel(finger_curves[3], flank_curve, scallop=0.14, camber=0.07)

        # Patagium avant (fine membrane tendue entre épaule et poignet devant le coude)
        pat_a = _catmull_rom([shld, elbow + Vector((0.0, 0.04, -0.04))], 6)
        pat_b = _catmull_rom([shld + Vector((0.0, -0.04, 0.02)), wrist + Vector((0.0, 0.04, -0.03))], 6)
        add_web_panel(pat_a, pat_b, scallop=0.04, camber=0.03)

    arms_obj = _new_mesh_obj("Wings_Arms", bm_arms, mats["Hide"], subsurf=1)
    web_obj = _new_mesh_obj("Wings_Membrane", bm_web, mats["Membrane"], subsurf=1)
    claws_obj = _new_mesh_obj("Wings_Claws", bm_claws, mats["Horn"], subsurf=0)
    return arms_obj, web_obj, claws_obj, wing_joints


# ---------------------------------------------------------------------------
# Armature hiérarchique, skinning analytique doux & 7 animations glTF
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
    # Points clés sur la colonne vertébrale (index 0=bout queue, n-1=tête)
    p_pelvis = spine_pts[int(n * 0.36)]
    p_waist = spine_pts[int(n * 0.50)]
    p_chest = spine_pts[int(n * 0.68)]
    p_neck1 = spine_pts[int(n * 0.80)]
    p_neck2 = spine_pts[int(n * 0.91)]
    p_head_base = spine_pts[-1]
    p_snout = p_head_base + Vector((0.0, -1.15 * cfg.snout_length, -0.05))

    add_bone("Root", Vector((0, 0, 0)), Vector((0, -0.4, 0)))
    add_bone("Pelvis", p_pelvis, p_waist, "Root")
    add_bone("Spine", p_waist, p_chest, "Pelvis")
    add_bone("Chest", p_chest, p_neck1, "Spine")
    add_bone("Neck1", p_neck1, p_neck2, "Chest")
    add_bone("Neck2", p_neck2, p_head_base, "Neck1")
    add_bone("Head", p_head_base, p_snout, "Neck2")
    add_bone("Jaw", jaw_pivot, jaw_pivot + Vector((0, -0.95 * cfg.snout_length, -0.08)), "Head")

    # Chaîne de queue (4 os souples)
    t_idx = [int(n * 0.36), int(n * 0.27), int(n * 0.18), int(n * 0.09), 0]
    parent_t = "Pelvis"
    for k in range(4):
        bname = f"Tail{k + 1}"
        add_bone(bname, spine_pts[t_idx[k]], spine_pts[t_idx[k + 1]], parent_t)
        parent_t = bname

    # Ailes (4 os par côté : Shoulder -> Elbow -> Wrist -> Tip)
    for tag in ("L", "R"):
        shld, elbow, wrist, tip = wing_joints[tag]
        add_bone(f"WingShoulder.{tag}", shld, elbow, "Chest")
        add_bone(f"WingElbow.{tag}", elbow, wrist, f"WingShoulder.{tag}")
        add_bone(f"WingWrist.{tag}", wrist, tip, f"WingElbow.{tag}")
        mid_tip = wrist.lerp(tip, 0.55)
        add_bone(f"WingTip.{tag}", mid_tip, tip + Vector((0.3 * (1 if tag == "L" else -1), 0.2, -0.15)), f"WingWrist.{tag}")

    # Pattes arrière
    for tag in ("L", "R"):
        hip, knee, hock, ankle = leg_joints[f"Hind_{tag}"]
        add_bone(f"HindHip.{tag}", hip, knee, "Pelvis")
        add_bone(f"HindKnee.{tag}", knee, hock, f"HindHip.{tag}")
        add_bone(f"HindAnkle.{tag}", hock, ankle, f"HindKnee.{tag}")

    # Pattes avant (si quadrupède)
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
    """Assigne des poids doux normalisés par distance aux os autorisés (zéro défaut bone-heat)."""
    obj.parent = arm_obj
    mod = obj.modifiers.new("Armature", "ARMATURE")
    mod.object = arm_obj

    vgroups = {b: obj.vertex_groups.new(name=b) for b in allowed_bones}
    mesh = obj.data

    if len(allowed_bones) == 1:
        vg = vgroups[allowed_bones[0]]
        vg.add([v.index for v in mesh.vertices], 1.0, "REPLACE")
        return

    segs = [(b, bone_segs[b][0], bone_segs[b][1]) for b in allowed_bones]
    for v in mesh.vertices:
        p = v.co
        # Calcul des distances et poids inversement exponentiels (top 3 os)
        scored: List[Tuple[float, str]] = []
        for b, a, bb in segs:
            d = _dist_to_segment(p, a, bb)
            scored.append((d, b))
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
    """Crée 7 animations fluides (Idle, Perch, Fly, Spawn, Alert, Roar, FlyAway) sur NLA."""
    bpy.context.view_layer.objects.active = arm_obj
    arm_obj.select_set(True)
    bpy.ops.object.mode_set(mode="POSE")

    for pb in arm_obj.pose.bones:
        pb.rotation_mode = "XYZ"

    if not arm_obj.animation_data:
        arm_obj.animation_data_create()

    fps = 24
    bpy.context.scene.render.fps = fps

    def record_action(name: str, frames: int, pose_fn) -> None:
        action = bpy.data.actions.new(name=name)
        arm_obj.animation_data.action = action
        for f in range(frames + 1):
            t = f / frames  # 0..1 inclus (boucle parfaite quand pose(0) == pose(1))
            # Reset pose
            for pb in arm_obj.pose.bones:
                pb.location = (0.0, 0.0, 0.0)
                pb.rotation_euler = (0.0, 0.0, 0.0)
            pose_fn(arm_obj.pose.bones, t)
            for pb in arm_obj.pose.bones:
                if pb.location.length > 1e-6 or any(abs(a) > 1e-6 for a in pb.rotation_euler):
                    pb.keyframe_insert(data_path="rotation_euler", frame=f + 1)
                    if pb.name == "Root":
                        pb.keyframe_insert(data_path="location", frame=f + 1)
        # Empile l'action en piste NLA pour que l'exporteur glTF les exporte toutes !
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

    # 1. IDLE : respiration calme, ailes légèrement repliées qui palpitent, balancement de queue
    def pose_idle(bones, t: float) -> None:
        w = 2 * math.pi * t
        s = math.sin(w)
        c = math.cos(w)
        bones["Root"].location = Vector((0, 0, 0.03 * s))
        set_rot(bones, "Chest", rx=0.04 * s)
        set_rot(bones, "Neck1", rx=-0.05 * s, rz=0.06 * math.sin(w * 0.5))
        set_rot(bones, "Neck2", rx=0.04 * c)
        set_rot(bones, "Head", rx=0.05 * s, rz=0.10 * math.sin(w))
        set_rot(bones, "Jaw", rx=0.04 * max(0.0, s))
        set_wing_sym(bones, sh_x=-0.12 + 0.08 * s, sh_z=0.22, el_x=-0.20 + 0.06 * c, wr_x=0.08 * s, tip_x=0.10 * c)
        for k in range(1, 5):
            set_rot(bones, f"Tail{k}", rx=0.04 * math.sin(w - k * 0.7), rz=0.12 * math.sin(w - k * 0.85))

    # 2. PERCH : posé vigilant sur une fenêtre, ailes à demi repliées fièrement
    def pose_perch(bones, t: float) -> None:
        w = 2 * math.pi * t
        s = math.sin(w)
        set_rot(bones, "Chest", rx=0.05 + 0.03 * s)
        set_rot(bones, "Neck1", rx=-0.08 + 0.04 * s)
        set_rot(bones, "Head", rx=0.06, rz=0.14 * math.sin(w))
        set_wing_sym(bones, sh_x=-0.22 + 0.04 * s, sh_z=0.38, el_x=-0.34, wr_x=-0.12, tip_x=0.05 * s)
        for k in range(1, 5):
            set_rot(bones, f"Tail{k}", rx=-0.08 + 0.03 * math.sin(w - k * 0.6), rz=0.09 * math.sin(w - k * 0.8))

    # 3. FLY : vrai battement d'ailes puissant avec déphasage coude/poignet/pointe + portance corps
    def pose_fly(bones, t: float) -> None:
        w = 2 * math.pi * t
        # Sinus biaisé : descente motrice plus ample et nerveuse que la remontée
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
            sh_x=0.10 + 0.62 * stroke,
            sh_z=-0.08 + 0.14 * math.cos(w),
            el_x=-0.14 + 0.42 * lag1,
            wr_x=0.05 + 0.36 * lag2,
            tip_x=0.32 * math.sin(w - 1.65),
        )
        # Pattes repliées aérodynamiquement en vol
        for tag in ("L", "R"):
            set_rot(bones, f"HindHip.{tag}", rx=0.58 + 0.06 * lift)
            set_rot(bones, f"HindKnee.{tag}", rx=-0.45)
            set_rot(bones, f"HindAnkle.{tag}", rx=0.38)
            if cfg.quadruped:
                set_rot(bones, f"ForeShld.{tag}", rx=0.65)
                set_rot(bones, f"ForeElbow.{tag}", rx=-0.65)
        # Ondulation sinueuse de la queue
        for k in range(1, 5):
            set_rot(bones, f"Tail{k}", rx=0.12 * math.sin(w - 1.0 - k * 0.75), rz=0.08 * math.sin(w - k * 0.8))

    # 4. SPAWN : arrivée en piqué puis freinage ailes déployées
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

    # 5. ALERT : sursaut curieux / défensif au clic
    def pose_alert(bones, t: float) -> None:
        snap = math.sin(t * math.pi)
        set_rot(bones, "Chest", rx=0.14 * snap)
        set_rot(bones, "Neck1", rx=-0.22 * snap)
        set_rot(bones, "Head", rx=0.18 * snap, rz=0.18 * math.sin(t * math.pi * 2))
        set_rot(bones, "Jaw", rx=0.22 * snap)
        set_wing_sym(bones, sh_x=0.28 * snap, sh_z=-0.15 * snap, el_x=0.15 * snap, wr_x=0.12 * snap, tip_x=0.12 * snap)
        for k in range(1, 5):
            set_rot(bones, f"Tail{k}", rz=0.18 * snap * (1 if k % 2 == 0 else -0.6))

    # 6. ROAR : rugissement cinématographique — cabrage, ailes déployées, MÂCHOIRE GRANDE OUVERTE !
    def pose_roar(bones, t: float) -> None:
        # Montée rapide (0..0.28), maintien puissant (0.28..0.72), détente (0.72..1.0)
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
        # MÂCHOIRE GRANDE OUVERTE (~42° = 0.73 rad) !
        set_rot(bones, "Jaw", rx=0.72 * amp + abs(tremor) * 0.5)
        set_wing_sym(
            bones,
            sh_x=0.36 * amp,
            sh_z=-0.28 * amp,
            el_x=0.22 * amp,
            wr_x=0.18 * amp,
            tip_x=0.15 * amp + tremor,
        )
        for k in range(1, 5):
            set_rot(bones, f"Tail{k}", rx=0.12 * amp, rz=0.16 * math.sin(t * math.pi * 4 - k * 0.6) * amp)

    # 7. FLY_AWAY : envol puissant vers le haut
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
# Assemblage complet + export GLB + rendu de contrôle
# ---------------------------------------------------------------------------

def build_dragon_scene(archetype: str = "western_drake") -> bpy.types.Object:
    """Reconstruit la scène Blender avec le dragon sculpté, riggé et animé."""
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

    # Skinning propre par région anatomique (zéro fuite de poids entre ailes, pattes et mâchoire)
    _skin_object(body_obj, arm_obj, bone_segs, spine_bones, falloff=0.38)
    _skin_object(belly_obj, arm_obj, bone_segs, spine_bones, falloff=0.34)
    _skin_object(spines_obj, arm_obj, bone_segs, spine_bones + ["Head"], falloff=0.28)
    _skin_object(fin_obj, arm_obj, bone_segs, ["Tail3", "Tail4"], falloff=0.35)

    _skin_object(head_objs["skull"], arm_obj, bone_segs, ["Head"], falloff=0.2)
    _skin_object(head_objs["eyes"], arm_obj, bone_segs, ["Head"], falloff=0.2)
    _skin_object(head_objs["horns"], arm_obj, bone_segs, ["Head"], falloff=0.2)
    _skin_object(head_objs["throat"], arm_obj, bone_segs, ["Head"], falloff=0.2)
    _skin_object(head_objs["jaw"], arm_obj, bone_segs, ["Jaw"], falloff=0.2)
    _skin_object(head_objs["mouth"], arm_obj, bone_segs, ["Jaw"], falloff=0.2)
    _skin_object(head_objs["jaw_teeth"], arm_obj, bone_segs, ["Jaw"], falloff=0.2)

    _skin_object(legs_obj, arm_obj, bone_segs, leg_bones + ["Pelvis", "Chest"], falloff=0.28)
    _skin_object(claws_obj, arm_obj, bone_segs, leg_bones, falloff=0.22)

    _skin_object(wing_arms_obj, arm_obj, bone_segs, wing_bones + ["Chest"], falloff=0.32)
    _skin_object(wing_claws_obj, arm_obj, bone_segs, ["WingWrist.L", "WingWrist.R"], falloff=0.20)
    _skin_object(wing_web_obj, arm_obj, bone_segs, wing_bones + ["Spine", "Pelvis", "Chest"], falloff=0.55)

    _build_animations(arm_obj, cfg)
    return arm_obj


def export_dragon_glb(archetype: str, out_path: str) -> Dict[str, object]:
    """Génère et exporte un archétype de dragon riggé/animé en .glb."""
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
        export_apply=False,
    )

    verts = sum(
        len(o.data.vertices)
        for o in bpy.data.objects
        if o.type == "MESH"
    )
    tris = sum(
        sum(len(p.vertices) - 2 for p in o.data.polygons)
        for o in bpy.data.objects
        if o.type == "MESH"
    )
    return {
        "archetype": archetype,
        "out": out_path,
        "bytes": os.path.getsize(out_path),
        "bones": len(arm_obj.data.bones),
        "animations": [t.name for t in arm_obj.animation_data.nla_tracks],
        "verts": verts,
        "tris": tris,
    }


def render_preview_png(archetype: str, out_png: str, res: int = 768) -> str:
    """Rend une vue 3/4 Cycles transparente rapide pour contrôle visuel immédiat."""
    build_dragon_scene(archetype)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = 24
    sc.cycles.use_denoising = False
    sc.render.resolution_x = res
    sc.render.resolution_y = res
    sc.render.film_transparent = True
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGBA"
    sc.view_settings.view_transform = "AgX"

    # Éclairage studio 3 points
    world = bpy.data.worlds.new("PreviewWorld")
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.06, 0.07, 0.09, 1.0)
        bg.inputs["Strength"].default_value = 0.65
    sc.world = world

    def add_light(name: str, loc: Vec3, energy: float, size: float, color: Tuple[float, float, float]) -> None:
        ld = bpy.data.lights.new(name, type="AREA")
        ld.energy = energy
        ld.size = size
        ld.color = color
        lo = bpy.data.objects.new(name, ld)
        bpy.context.collection.objects.link(lo)
        lo.location = loc
        direction = Vector((0, -0.3, 1.4)) - Vector(loc)
        lo.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()

    add_light("Key", (5.0, -7.5, 6.0), 1400, 4.0, (1.0, 0.94, 0.86))
    add_light("Fill", (-6.0, -4.5, 3.0), 500, 5.0, (0.72, 0.84, 1.0))
    add_light("Rim", (-2.0, 7.0, 5.0), 1200, 3.5, (0.85, 0.92, 1.0))

    cam_d = bpy.data.cameras.new("PreviewCam")
    cam_d.lens = 42
    cam_o = bpy.data.objects.new("PreviewCam", cam_d)
    bpy.context.collection.objects.link(cam_o)
    cam_o.location = (6.2, -9.2, 3.6)
    cam_o.rotation_euler = (Vector((0.2, 0.1, 1.55)) - cam_o.location).to_track_quat("-Z", "Y").to_euler()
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
    """Rend un portrait 3/4 transparent haute qualité aux couleurs exactes d'un dragon (Codex)."""
    from dataclasses import replace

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
        render_preview_png(temp_key, png_tmp, res=res)
        if not out_path.lower().endswith(".png"):
            from PIL import Image
            img = Image.open(png_tmp)
            # Recadre proprement autour du dragon avec 8 % de marge pour le Codex
            bbox = img.getbbox()
            if bbox:
                w, h = img.size
                bw = bbox[2] - bbox[0]
                bh = bbox[3] - bbox[1]
                side = int(max(bw, bh) * 1.14)
                cx = (bbox[0] + bbox[2]) // 2
                cy = (bbox[1] + bbox[3]) // 2
                crop = Image.new("RGBA", (side, side), (0, 0, 0, 0))
                crop.paste(img, (side // 2 - cx, side // 2 - cy))
                img = crop.resize((res, res), Image.Resampling.LANCZOS)
            img.save(out_path, "WEBP", quality=88, method=6)
            os.remove(png_tmp)
    finally:
        ARCHETYPES.pop(temp_key, None)
    return out_path


if __name__ == "__main__":
    import argparse
    import json

    ap = argparse.ArgumentParser(description="Génère et exporte les archétypes de dragons riggés en GLB.")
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
            png_path = os.path.join(args.preview_dir, f"{arch}_preview.png")
            render_preview_png(arch, png_path, res=640)
            info["preview"] = png_path
        results.append(info)
    print(json.dumps(results, indent=2))
