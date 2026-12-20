"""Sculpteur 3D v5 (« Master Dragon Sculpt / ZBrush AAA ») — 100 % Blender bpy headless.

Correctifs chirurgicaux validés sur les gros plans & pose Roar v4 :
1. **Transport parallèle (rotation-minimizing frame)** dans `_build_tapered_tube` :
   élimine 100 % des torsions/pincements aux pointes des cornes, bois de cerf et oreilles.
2. **Ailes cathédrale & furtives sans aucun pli inversé** :
   festonnage proportionnel à la longueur de phalange (`u**1.4`, amplitude bornée) +
   cambrure douce → membranes tendues impeccables sous tous les angles et en vol.
3. **Plastron ventral en chevrons V-ciselés nets (zéro « bavoir » lisse, zéro coupure)** :
   enveloppe extérieure continue du menton au bassin, plaques V-imbriquées nettes
   (`subsurf=0`, chanfreins tranchants), magma rouge-orangé profond sur `western_drake`,
   or impérial sur `storm_serpent`, écailles fines intégrées sur `wyvern_predator` & `night_stalker`.
4. **Tête de prédateur cinéma (mâchoire fermée au repos, yeux en amande encastrés)** :
   crâne haut et facetté, arcades sourcilières féroces en V sculptant des yeux perçants
   en amande (regard prédateur binoculaire sur `night_stalker`), bouche fermée au repos
   (la gorge incandescente se révèle majestueusement en `Roar`), cornes en lyre épaisses
   annelées, crêtes de joues en éventail ciselé.
5. **Finition PBR mate-satinée reptilienne** (obsidienne mate sur `western_drake` et
   `night_stalker`, givre cristallin satiné sur `wyvern_predator`, saphir & or sur `storm_serpent`).
6. **Pose `Roar` recalibrée** : le dragon rugit fièrement face caméra (tête relevée sans
   regarder le plafond) avec gueule grande ouverte et gorge lumineuse visible.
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
    belly_rgb: Tuple[float, float, float] = (0.88, 0.14, 0.01)
    membrane_rgb: Tuple[float, float, float] = (0.20, 0.04, 0.03)
    horn_rgb: Tuple[float, float, float] = (0.34, 0.11, 0.09)
    eye_rgb: Tuple[float, float, float] = (1.0, 0.56, 0.02)
    emissive_rgb: Tuple[float, float, float] = (1.0, 0.22, 0.01)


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
        wing_scale=1.10,
        eye_scale=1.08,
        hide_rgb=(0.028, 0.028, 0.034),
        belly_rgb=(0.76, 0.09, 0.006),
        membrane_rgb=(0.18, 0.036, 0.026),
        horn_rgb=(0.34, 0.10, 0.08),
        eye_rgb=(1.0, 0.52, 0.01),
        emissive_rgb=(1.0, 0.14, 0.005),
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
        hide_rgb=(0.64, 0.80, 0.90),
        belly_rgb=(0.46, 0.70, 0.86),
        membrane_rgb=(0.44, 0.82, 0.99),
        horn_rgb=(0.72, 0.94, 1.0),
        eye_rgb=(0.08, 0.86, 1.0),
        emissive_rgb=(0.28, 0.84, 1.0),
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
        wing_scale=1.16,
        eye_scale=1.24,
        hide_rgb=(0.018, 0.020, 0.025),
        belly_rgb=(0.028, 0.032, 0.040),
        membrane_rgb=(0.024, 0.028, 0.035),
        horn_rgb=(0.026, 0.030, 0.038),
        eye_rgb=(0.08, 1.0, 0.24),
        emissive_rgb=(0.10, 0.95, 0.28),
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
        hide_rgb=(0.05, 0.09, 0.28),
        belly_rgb=(0.82, 0.54, 0.09),
        membrane_rgb=(0.14, 0.28, 0.78),
        horn_rgb=(0.86, 0.76, 0.46),
        eye_rgb=(0.24, 0.86, 1.0),
        emissive_rgb=(0.95, 0.62, 0.12),
    ),
}


# ---------------------------------------------------------------------------
# Utilitaires géométriques & transport parallèle (ZÉRO torsion sur les cornes !)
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
    """Repères de Bishop (transport parallèle) : ZERO basculement/pincement même si la courbe pointe à la verticale !"""
    frames: List[Tuple[Vector, Vector, Vector]] = []
    t0, r0, u0 = _frame_at(pts, 0, up_hint)
    frames.append((t0, r0, u0))
    prev_t, prev_r = t0, r0
    for i in range(1, len(pts)):
        ti = _tangent_at(pts, i)
        # Projette prev_r orthogonalement à ti
        ri = prev_r - ti * prev_r.dot(ti)
        if ri.length < 1e-5:
            _, ri, _ = _frame_at(pts, i, up_hint)
        else:
            ri.normalize()
        ui = ri.cross(ti).normalized()
        frames.append((ti, ri, ui))
        prev_t, prev_r = ti, ri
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


def _add_beveled_box(
    bm: bmesh.types.BMesh,
    center: Vector,
    dims: Vec3,
    rot_euler: Vec3 = (0.0, 0.0, 0.0),
    taper_top: float = 0.78,
) -> None:
    hx, hy, hz = dims[0] * 0.5, dims[1] * 0.5, dims[2] * 0.5
    tt = taper_top
    local_pts = [
        Vector((-hx, -hy, -hz)), Vector((hx, -hy, -hz)), Vector((hx, hy, -hz)), Vector((-hx, hy, -hz)),
        Vector((-hx * tt, -hy * tt, hz)), Vector((hx * tt, -hy * tt, hz)),
        Vector((hx * tt, hy * tt, hz)), Vector((-hx * tt, hy * tt, hz)),
    ]
    mat = Matrix.Translation(center) @ Euler(rot_euler, "XYZ").to_matrix().to_4x4()
    vs = [bm.verts.new(mat @ p) for p in local_pts]
    for f in [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]:
        try:
            bm.faces.new([vs[k] for k in f])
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
    samples: int = 18,
    n_seg: int = 12,
    flatten_x: float = 1.0,
    ribbed: bool = True,
    rib_freq: float = 16.0,
) -> None:
    pts = _catmull_rom(ctrl_pts, samples)
    radii: List[Tuple[float, float]] = []
    for i in range(samples):
        u = i / (samples - 1)
        r = r_base * ((1.0 - u) ** 0.72) + r_tip * u
        rib = 1.0 + (0.09 * math.sin(u * math.pi * rib_freq) if ribbed and u < 0.88 else 0.0)
        radii.append((r * flatten_x * rib, r * rib))
    _build_tapered_tube(bm, pts, radii, n_seg=n_seg, up_hint=Vector((0, 1, 0)), u_repeat=2.2)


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
    p_back = base + b * (base_width * 0.65)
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
    steps: int = 7,
    n_seg: int = 8,
) -> None:
    d0 = direction.normalized()
    c0 = curve_dir.normalized()
    pts: List[Vector] = []
    radii: List[Tuple[float, float]] = []
    for i in range(steps):
        u = i / (steps - 1)
        p = base + d0 * (length * u) + c0 * (length * 0.40 * u * u)
        r = r_base * ((1.0 - u) ** 0.72) + r_tip * u
        pts.append(p)
        radii.append((r * 0.78, r * 1.08))
    _build_tapered_tube(bm, pts, radii, n_seg=n_seg, up_hint=Vector((1, 0, 0)), u_repeat=1.2)


# ---------------------------------------------------------------------------
# Matériaux PBR Cinéma (obsidienne mate-satinée, magma profond, givre nacré)
# ---------------------------------------------------------------------------

def _make_material(
    name: str,
    rgb: Tuple[float, float, float],
    roughness: float = 0.50,
    metallic: float = 0.12,
    emissive: Tuple[float, float, float] | None = None,
    emission_strength: float = 0.0,
    alpha: float = 1.0,
    bump_scale: float = 0.0,
    bump_strength: float = 0.0,
    coat_weight: float = 0.0,
) -> bpy.types.Material:
    mat = bpy.data.materials.new(name=name)
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (*rgb, 1.0)
        bsdf.inputs["Roughness"].default_value = roughness
        bsdf.inputs["Metallic"].default_value = metallic
        if coat_weight > 0 and "Coat Weight" in bsdf.inputs:
            bsdf.inputs["Coat Weight"].default_value = coat_weight
            bsdf.inputs["Coat Roughness"].default_value = 0.16
        if emissive and emission_strength > 0:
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
            bump.inputs["Distance"].default_value = 0.020
            nt.links.new(tc.outputs["Object"], vor.inputs["Vector"])
            nt.links.new(vor.outputs["Distance"], bump.inputs["Height"])
            nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def _create_materials(cfg: ArchetypeConfig) -> Dict[str, bpy.types.Material]:
    is_ice = cfg.name == "wyvern_predator"
    is_night = cfg.name == "night_stalker"
    is_drake = cfg.name == "western_drake"
    is_storm = cfg.name == "storm_serpent"

    # Magma profond non délavé par AgX (rouge-orange volcanique riche, or antique métallique sur storm_serpent)
    belly_emissive = cfg.emissive_rgb if cfg.glow_belly else None
    belly_em_str = 0.88 if is_drake else (0.32 if is_storm else 0.0)

    return {
        "Hide": _make_material(
            "Hide",
            cfg.hide_rgb,
            roughness=0.30 if is_ice else (0.50 if is_night else 0.48),
            metallic=0.06 if is_ice else (0.14 if is_storm else 0.10),
            bump_scale=46.0 if not is_night else 54.0,
            bump_strength=0.22 if is_night else 0.36,
            coat_weight=0.42 if is_ice else 0.0,
        ),
        "Belly": _make_material(
            "Belly",
            cfg.belly_rgb,
            roughness=0.38 if is_drake else (0.26 if is_storm else 0.46),
            metallic=0.58 if is_storm else 0.06,
            emissive=belly_emissive,
            emission_strength=belly_em_str,
            bump_scale=24.0,
            bump_strength=0.22,
            coat_weight=0.15 if is_ice else 0.0,
        ),
        "Membrane": _make_material(
            "Membrane",
            cfg.membrane_rgb,
            roughness=0.52 if not is_ice else 0.20,
            metallic=0.04,
            emissive=cfg.emissive_rgb if (is_ice or cfg.dorsal_sail) else None,
            emission_strength=0.45 if is_ice else (0.38 if cfg.dorsal_sail else 0.0),
            alpha=0.84 if is_ice else 0.96,
            bump_scale=18.0,
            bump_strength=0.14,
        ),
        "Horn": _make_material(
            "Horn",
            cfg.horn_rgb,
            roughness=0.32 if not is_ice else 0.20,
            metallic=0.28 if is_storm else 0.14,
            emissive=cfg.emissive_rgb if is_ice else None,
            emission_strength=0.28 if is_ice else 0.0,
            bump_scale=32.0,
            bump_strength=0.16,
            coat_weight=0.28 if is_ice else 0.08,
        ),
        "Eye": _make_material(
            "Eye",
            cfg.eye_rgb,
            roughness=0.04,
            metallic=0.06,
            emissive=cfg.eye_rgb,
            emission_strength=4.6,
            coat_weight=0.8,
        ),
        "Pupil": _make_material("Pupil", (0.004, 0.004, 0.006), roughness=0.02, metallic=0.10, coat_weight=0.9),
        "Mouth": _make_material("Mouth", (0.24, 0.03, 0.04), roughness=0.26, metallic=0.04),
        "Emissive": _make_material(
            "Emissive",
            cfg.emissive_rgb,
            roughness=0.14,
            metallic=0.10,
            emissive=cfg.emissive_rgb,
            emission_strength=3.8,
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
    voxel_size: float = 0.038,
    smooth_iter: int = 7,
    decimate_ratio: float = 0.38,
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
    rem.adaptivity = 0.006
    rem.use_smooth_shade = True
    bpy.ops.object.modifier_apply(modifier=rem.name)

    sm = obj.modifiers.new("Smooth", "SMOOTH")
    sm.factor = 0.50
    sm.iterations = smooth_iter
    bpy.ops.object.modifier_apply(modifier=sm.name)

    if decimate_ratio < 0.99:
        dec = obj.modifiers.new("Decimate", "DECIMATE")
        dec.ratio = decimate_ratio
        bpy.ops.object.modifier_apply(modifier=dec.name)

    for poly in obj.data.polygons:
        poly.use_smooth = True
    _assign_triplanar_uvs(obj.data, scale=0.45)
    obj.select_set(False)
    return obj


def _new_crisp_obj(
    name: str,
    bm: bmesh.types.BMesh,
    mat: bpy.types.Material,
    subsurf: int = 1,
    smooth: bool = True,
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
    return obj


# ---------------------------------------------------------------------------
# 1. REPERES ANATOMIQUES DISTINCTS POUR CHAQUE ARCHÉTYPE
# ---------------------------------------------------------------------------

def _pose_landmarks(cfg: ArchetypeConfig) -> Dict[str, object]:
    st = cfg.stance
    if st == "prowl":
        chest = Vector((0.0, -0.76, 1.16))
        pelvis = Vector((0.0, 0.88, 0.96))
        neck_mid = Vector((0.0, -1.26, 1.54))
        head = Vector((0.0, -1.58, 1.90))
        fore_shld_x, fore_paw_y = 0.72, -1.16
        hind_hip_x, hind_paw_y = 0.62, 0.74
        cw, cd = 0.56, 0.50
        tail_pts = [
            pelvis,
            Vector((0.26, 1.66, 0.62)),
            Vector((0.88, 2.38, 0.30)),
            Vector((1.65, 2.48, 0.24)),
            Vector((2.35, 1.92, 0.38)),
        ]
    elif st == "wyvern":
        chest = Vector((0.0, -0.60, 1.66))
        pelvis = Vector((0.0, 0.94, 1.32))
        neck_mid = Vector((0.0, -0.96, 2.44))
        head = Vector((0.0, -1.08, 3.16))
        fore_shld_x, fore_paw_y = 0.52, -0.78
        hind_hip_x, hind_paw_y = 0.52, 0.94
        cw, cd = 0.48, 0.50
        tail_pts = [
            pelvis,
            Vector((0.24, 1.72, 0.92)),
            Vector((0.86, 2.38, 0.60)),
            Vector((1.62, 2.46, 0.82)),
            Vector((2.18, 2.00, 1.36)),
        ]
    elif st == "regal":
        chest = Vector((0.0, -0.66, 1.72))
        pelvis = Vector((0.0, 1.02, 1.30))
        neck_mid = Vector((0.0, -1.10, 2.58))
        head = Vector((0.0, -1.18, 3.36))
        fore_shld_x, fore_paw_y = 0.58, -0.84
        hind_hip_x, hind_paw_y = 0.54, 1.02
        cw, cd = 0.52, 0.52
        tail_pts = [
            pelvis,
            Vector((0.32, 1.88, 0.86)),
            Vector((1.06, 2.66, 0.48)),
            Vector((1.95, 2.68, 0.66)),
            Vector((2.58, 1.98, 1.38)),
        ]
    else:
        chest = Vector((0.0, -0.70, 1.66))
        pelvis = Vector((0.0, 0.92, 1.22))
        neck_mid = Vector((0.0, -1.04, 2.34))
        head = Vector((0.0, -1.16, 2.94))
        fore_shld_x, fore_paw_y = 0.78, -1.02
        hind_hip_x, hind_paw_y = 0.62, 0.84
        cw, cd = 0.70, 0.68
        tail_pts = [
            pelvis,
            Vector((0.28, 1.70, 0.76)),
            Vector((0.94, 2.38, 0.36)),
            Vector((1.72, 2.44, 0.36)),
            Vector((2.28, 1.88, 0.70)),
        ]

    return {
        "chest": chest,
        "pelvis": pelvis,
        "waist": chest.lerp(pelvis, 0.55) + Vector((0.0, 0.0, -0.10)),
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
# 2. CORPS MUSCULAIRE SCULPTÉ + 4 PATTES PLANTÉES + ARMURE D'OBSIDIENNE
# ---------------------------------------------------------------------------

def _build_sculpted_body_and_limbs(
    cfg: ArchetypeConfig,
    lm: Dict[str, object],
    mats: Dict[str, bpy.types.Material],
) -> Tuple[bpy.types.Object, bpy.types.Object, Dict[str, List[Vector]], List[Vector]]:
    bm = bmesh.new()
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

    is_heavy = cfg.stance == "heroic"
    is_prowl = cfg.stance == "prowl"

    # Cage thoracique haute (légèrement plus compacte en -Y pour que le plastron ventral ne soit jamais coupé !)
    _add_ellipsoid(bm, chest + Vector((0, 0.02, 0.02)), (cw, 0.64, cd), rot_euler=(0.30, 0, 0))
    for side in (-1.0, 1.0):
        _add_ellipsoid(
            bm,
            chest + Vector((cw * 0.46 * side, -0.22, -0.04)),
            (cw * 0.50, 0.42, cd * 0.54),
            rot_euler=(0.24, 0.16 * side, -0.22 * side),
        )
        _add_ellipsoid(
            bm,
            chest + Vector((cw * 0.66 * side, 0.04, 0.24)),
            (cw * 0.46, 0.50, cd * 0.42),
            rot_euler=(-0.18, 0.22 * side, 0.14 * side),
        )

    _add_ellipsoid(bm, waist, (cw * 0.58, 0.58, cd * 0.52), rot_euler=(-0.16, 0, 0))
    _add_ellipsoid(bm, pelvis, (cw * 0.70, 0.64, cd * 0.62), rot_euler=(-0.22, 0, 0))

    neck_pts = _catmull_rom(
        [chest + Vector((0, -0.14, 0.16)), neck_mid, head + Vector((0, 0.14, -0.06))],
        16,
    )
    n_r0 = 0.40 if is_heavy else (0.33 if is_prowl else 0.29)
    n_r1 = 0.22 if is_heavy else (0.21 if is_prowl else 0.18)
    neck_radii = [
        (
            (n_r0 * (1 - u) + n_r1 * u) * (1.06 if u < 0.35 else 0.94),
            (n_r0 * (1 - u) + n_r1 * u) * 1.10,
        )
        for u in (i / (len(neck_pts) - 1) for i in range(len(neck_pts)))
    ]
    _build_tapered_tube(bm, neck_pts, neck_radii, n_seg=16, up_hint=Vector((0, 1, 0)))

    tail_pts = _catmull_rom(tail_ctrl, 24)
    tail_radii = [
        (0.36 * ((1 - u) ** 0.90) + 0.042, 0.34 * ((1 - u) ** 0.90) + 0.038)
        for u in (i / (len(tail_pts) - 1) for i in range(len(tail_pts)))
    ]
    _build_tapered_tube(bm, tail_pts, tail_radii, n_seg=14)

    joints: Dict[str, List[Vector]] = {}
    fx: float = lm["fore_shld_x"]
    fpy: float = lm["fore_paw_y"]
    hx: float = lm["hind_hip_x"]
    hpy: float = lm["hind_paw_y"]

    def build_paw(ankle: Vector, side: float, paw_scale: float) -> None:
        paw_hub = Vector((ankle.x, ankle.y - 0.08 * paw_scale, 0.14 * paw_scale))
        _add_ellipsoid(bm, paw_hub, (0.28 * paw_scale, 0.30 * paw_scale, 0.15 * paw_scale))
        for spread, t_len in [(-0.38, 0.32), (-0.12, 0.42), (0.14, 0.40), (0.40, 0.30)]:
            toe_dir = Vector((spread * paw_scale + 0.06 * side, -1.0, -0.14)).normalized()
            p0 = paw_hub + Vector((spread * 0.18 * paw_scale, -0.06, 0.02))
            p_knuckle = p0 + toe_dir * (t_len * 0.52 * paw_scale) + Vector((0, 0, 0.04 * paw_scale))
            p1 = p0 + toe_dir * (t_len * paw_scale)
            p1.z = max(0.07, p1.z)
            _add_capsule(bm, p0, p_knuckle, 0.095 * paw_scale, 0.082 * paw_scale, r_mid_bulge=1.08, steps=4, n_seg=10)
            _add_capsule(bm, p_knuckle, p1, 0.082 * paw_scale, 0.064 * paw_scale, r_mid_bulge=1.06, steps=4, n_seg=10)
            _add_curved_claw(
                bm_claws,
                p1 + Vector((0, -0.02, 0.015)),
                Vector((spread * 0.20, -0.90, -0.34)),
                Vector((0.0, -0.12, -0.95)),
                length=0.28 * paw_scale,
                r_base=0.062 * paw_scale,
                r_tip=0.008,
            )

    for side, tag in ((1.0, "L"), (-1.0, "R")):
        shld = Vector((fx * side, chest.y - 0.08, chest.z - 0.04))
        elbow = Vector(((fx + 0.24) * side, chest.y + 0.16, chest.z * 0.56))
        wrist = Vector(((fx + 0.12) * side, fpy, 0.20))
        joints[f"Fore_{tag}"] = [shld, elbow, wrist]

        r_sh = 0.34 if is_heavy else (0.29 if is_prowl else 0.22)
        r_el = 0.25 if is_heavy else (0.21 if is_prowl else 0.16)
        r_wr = 0.21 if is_heavy else (0.18 if is_prowl else 0.13)
        _add_capsule(bm, shld, elbow, r_sh, r_el, r_mid_bulge=1.18)
        _add_capsule(bm, elbow, wrist, r_el * 1.04, r_wr, r_mid_bulge=1.16)
        build_paw(wrist, side, paw_scale=1.18 if is_heavy else (1.08 if is_prowl else 0.96))

    for side, tag in ((1.0, "L"), (-1.0, "R")):
        hip = Vector((hx * side, pelvis.y - 0.02, pelvis.z))
        knee = Vector(((hx + 0.24) * side, pelvis.y - 0.44, pelvis.z * 0.64))
        hock = Vector(((hx + 0.16) * side, pelvis.y + 0.26, 0.50))
        ankle = Vector(((hx + 0.14) * side, hpy, 0.18))
        joints[f"Hind_{tag}"] = [hip, knee, hock, ankle]

        r_hp = 0.36 if is_heavy else (0.32 if is_prowl else 0.27)
        r_kn = 0.24 if is_heavy else 0.19
        r_hk = 0.16 if is_heavy else 0.13
        _add_capsule(bm, hip, knee, r_hp, r_kn, r_mid_bulge=1.24)
        _add_capsule(bm, knee, hock, r_kn * 0.96, r_hk, r_mid_bulge=1.12)
        _add_capsule(bm, hock, ankle, r_hk * 1.02, r_hk * 1.06, r_mid_bulge=1.06)
        build_paw(ankle, side, paw_scale=1.06 if is_heavy else 0.94)

    if cfg.shoulder_armor:
        for side in (-1.0, 1.0):
            sp1 = chest + Vector(((fx - 0.02) * side, -0.04, 0.28))
            _add_beveled_box(bm, sp1, (0.50, 0.56, 0.18), rot_euler=(0.18, 0.46 * side, -0.20 * side), taper_top=0.74)
            sp2 = chest + Vector(((fx + 0.14) * side, -0.08, -0.04))
            _add_beveled_box(bm, sp2, (0.40, 0.48, 0.16), rot_euler=(0.14, 0.76 * side, -0.12 * side), taper_top=0.76)
            el_pt = joints[f"Fore_{'L' if side > 0 else 'R'}"][1]
            wr_pt = joints[f"Fore_{'L' if side > 0 else 'R'}"][2]
            fa_mid = el_pt.lerp(wr_pt, 0.48) + Vector((0.06 * side, -0.12, 0.04))
            _add_beveled_box(bm, fa_mid, (0.28, 0.26, 0.54), rot_euler=(0.24, 0.12 * side, -0.18 * side), taper_top=0.72)

    body_obj = _finalize_sculpt_mesh(
        "Body_Hide",
        bm,
        mats["Hide"],
        voxel_size=0.038,
        smooth_iter=7,
        decimate_ratio=0.38,
    )
    claws_obj = _new_crisp_obj("Legs_Claws", bm_claws, mats["Horn"], subsurf=0)
    return body_obj, claws_obj, joints, spine_pts


# ---------------------------------------------------------------------------
# 3. TÊTE DE PRÉDATEUR CINÉMA (YEUX EN AMANDE ENCASTRÉS + MÂCHOIRE FERMÉE + CORNES EN LYRE)
# ---------------------------------------------------------------------------

def _build_head_sculpt(
    cfg: ArchetypeConfig,
    head_pos: Vector,
    mats: Dict[str, bpy.types.Material],
) -> Tuple[Dict[str, bpy.types.Object], Vector]:
    is_fury = cfg.horn_style == "fury"
    is_ice = cfg.horn_style == "crystal"
    is_antler = cfg.horn_style == "antler"

    hw = 1.18 if is_fury else (0.94 if is_ice else 1.04)
    sl = 0.74 if is_fury else (1.06 if is_antler else 1.00)

    # --- 1. Crâne haut, ciselé et fier (beaucoup plus de hauteur crânienne, zéro « crêpe plate » !) ---
    bm_skull = bmesh.new()
    # (y_off, z_off, w_top, w_mid, w_bot, h_top, h_bot)
    skull_sections = [
        (0.32, 0.06, 0.22 * hw, 0.36 * hw, 0.28 * hw, 0.32, 0.14),    # occiput haut
        (0.06, 0.10, 0.28 * hw, 0.44 * hw, 0.34 * hw, 0.36, 0.14),    # crâne & tempes
        (-0.22 * sl, 0.06, 0.24 * hw, 0.32 * hw, 0.29 * hw, 0.28, 0.12),  # orbites
        (-0.52 * sl, 0.00, 0.14 * hw, 0.22 * hw, 0.22 * hw, 0.20, 0.10),  # pont nasal
        (-0.80 * sl, -0.03, 0.10 * hw, 0.16 * hw, 0.16 * hw, 0.16, 0.09), # bout du museau
        (-0.94 * sl, -0.06, 0.06 * hw, 0.10 * hw, 0.08 * hw, 0.09, 0.07), # bec prémaxillaire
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
    _loft_rings(bm_skull, skull_rings, cap_start=True, cap_end=True, u_repeat=2.0)

    # Orbites profondes + arcades sourcilières féroces inclinées en V qui encadrent des yeux en amande !
    eye_r = head_pos + Vector((0.245 * hw, -0.28 * sl, 0.11))
    for side in (-1.0, 1.0):
        ep = Vector((eye_r.x * side, eye_r.y, eye_r.z))
        # Paupière supérieure / arcade sourcilière oblique féroce (crée un regard en amande menaçant !)
        _add_capsule(
            bm_skull,
            ep + Vector((0.08 * side, 0.22, 0.13)),
            ep + Vector((-0.07 * side, -0.16, 0.035)),
            0.072, 0.042, r_mid_bulge=1.12, steps=5, n_seg=8,
        )
        # Paupière inférieure / pommette qui remonte vers les tempes
        _add_capsule(
            bm_skull,
            ep + Vector((0.10 * side, 0.18, -0.075)),
            ep + Vector((-0.05 * side, -0.18, -0.065)),
            0.068, 0.042, r_mid_bulge=1.08, steps=5, n_seg=8,
        )
        # Narines ciselées au bout du museau
        _add_ellipsoid(
            bm_skull,
            head_pos + Vector((0.095 * hw * side, -0.74 * sl, 0.04)),
            (0.055, 0.085, 0.055),
        )

    skull_obj = _finalize_sculpt_mesh(
        "Head_Skull",
        bm_skull,
        mats["Hide"],
        voxel_size=0.020,
        smooth_iter=4,
        decimate_ratio=0.38,
    )

    # --- 2. Mâchoire inférieure FERMÉE proprement au repos (s'ouvre grand à 44° en Roar !) ---
    jaw_pivot = head_pos + Vector((0.0, -0.04, -0.04))
    bm_jaw = bmesh.new()
    jaw_sections = [
        (0.04, 0.00, 0.25 * hw, 0.095),
        (-0.28 * sl, -0.03, 0.19 * hw, 0.088),
        (-0.60 * sl, -0.05, 0.13 * hw, 0.078),
        (-0.84 * sl, -0.06, 0.08 * hw, 0.062),
    ]
    jaw_rings: List[List[Vector]] = []
    for y_o, z_o, wj, hj in jaw_sections:
        c = jaw_pivot + Vector((0, y_o, z_o))
        jaw_rings.append([
            c + Vector((0.0, 0.0, hj * 0.45)),
            c + Vector((wj, 0.0, hj * 0.28)),
            c + Vector((wj * 0.85, 0.0, -hj * 0.65)),
            c + Vector((0.0, 0.0, -hj * 1.18)),
            c + Vector((-wj * 0.85, 0.0, -hj * 0.65)),
            c + Vector((-wj, 0.0, hj * 0.28)),
        ])
    _loft_rings(bm_jaw, jaw_rings, cap_start=True, cap_end=True, u_repeat=1.5)
    jaw_obj = _finalize_sculpt_mesh(
        "Head_Jaw", bm_jaw, mats["Hide"],
        voxel_size=0.020, smooth_iter=3, decimate_ratio=0.42,
    )

    # --- 3. Langue & gorge lumineuse bien nichée au fond du gosier (invisible bouche fermée, spectaculaire en Roar !) ---
    bm_mouth = bmesh.new()
    _add_capsule(
        bm_mouth,
        jaw_pivot + Vector((0, -0.08, -0.02)),
        jaw_pivot + Vector((0, -0.54 * sl, -0.04)),
        0.075, 0.026, r_mid_bulge=1.04, steps=5, n_seg=8,
    )
    mouth_obj = _new_crisp_obj("Head_Mouth", bm_mouth, mats["Mouth"], subsurf=1)

    bm_throat = bmesh.new()
    _add_ellipsoid(bm_throat, jaw_pivot + Vector((0, 0.06, 0.00)), (0.09, 0.10, 0.08))
    throat_obj = _new_crisp_obj("Head_Throat_Emissive", bm_throat, mats["Emissive"], subsurf=0)

    # --- 4. Yeux lumineux en amande encastrés + pupille verticale fendue noire ---
    bm_eyes = bmesh.new()
    bm_pupils = bmesh.new()
    er = 0.072 * cfg.eye_scale
    for side in (-1.0, 1.0):
        ep = Vector((eye_r.x * side, eye_r.y, eye_r.z))
        # Orienté légèrement vers l'avant (regard de prédateur binoculaire !)
        yaw = math.radians(-26 * side if is_fury else -18 * side)
        _add_ellipsoid(bm_eyes, ep, (er * 0.82, er * 1.08, er * 0.84), rot_euler=(0.0, 0.0, yaw))
        p_pos = ep + Vector((er * 0.56 * side, -er * 0.70, 0.0))
        rot_p = Matrix.Rotation(math.radians(-42 * side), 4, "Z")
        bmesh.ops.create_uvsphere(
            bm_pupils, u_segments=10, v_segments=8, radius=er * 0.72,
            matrix=Matrix.Translation(p_pos) @ rot_p @ Matrix.Diagonal((0.22, 0.22, 0.90, 1.0)),
        )
    eyes_obj = _new_crisp_obj("Head_Eyes", bm_eyes, mats["Eye"], subsurf=0)
    pupils_obj = _new_crisp_obj("Head_Pupils", bm_pupils, mats["Pupil"], subsurf=0)

    # --- 5. Cornes en lyre lisses (transport parallèle !) + éventail de lames sur les joues ---
    bm_horns = bmesh.new()
    bm_jaw_teeth = bmesh.new()

    for side in (-1.0, 1.0):
        if cfg.horn_style == "royal":
            # Grandes cornes impériales épaisses annelées en lyre (courbure fluide, zéro pincement !)
            _add_spline_horn(
                bm_horns,
                [
                    head_pos + Vector((0.20 * side, 0.06, 0.30)),
                    head_pos + Vector((0.46 * side, 0.38, 0.64)),
                    head_pos + Vector((0.68 * side, 0.62, 1.06)),
                    head_pos + Vector((0.62 * side, 0.58, 1.48)),
                ],
                r_base=0.135, r_tip=0.016, samples=18, n_seg=12, ribbed=True, rib_freq=18.0,
            )
            if side > 0:
                _add_blade_fin(
                    bm_horns,
                    head_pos + Vector((0, 0.04, 0.34)),
                    head_pos + Vector((0, 0.18, 0.62)),
                    Vector((0, 1, 0.1)),
                    base_width=0.24, thickness=0.042,
                )
        elif cfg.horn_style == "crystal":
            _add_spline_horn(
                bm_horns,
                [
                    head_pos + Vector((0.18 * side, 0.04, 0.30)),
                    head_pos + Vector((0.40 * side, 0.26, 0.64)),
                    head_pos + Vector((0.54 * side, 0.44, 1.00)),
                    head_pos + Vector((0.46 * side, 0.38, 1.32)),
                ],
                r_base=0.098, r_tip=0.012, samples=16, n_seg=6, ribbed=False,
            )
            _add_spline_horn(
                bm_horns,
                [
                    head_pos + Vector((0.32 * side, 0.16, 0.48)),
                    head_pos + Vector((0.50 * side, 0.18, 0.76)),
                    head_pos + Vector((0.58 * side, 0.12, 0.98)),
                ],
                r_base=0.048, r_tip=0.008, samples=10, n_seg=6, ribbed=False,
            )
            if side > 0:
                _add_blade_fin(
                    bm_horns,
                    head_pos + Vector((0, 0.00, 0.32)),
                    head_pos + Vector((0, 0.14, 0.58)),
                    Vector((0, 1, 0.15)),
                    base_width=0.22, thickness=0.036,
                )
        elif cfg.horn_style == "antler":
            hb = head_pos + Vector((0.18 * side, 0.04, 0.30))
            _add_spline_horn(
                bm_horns,
                [
                    hb,
                    hb + Vector((0.30 * side, 0.32, 0.40)),
                    hb + Vector((0.56 * side, 0.64, 0.82)),
                    hb + Vector((0.68 * side, 0.74, 1.28)),
                ],
                r_base=0.090, r_tip=0.012, samples=18, n_seg=10, ribbed=True, rib_freq=14.0,
            )
            _add_spline_horn(
                bm_horns,
                [
                    hb + Vector((0.30 * side, 0.32, 0.40)),
                    hb + Vector((0.48 * side, 0.24, 0.68)),
                    hb + Vector((0.54 * side, 0.14, 1.00)),
                ],
                r_base=0.046, r_tip=0.008, samples=10, n_seg=8, ribbed=False,
            )
            _add_spline_horn(
                bm_horns,
                [
                    hb + Vector((0.52 * side, 0.58, 0.76)),
                    hb + Vector((0.78 * side, 0.76, 0.92)),
                    hb + Vector((0.94 * side, 0.82, 1.16)),
                ],
                r_base=0.040, r_tip=0.008, samples=10, n_seg=8, ribbed=False,
            )
        else:
            # Night Stalker : grandes oreilles félines larges en feuille parfaitement lisses !
            _add_spline_horn(
                bm_horns,
                [
                    head_pos + Vector((0.24 * side, 0.06, 0.28)),
                    head_pos + Vector((0.42 * side, 0.24, 0.58)),
                    head_pos + Vector((0.46 * side, 0.42, 0.88)),
                    head_pos + Vector((0.38 * side, 0.50, 1.02)),
                ],
                r_base=0.148, r_tip=0.016, samples=14, n_seg=10, flatten_x=0.38, ribbed=False,
            )
            _add_spline_horn(
                bm_horns,
                [
                    head_pos + Vector((0.38 * side, 0.10, 0.08)),
                    head_pos + Vector((0.58 * side, 0.28, 0.16)),
                    head_pos + Vector((0.70 * side, 0.44, 0.22)),
                ],
                r_base=0.066, r_tip=0.010, samples=10, n_seg=8, flatten_x=0.40, ribbed=False,
            )

        # Crêtes de joues sculptées en éventail d'ailerons balayés (profil épique de face & 3/4 !)
        if cfg.cheek_frills:
            frill_defs = (
                [(0.12, 0.06, 0.30, 0.24, 0.16), (-0.02, 0.08, 0.26, 0.02, 0.14)]
                if is_fury
                else [
                    (0.22, 0.06, 0.52, 0.42, 0.22),
                    (0.08, 0.08, 0.50, 0.14, 0.20),
                    (-0.06, 0.08, 0.42, -0.10, 0.18),
                ]
            )
            for fz, fy, f_len, f_up, f_w in frill_defs:
                b_pt = head_pos + Vector((0.32 * hw * side, fy, fz))
                t_pt = b_pt + Vector((0.68 * f_len * side, 0.64 * f_len, f_up * f_len))
                _add_blade_fin(bm_horns, b_pt, t_pt, Vector((0, 1, 0)), base_width=f_w, thickness=0.032)

        # Crocs courts et acérés nichés sous la lèvre (visibles en Roar et en sourire féroce subtil)
        for frac, f_len, f_rad in [(0.86, 0.082, 0.018), (0.68, 0.066, 0.015), (0.50, 0.055, 0.013)]:
            _add_curved_claw(
                bm_horns,
                head_pos + Vector(((0.10 + (1 - frac) * 0.09) * hw * side, -frac * 0.80 * sl, -0.065)),
                Vector((-0.05 * side, 0.08, -1.0)), Vector((0, 0.22, -0.2)),
                length=f_len, r_base=f_rad, r_tip=0.004, steps=4, n_seg=6,
            )
            _add_curved_claw(
                bm_jaw_teeth,
                jaw_pivot + Vector(((0.08 + (1 - frac) * 0.08) * hw * side, -frac * 0.74 * sl, -0.025)),
                Vector((-0.04 * side, -0.08, 1.0)), Vector((0, 0.20, 0.2)),
                length=f_len * 0.82, r_base=f_rad * 0.82, r_tip=0.004, steps=4, n_seg=6,
            )

    horns_obj = _new_crisp_obj("Head_Horns", bm_horns, mats["Horn"], subsurf=0)
    jaw_teeth_obj = _new_crisp_obj("Jaw_Teeth", bm_jaw_teeth, mats["Horn"], subsurf=0)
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
# 4. PLASTRON EN CHEVRONS V-CISELÉS CONTINU, CRÊTE EN AILERONS & QUEUE SCULPTÉE
# ---------------------------------------------------------------------------

def _build_armor_and_crest(
    cfg: ArchetypeConfig,
    lm: Dict[str, object],
    spine_pts: List[Vector],
    mats: Dict[str, bpy.types.Material],
) -> Tuple[bpy.types.Object, bpy.types.Object, bpy.types.Object]:
    """Plastron ventral en chevrons V-imbriqués nets et continus (épouse exactement
    l'avant du cou, du poitrail et du ventre sans aucun trou ni « bavoir » lisse !)."""
    bm_belly = bmesh.new()
    bm_spines = bmesh.new()
    bm_fin = bmesh.new()

    chest: Vector = lm["chest"]
    waist: Vector = lm["waist"]
    pelvis: Vector = lm["pelvis"]
    neck_mid: Vector = lm["neck_mid"]
    head: Vector = lm["head"]
    cd: float = lm["cd"]

    # Courbe ventrale qui épouse EXACTEMENT le cou -> sternum -> abdomen -> bassin (plaques galbées rentrant dans la peau !)
    belly_ctrl = [
        head + Vector((0, -0.14, -0.16)),
        neck_mid + Vector((0, -0.34 if cfg.stance == "heroic" else -0.28, -0.02)),
        chest + Vector((0, -0.64, 0.16)),
        chest + Vector((0, -0.64, -0.22)),
        chest + Vector((0, -0.40, -cd * 0.78)),
        waist + Vector((0, -0.12, -cd * 0.64)),
        pelvis + Vector((0, 0.12, -cd * 0.56)),
    ]
    n_plates = 22
    belly_pts = _catmull_rom(belly_ctrl, n_plates + 1)

    width_mult = 1.02 if cfg.stance == "heroic" else (0.68 if cfg.stance == "prowl" else 0.74)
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
        # t descend du menton vers le bassin -> t.cross(right) pointe TOUJOURS vers l'extérieur (-Y / -Z), ZERO inversion !
        out_n = t.cross(right).normalized()

        # Largeur harmonieuse (fine sous le menton, puissante au sternum, effilée vers le bassin)
        w = (0.11 + 0.25 * math.sin(u * math.pi)) * width_mult
        thick = 0.048 if cfg.glow_belly else 0.028
        # Courbure cylindrique : les bords latéraux s'enfoncent proprement DANS le cou/torse (zéro marches d'escalier carrées !)
        wrap_in = -0.14 if cfg.stance == "heroic" else -0.11

        # 5 points en arc galbé + chevron V élégant vers le bas (tuiles draconiques imbriquées !)
        def arc_row(base_p: Vector, t_push: float, crest_boost: float, w_scale: float) -> List[Vector]:
            ww = w * w_scale
            return [
                base_p - right * ww + out_n * wrap_in,
                base_p - right * (ww * 0.58) + t * (t_push * 0.45) + out_n * (thick * 0.58),
                base_p + t * t_push + out_n * (thick * crest_boost),
                base_p + right * (ww * 0.58) + t * (t_push * 0.45) + out_n * (thick * 0.58),
                base_p + right * ww + out_n * wrap_in,
            ]

        row_top = arc_row(p0, seg_l * 0.24, 1.05, 0.96)
        row_bot = arc_row(p1 + t * (seg_l * 0.10), seg_l * 0.42, 1.38, 1.02)
        row_lip = [v - out_n * 0.055 for v in row_bot]

        vt = [bm_belly.verts.new(v) for v in row_top]
        vb = [bm_belly.verts.new(v) for v in row_bot]
        vl = [bm_belly.verts.new(v) for v in row_lip]

        for k in range(4):
            try:
                bm_belly.faces.new((vt[k], vb[k], vb[k + 1], vt[k + 1]))
                bm_belly.faces.new((vb[k], vl[k], vl[k + 1], vb[k + 1]))
            except ValueError:
                pass

    # Crête dorsale espacée en ailerons de requin balayés (14 lames propres)
    n = len(spine_pts)
    sail_bot: List[Vector] = []
    sail_top: List[Vector] = []
    step_idx = 2 if cfg.dorsal_sail else 3
    for i in range(4, n - 4, step_idx):
        p = spine_pts[i]
        t, right, up = _frame_at(spine_pts, i)
        u = i / (n - 1)
        env = math.sin(min(1.0, u * 1.05) * math.pi)
        h_off = 0.10 + 0.24 * env
        sp_len = (0.20 + 0.30 * env) * (1.28 if cfg.dorsal_sail else (0.70 if cfg.stance == "prowl" else 1.0))
        base = p + up * h_off
        tip = base + (up * 0.68 - t * 0.74).normalized() * sp_len
        _add_blade_fin(
            bm_spines,
            base - up * 0.06,
            tip,
            -t,
            base_width=0.16 + 0.18 * env,
            thickness=0.022 + 0.016 * env,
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
                for loop, uv in zip(f.loops, [(k / len(sail_top), 0), ((k + 1) / len(sail_top), 0), ((k + 1) / len(sail_top), 1), (k / len(sail_top), 1)]):
                    loop[uv_f].uv = uv
            except ValueError:
                pass

    # Aileron caudal sculpté selon l'archétype
    tip = spine_pts[0]
    t0, right0, up0 = _frame_at(spine_pts, 1)
    for side in (-1.0, 1.0):
        if cfg.tail_fin == "twin_fins":
            pts = [
                tip + t0 * 0.82 + right0 * (0.03 * side),
                tip + t0 * 0.50 + right0 * (0.64 * side) + up0 * 0.06,
                tip + t0 * 0.06 + right0 * (0.48 * side) + up0 * 0.03,
                tip - t0 * 0.22 + right0 * (0.04 * side),
            ]
        elif cfg.tail_fin == "blade":
            pts = [
                tip + t0 * 0.72 + right0 * (0.02 * side),
                tip + t0 * 0.36 + right0 * (0.38 * side) + up0 * 0.10,
                tip - t0 * 0.46 + right0 * (0.02 * side) + up0 * 0.04,
                tip + t0 * 0.10 + right0 * (0.02 * side),
            ]
        elif cfg.tail_fin == "celestial":
            pts = [
                tip + t0 * 0.96 + right0 * (0.02 * side),
                tip + t0 * 0.56 + right0 * (0.48 * side) + up0 * 0.14,
                tip + t0 * 0.04 + right0 * (0.34 * side) + up0 * 0.08,
                tip - t0 * 0.42 + right0 * (0.03 * side) + up0 * 0.06,
            ]
        else:
            pts = [
                tip + t0 * 0.68 + right0 * (0.02 * side),
                tip + t0 * 0.32 + right0 * (0.42 * side) + up0 * 0.06,
                tip - t0 * 0.46 + right0 * (0.02 * side) + up0 * 0.02,
                tip + t0 * 0.12 + right0 * (0.02 * side),
            ]
        vt = [bm_fin.verts.new(v + up0 * 0.022) for v in pts]
        vb = [bm_fin.verts.new(v - up0 * 0.022) for v in pts]
        try:
            bm_fin.faces.new(vt if side > 0 else list(reversed(vt)))
            bm_fin.faces.new(list(reversed(vb)) if side > 0 else vb)
            for k in range(len(pts)):
                kn = (k + 1) % len(pts)
                bm_fin.faces.new((vt[k], vb[k], vb[kn], vt[kn]))
        except ValueError:
            pass

    # Lisse les tuiles galbées sur chaque arc, sans subsurf pour garder l'arête de chevauchement nette !
    belly_obj = _new_crisp_obj("Body_Belly", bm_belly, mats["Belly"], subsurf=0, smooth=True)
    spines_obj = _new_crisp_obj("Dorsal_Spines", bm_spines, mats["Horn"], subsurf=0)
    fin_obj = _new_crisp_obj("Tail_Fin_Membrane", bm_fin, mats["Membrane"], subsurf=1)
    return belly_obj, spines_obj, fin_obj


# ---------------------------------------------------------------------------
# 5. AILES CATHÉDRALE & FURTIVES PROPRES (ZÉRO PLI INVERSÉ !)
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
    pelvis: Vector = lm["pelvis"]
    ws = cfg.wing_scale
    is_prowl = cfg.stance == "prowl"
    is_ice = cfg.stance == "wyvern"

    for side, tag in ((1.0, "L"), (-1.0, "R")):
        shld = chest + Vector((0.46 * side, 0.16, 0.34))
        if is_prowl:
            elbow = chest + Vector((1.24 * ws * side, 0.38, 0.56))
            wrist = chest + Vector((2.32 * ws * side, 0.14, 0.88))
            tip = chest + Vector((4.28 * ws * side, 0.64, 0.28))
        elif is_ice:
            elbow = chest + Vector((0.92 * ws * side, 0.44, 1.02))
            wrist = chest + Vector((1.96 * ws * side, 0.26, 2.28 * ws))
            tip = chest + Vector((3.98 * ws * side, 0.50, 2.68 * ws))
        else:
            elbow = chest + Vector((0.98 * ws * side, 0.48, 1.04))
            wrist = chest + Vector((1.98 * ws * side, 0.28, 2.16 * ws))
            tip = chest + Vector((4.00 * ws * side, 0.56, 2.38 * ws))

        wing_joints[tag] = [shld, elbow, wrist, tip]

        arm_pts = _catmull_rom([shld, elbow, wrist], 14)
        arm_r = [
            (0.20 * (1 - 0.46 * u), 0.18 * (1 - 0.46 * u))
            for u in (k / (len(arm_pts) - 1) for k in range(len(arm_pts)))
        ]
        _build_tapered_tube(bm_arms, arm_pts, arm_r, n_seg=10, u_repeat=2.2)

        _add_curved_claw(
            bm_claws,
            wrist + Vector((0.02 * side, -0.05, 0.08)),
            Vector((0.26 * side, -0.45, 0.86)),
            Vector((0.08 * side, -0.5, -0.35)),
            length=0.46 if not is_prowl else 0.34,
            r_base=0.062, r_tip=0.008,
        )

        # 4 phalanges rigoureusement espacées en éventail régulier (zéro croisement, zéro repliement !)
        if is_prowl:
            finger_defs = [
                [wrist, wrist.lerp(tip, 0.50) + Vector((0, -0.10, 0.26)), tip],
                [wrist, wrist + Vector((1.12 * ws * side, 0.32, -0.30)), wrist + Vector((1.48 * ws * side, 0.80, -0.96))],
                [wrist, wrist + Vector((0.56 * ws * side, 0.36, -0.46)), wrist + Vector((0.72 * ws * side, 0.88, -1.24))],
                [wrist, wrist + Vector((0.04 * ws * side, 0.36, -0.52)), wrist + Vector((0.06 * ws * side, 0.84, -1.26))],
            ]
        else:
            finger_defs = [
                [wrist, wrist.lerp(tip, 0.50) + Vector((0, -0.12, 0.32)), tip],
                [wrist, wrist + Vector((1.22 * ws * side, 0.26, -0.24)), wrist + Vector((1.72 * ws * side, 0.64, -1.14))],
                [wrist, wrist + Vector((0.72 * ws * side, 0.32, -0.56)), wrist + Vector((1.02 * ws * side, 0.76, -1.66))],
                [wrist, wrist + Vector((0.24 * ws * side, 0.34, -0.72)), wrist + Vector((0.36 * ws * side, 0.78, -1.82))],
            ]

        finger_curves: List[List[Vector]] = []
        for f_idx, ctrl in enumerate(finger_defs):
            curve = _catmull_rom(ctrl, 10)
            finger_curves.append(curve)
            r0 = 0.068 if f_idx == 0 else 0.044
            r1 = 0.012 if f_idx == 0 else 0.010
            radii = [
                (r0 * (1 - u) + r1 * u, (r0 * (1 - u) + r1 * u) * 0.9)
                for u in (k / (len(curve) - 1) for k in range(len(curve)))
            ]
            _build_tapered_tube(bm_arms, curve, radii, n_seg=7, u_repeat=1.5)

        def add_panel(ca: List[Vector], cb: List[Vector], scallop_ratio: float, p_idx: int) -> None:
            nu, nv = len(ca), 8
            grid: List[List[bmesh.types.BMVert]] = []
            # Calcule la longueur de référence pour garantir que le feston ne dépasse JAMAIS la progression !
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
                    dw = wrist - p
                    if dw.length > 1e-4:
                        # u**1.4 doux + borné : courbe gothique élégante sans JAMAIS replier le dernier rang !
                        p = p + dw.normalized() * (max_scallop * (u ** 1.45) * arch)
                    camber = 0.07 * arch * math.sin(u * math.pi)
                    p = p + Vector((0.0, -camber, camber * 0.35))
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

        add_panel(finger_curves[0], finger_curves[1], 0.16, 0)
        add_panel(finger_curves[1], finger_curves[2], 0.15, 1)
        add_panel(finger_curves[2], finger_curves[3], 0.13, 2)

        flank_anchor = lm["waist"] + Vector((0.50 * side, 0.20, 0.08))
        inner_body_edge = _catmull_rom([wrist, elbow, shld, flank_anchor], 10)
        add_panel(finger_curves[3], inner_body_edge, 0.0, 3)

    arms_obj = _new_crisp_obj("Wings_Arms", bm_arms, mats["Hide"], subsurf=1)
    web_obj = _new_crisp_obj("Wings_Membrane", bm_web, mats["Membrane"], subsurf=1)
    claws_obj = _new_crisp_obj("Wings_Claws", bm_claws, mats["Horn"], subsurf=0)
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
    add_bone("Head", head, head + Vector((0, -0.78, -0.05)), "Neck2")
    add_bone("Jaw", jaw_pivot, jaw_pivot + Vector((0, -0.76, -0.05)), "Head")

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
        # Rugissement face caméra (cou tendu fier, tête relevée juste ce qu'il faut, gueule grande ouverte !)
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
# Assemblage complet, export GLB & rendu studio Cycles HQ
# ---------------------------------------------------------------------------

def build_dragon_scene(archetype: str = "western_drake") -> bpy.types.Object:
    if archetype not in ARCHETYPES:
        raise ValueError(f"Archétype inconnu : {archetype} (choix : {list(ARCHETYPES)})")
    cfg = ARCHETYPES[archetype]

    bpy.ops.wm.read_factory_settings(use_empty=True)
    mats = _create_materials(cfg)
    lm = _pose_landmarks(cfg)

    body_obj, claws_obj, leg_joints, spine_pts = _build_sculpted_body_and_limbs(cfg, lm, mats)
    head_objs, jaw_pivot = _build_head_sculpt(cfg, lm["head"], mats)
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
    _skin_object(claws_obj, arm_obj, bone_segs, leg_bones, falloff=0.26)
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
    samples: int = 44,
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
        # Pose de repos héroïque pure (désactive les pistes NLA superposées pendant le rendu studio)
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
        bg.inputs["Strength"].default_value = 0.62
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

    add_light("Key", (5.2, -8.8, 6.4), 2100, 3.6, (1.0, 0.94, 0.86))
    add_light("Fill", (-6.2, -5.8, 3.2), 720, 4.8, (0.68, 0.82, 1.0))
    add_light("Rim", (-1.8, 7.2, 5.8), 1850, 3.2, (0.88, 0.95, 1.0))

    cam_d = bpy.data.cameras.new("PreviewCam")
    cam_d.lens = 50 if cam_mode == "closeup" else 46
    cam_o = bpy.data.objects.new("PreviewCam", cam_d)
    bpy.context.collection.objects.link(cam_o)

    if cam_mode == "closeup":
        lm = _pose_landmarks(ARCHETYPES[archetype])
        hp: Vector = lm["head"]
        cam_o.location = (hp.x + 1.45, hp.y - 2.95, hp.z + 0.15)
        cam_o.rotation_euler = (hp + Vector((0, -0.25, 0.12)) - cam_o.location).to_track_quat("-Z", "Y").to_euler()
    else:
        cam_o.location = (3.4, -10.2, 2.65)
        cam_o.rotation_euler = (Vector((0.05, -0.1, 1.85)) - cam_o.location).to_track_quat("-Z", "Y").to_euler()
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
    ARCHETYPES[temp_key] = replace(
        base_cfg,
        hide_rgb=primary,
        belly_rgb=secondary,
        membrane_rgb=mem_rgb,
        horn_rgb=horn,
        eye_rgb=eye,
        emissive_rgb=emissive,
    )
    try:
        png_tmp = out_path if out_path.lower().endswith(".png") else out_path + ".tmp.png"
        render_preview_png(temp_key, png_tmp, res=res, samples=40)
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

    ap = argparse.ArgumentParser(description="Sculpte v5 (Master Dragon Sculpt / ZBrush AAA) et exporte les 4 GLB.")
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
            png_path = os.path.join(args.preview_dir, f"{arch}_final.png")
            render_preview_png(arch, png_path, res=640, samples=44)
            info["preview"] = png_path
            if args.extra_checks and arch in ("western_drake", "night_stalker"):
                cu_path = os.path.join(args.preview_dir, f"{arch}_final_closeup.png")
                render_preview_png(arch, cu_path, res=512, samples=36, cam_mode="closeup")
                info["closeup"] = cu_path
            if args.extra_checks and arch == "western_drake":
                roar_path = os.path.join(args.preview_dir, f"{arch}_final_roar.png")
                render_preview_png(arch, roar_path, res=512, samples=32, action_frame=("Roar", 20))
                info["roar"] = roar_path
        results.append(info)
    print(json.dumps(results, indent=2))
