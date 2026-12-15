"""
V27.0 Headless Blender 5.3.1 Procedural 3D Studio Builder (Professor Of How Style — Any Field)
Templates:
  1. 3d_nasa_globe     -> Real 4K NASA Blue Marble + Elevation Bump 3D Earth + Auto-Focus (Lat/Lon) + Glowing 3D Arcs
  2. 3d_podium_rank    -> Extruded metallic/gold 3D comparison towers + glossy studio floor + 3D labels + crane orbit
  3. 3d_cutaway_stage  -> Multi-tier hexagonal dark-tech 3D pedestal + rotating holographic rings + focal 3D metric
Run: blender -b --factory-startup --python scene_builder.py -- <spec.json> <frames_dir>
"""
import json
import math
import os
import sys
import bpy
from mathutils import Vector


def parse_args():
    argv = sys.argv
    if "--" not in argv:
        raise SystemExit("Usage: blender -b --python scene_builder.py -- <spec.json> <frames_dir>")
    idx = argv.index("--")
    return argv[idx + 1], argv[idx + 2]


def make_mat(name, color, metallic=0.25, roughness=0.28, emission=None, emission_strength=0.0):
    mat = bpy.data.materials.new(name=name)
    if hasattr(mat, "use_nodes"):
        try:
            mat.use_nodes = True
        except Exception:
            pass
    nt = getattr(mat, "node_tree", None)
    bsdf = nt.nodes.get("Principled BSDF") if nt else None
    if bsdf:
        if "Base Color" in bsdf.inputs:
            bsdf.inputs["Base Color"].default_value = (*color, 1.0)
        if "Metallic" in bsdf.inputs:
            bsdf.inputs["Metallic"].default_value = float(metallic)
        if "Roughness" in bsdf.inputs:
            bsdf.inputs["Roughness"].default_value = float(roughness)
        if emission is not None and emission_strength > 0:
            ek = "Emission Color" if "Emission Color" in bsdf.inputs else ("Emission" if "Emission" in bsdf.inputs else None)
            if ek:
                bsdf.inputs[ek].default_value = (*emission, 1.0)
            if "Emission Strength" in bsdf.inputs:
                bsdf.inputs["Emission Strength"].default_value = float(emission_strength)
    return mat


def add_3d_text(text, loc, rot=(math.pi / 2, 0, 0), size=0.40, extrude=0.04, mat=None):
    bpy.ops.object.text_add(location=loc, rotation=rot)
    obj = bpy.context.active_object
    obj.data.body = str(text or "")[:24]
    obj.data.size = float(size)
    obj.data.extrude = float(extrude)
    obj.data.bevel_depth = min(0.012, extrude * 0.25)
    obj.data.align_x = "CENTER"
    obj.data.align_y = "CENTER"
    if mat:
        obj.data.materials.append(mat)
    return obj


def setup_studio(frames_dir, width=540, height=960, num_frames=45, fps=30):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene

    avail = [it.identifier for it in scene.render.bl_rna.properties["engine"].enum_items]
    chosen = next((c for c in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE", "CYCLES") if c in avail), avail[0])
    scene.render.engine = chosen

    if hasattr(scene, "eevee"):
        if hasattr(scene.eevee, "taa_render_samples"):
            scene.eevee.taa_render_samples = 8
        if hasattr(scene.eevee, "use_raytracing"):
            scene.eevee.use_raytracing = False
    if chosen == "CYCLES" and hasattr(scene, "cycles"):
        scene.cycles.samples = 8
        if hasattr(scene.cycles, "use_denoising"):
            scene.cycles.use_denoising = True

    scene.frame_start = 1
    scene.frame_end = num_frames
    scene.render.fps = fps
    scene.render.resolution_x = width
    scene.render.resolution_y = height
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "JPEG"
    scene.render.image_settings.quality = 93
    scene.render.filepath = os.path.join(frames_dir, "frame_")

    try:
        scene.view_settings.view_transform = "Standard"
    except Exception:
        pass

    world = bpy.data.worlds.new("StudioWorld")
    scene.world = world
    if hasattr(world, "use_nodes"):
        try:
            world.use_nodes = True
        except Exception:
            pass
    if getattr(world, "node_tree", None):
        bg = world.node_tree.nodes.get("Background")
        if bg:
            bg.inputs[0].default_value = (0.010, 0.020, 0.044, 1.0)
            bg.inputs[1].default_value = 1.0

    def add_area(name, loc, rot_deg, energy, size, color):
        ld = bpy.data.lights.new(name=name, type="AREA")
        ld.energy = energy
        ld.size = size
        ld.color = color
        lo = bpy.data.objects.new(name=name, object_data=ld)
        bpy.context.collection.objects.link(lo)
        lo.location = loc
        lo.rotation_euler = tuple(math.radians(a) for a in rot_deg)
        return lo

    add_area("KeyLight", (4.5, -6.0, 6.2), (52, 0, 34), 1250, 5.0, (1.0, 0.97, 0.92))
    add_area("RimCyan", (-5.5, 4.0, 5.2), (64, 0, -135), 950, 4.2, (0.22, 0.76, 1.0))
    add_area("RimGold", (5.2, 3.6, 4.2), (68, 0, 145), 780, 3.8, (0.98, 0.80, 0.20))

    bpy.ops.mesh.primitive_plane_add(size=30, location=(0, 0, 0))
    floor = bpy.context.active_object
    floor.data.materials.append(make_mat("FloorMat", (0.022, 0.040, 0.078), metallic=0.62, roughness=0.24))

    bpy.ops.object.empty_add(type="PLAIN_AXES", location=(0, 0, 1.8))
    target = bpy.context.active_object
    target.name = "CamTarget"

    cd = bpy.data.cameras.new("MainCam")
    cd.lens = 38
    cam = bpy.data.objects.new("MainCam", cd)
    bpy.context.collection.objects.link(cam)
    scene.camera = cam
    tr = cam.constraints.new(type="TRACK_TO")
    tr.target = target
    tr.track_axis = "TRACK_NEGATIVE_Z"
    tr.up_axis = "UP_Y"
    return scene, cam, target


def animate_camera_orbit(cam, target, num_frames, radius=8.2, z_start=3.4, z_end=2.6, deg_start=-18, deg_end=18, target_z=1.9):
    target.location = (0, 0, target_z)
    for f in (1, max(2, num_frames // 2), num_frames):
        t = (f - 1) / max(1, num_frames - 1)
        ang = math.radians(deg_start + (deg_end - deg_start) * t)
        r = radius * (1.05 - 0.14 * t)
        z = z_start + (z_end - z_start) * t
        cam.location = (r * math.sin(ang), -r * math.cos(ang), z)
        cam.keyframe_insert(data_path="location", frame=f)


def build_nasa_globe(spec, cam, target, num_frames):
    """Real 4K NASA Satellite Textured Earth with Elevation Relief + Global Lat/Lon Pin & Glowing 3D Arc!"""
    day_tex = spec.get("earth_day_tex") or ""
    bump_tex = spec.get("earth_bump_tex") or ""

    earth_mat = bpy.data.materials.new("NasaEarthMat")
    earth_mat.use_nodes = True
    nt = earth_mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Roughness"].default_value = 0.52
        bsdf.inputs["Metallic"].default_value = 0.08
        if day_tex and os.path.isfile(day_tex):
            t_day = nt.nodes.new("ShaderNodeTexImage")
            t_day.image = bpy.data.images.load(day_tex)
            nt.links.new(t_day.outputs["Color"], bsdf.inputs["Base Color"])
            # Subtle self-illumination so night side continents stay crisp & readable
            ek = "Emission Color" if "Emission Color" in bsdf.inputs else None
            if ek:
                nt.links.new(t_day.outputs["Color"], bsdf.inputs[ek])
                if "Emission Strength" in bsdf.inputs:
                    bsdf.inputs["Emission Strength"].default_value = 0.32
        else:
            bsdf.inputs["Base Color"].default_value = (0.06, 0.24, 0.52, 1.0)
        if bump_tex and os.path.isfile(bump_tex):
            try:
                t_b = nt.nodes.new("ShaderNodeTexImage")
                t_b.image = bpy.data.images.load(bump_tex)
                t_b.image.colorspace_settings.name = "Non-Color"
                bn = nt.nodes.new("ShaderNodeBump")
                bn.inputs["Strength"].default_value = 0.35
                bn.inputs["Distance"].default_value = 0.06
                nt.links.new(t_b.outputs["Color"], bn.inputs["Height"])
                nt.links.new(bn.outputs["Normal"], bsdf.inputs["Normal"])
            except Exception:
                pass

    gold_glow = make_mat("ArcGold", (1.0, 0.84, 0.16), metallic=0.25, roughness=0.15, emission=(1.0, 0.84, 0.16), emission_strength=2.5)
    cyan_glow = make_mat("ArcCyan", (0.20, 0.82, 1.0), metallic=0.25, roughness=0.15, emission=(0.20, 0.82, 1.0), emission_strength=2.0)
    white_glow = make_mat("TextGlow", (0.98, 0.99, 1.0), metallic=0.1, roughness=0.2, emission=(1.0, 1.0, 1.0), emission_strength=1.6)

    bpy.ops.object.empty_add(type="PLAIN_AXES", location=(0, 0, 2.35))
    globe_root = bpy.context.active_object

    # Smooth High-Res UV Sphere with Real NASA 4K Texture
    bpy.ops.mesh.primitive_uv_sphere_add(segments=64, ring_count=32, radius=1.62, location=(0, 0, 0))
    sphere = bpy.context.active_object
    sphere.parent = globe_root
    bpy.ops.object.shade_smooth()
    sphere.data.materials.append(earth_mat)

    # Convert (lat, lon) to exact Blender UV Sphere surface point
    def latlon_to_blender_vec(lat_deg, lon_deg, r=1.63):
        phi = math.radians(90.0 - float(lat_deg))
        # Blender UV sphere: u=0 at -Y (-90 deg), u=0.5 (lon=0) at +Y (+90 deg)
        az = math.radians(float(lon_deg) + 90.0)
        return Vector((r * math.sin(phi) * math.cos(az), r * math.sin(phi) * math.sin(az), r * math.cos(phi)))

    origin_ll = spec.get("origin_ll") or [28.61, 77.21]   # Default: New Delhi
    dest_ll = spec.get("dest_ll") or [35.69, 139.69]      # Default: Tokyo
    p1 = latlon_to_blender_vec(origin_ll[0], origin_ll[1], 1.63)
    p2 = latlon_to_blender_vec(dest_ll[0], dest_ll[1], 1.63)

    # 3D Glowing Beacon Spires at Origin (Gold) & Destination (Cyan)
    for idx, p in enumerate((p1, p2)):
        bpy.ops.mesh.primitive_cone_add(radius1=0.10, radius2=0.015, depth=0.46, location=p * 1.13)
        pin = bpy.context.active_object
        pin.rotation_euler = p.to_track_quat("Z", "Y").to_euler()
        pin.parent = globe_root
        pin.data.materials.append(gold_glow if idx == 0 else cyan_glow)
        bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=12, radius=0.075, location=p * 1.02)
        dot = bpy.context.active_object
        dot.parent = globe_root
        dot.data.materials.append(gold_glow if idx == 0 else cyan_glow)

    # 3D Glowing Bezier Energy Arc Connecting Origin -> Destination
    mid = ((p1 + p2) * 0.5)
    if mid.length < 0.05:
        mid = Vector((0, 0, 1))
    mid = mid.normalized() * 2.48
    cd = bpy.data.curves.new("GlobalArc", type="CURVE")
    cd.dimensions = "3D"
    cd.bevel_depth = 0.038
    sp = cd.splines.new("BEZIER")
    sp.bezier_points.add(2)
    for bp, co in zip(sp.bezier_points, (p1, mid, p2)):
        bp.co = co
        bp.handle_left_type = "AUTO"
        bp.handle_right_type = "AUTO"
    ao = bpy.data.objects.new("GlobalArcObj", cd)
    bpy.context.collection.objects.link(ao)
    ao.parent = globe_root
    ao.data.materials.append(gold_glow)

    # Subtle tilted golden orbital ring
    bpy.ops.mesh.primitive_torus_add(major_radius=2.18, minor_radius=0.022, location=(0, 0, 2.35), rotation=(math.radians(72), math.radians(14), 0))
    ring = bpy.context.active_object
    ring.data.materials.append(cyan_glow)

    # Auto-orient globe so midpoint longitude faces the camera at -Y!
    mid_lon = (float(origin_ll[1]) + float(dest_ll[1])) / 2.0
    if abs(float(origin_ll[1]) - float(dest_ll[1])) > 180:
        mid_lon += 180.0
    # Point at az = lon + 90 -> to face -Y (-90 deg), rotate Z by -(lon + 180)
    z_focus = -math.radians(mid_lon + 180.0)
    globe_root.rotation_euler = (math.radians(14), 0, z_focus - 0.30)
    globe_root.keyframe_insert("rotation_euler", frame=1)
    globe_root.rotation_euler = (math.radians(14), 0, z_focus + 0.35)
    globe_root.keyframe_insert("rotation_euler", frame=num_frames)

    title = str(spec.get("headline") or "GLOBAL IMPACT").upper()[:22]
    sub = str(spec.get("subtitle") or "GLOBAL CORRIDOR").upper()[:24]
    add_3d_text(title, (0, 0, 4.78), size=0.42, extrude=0.05, mat=white_glow)
    add_3d_text(sub, (0, -1.0, 0.58), size=0.28, extrude=0.04, mat=gold_glow)
    animate_camera_orbit(cam, target, num_frames, radius=7.6, z_start=2.9, z_end=2.45, deg_start=-12, deg_end=14, target_z=2.35)


def build_podium_rank(spec, cam, target, num_frames):
    items = (spec.get("items") or [
        {"label": "LEADER", "value": 85, "display": "85"},
        {"label": "CONTENDER", "value": 64, "display": "64", "highlight": True},
        {"label": "CHALLENGER", "value": 48, "display": "48"},
    ])[:4]
    max_v = max([abs(float(x.get("value") or 1)) for x in items] + [1.0])

    gold_mat = make_mat("GoldHero", (0.98, 0.78, 0.12), metallic=0.82, roughness=0.20, emission=(0.98, 0.76, 0.10), emission_strength=0.65)
    cyan_mat = make_mat("CyanBar", (0.14, 0.56, 0.88), metallic=0.70, roughness=0.22, emission=(0.12, 0.55, 0.92), emission_strength=0.35)
    white_glow = make_mat("WhiteGlow", (0.96, 0.98, 1.0), metallic=0.1, roughness=0.2, emission=(1.0, 1.0, 1.0), emission_strength=1.4)
    gold_glow = make_mat("GoldGlow", (1.0, 0.85, 0.25), metallic=0.2, roughness=0.2, emission=(1.0, 0.84, 0.20), emission_strength=1.8)
    ring_mat = make_mat("StageRing", (0.20, 0.75, 0.98), metallic=0.5, roughness=0.2, emission=(0.20, 0.75, 0.98), emission_strength=1.2)

    bpy.ops.mesh.primitive_torus_add(major_radius=3.3, minor_radius=0.045, location=(0, 0, 0.05))
    bpy.context.active_object.data.materials.append(ring_mat)

    n = len(items)
    spacing = 1.45 if n <= 4 else 1.18
    for i, it in enumerate(items):
        x = (i - (n - 1) / 2.0) * spacing
        val = abs(float(it.get("value") or 1))
        h = 0.75 + (val / max_v) * 2.95
        hi = bool(it.get("highlight"))

        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(x, 0, 0.08))
        base = bpy.context.active_object
        base.scale = (1.02, 1.02, 0.16)
        base.data.materials.append(gold_glow if hi else ring_mat)

        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(x, 0, 0.16))
        bar = bpy.context.active_object
        bar.data.materials.append(gold_mat if hi else cyan_mat)
        bev = bar.modifiers.new(name="Bevel", type="BEVEL")
        bev.width = 0.06
        bev.segments = 2

        f0 = 2 + i * 4
        f1 = min(num_frames - 6, f0 + 18)
        bar.scale = (0.80, 0.80, 0.04)
        bar.location = (x, 0, 0.18)
        bar.keyframe_insert("scale", frame=1)
        bar.keyframe_insert("location", frame=1)
        bar.keyframe_insert("scale", frame=f0)
        bar.keyframe_insert("location", frame=f0)
        bar.scale = (0.80, 0.80, h)
        bar.location = (x, 0, 0.16 + h / 2.0)
        bar.keyframe_insert("scale", frame=f1)
        bar.keyframe_insert("location", frame=f1)

        disp = str(it.get("display") or it.get("value") or "")[:9]
        lbl = str(it.get("label") or f"#{i+1}").upper()[:9]
        add_3d_text(disp, (x, 0, 0.48 + h), size=0.36, extrude=0.05, mat=gold_glow if hi else white_glow)
        add_3d_text(lbl, (x, -0.82, 0.44), size=0.25, extrude=0.04, mat=gold_glow if hi else white_glow)

    title = str(spec.get("headline") or "KEY COMPARISON").upper()[:22]
    add_3d_text(title, (0, 0.25, 4.72), size=0.44, extrude=0.05, mat=white_glow)
    animate_camera_orbit(cam, target, num_frames, radius=8.5, z_start=3.3, z_end=2.55, deg_start=-18, deg_end=20, target_z=1.95)


def build_cutaway_stage(spec, cam, target, num_frames):
    gold_mat = make_mat("CoreGold", (0.98, 0.78, 0.12), metallic=0.85, roughness=0.16, emission=(0.98, 0.78, 0.12), emission_strength=1.2)
    glass_mat = make_mat("HoloCyan", (0.16, 0.74, 0.98), metallic=0.65, roughness=0.18, emission=(0.16, 0.74, 0.98), emission_strength=0.95)
    slab_mat = make_mat("DarkSlab", (0.06, 0.10, 0.18), metallic=0.7, roughness=0.24)
    white_glow = make_mat("StageTxt", (1.0, 1.0, 1.0), metallic=0.1, roughness=0.2, emission=(1.0, 1.0, 1.0), emission_strength=1.6)

    for idx, (r, z, h) in enumerate(((2.5, 0.12, 0.24), (1.9, 0.34, 0.22), (1.3, 0.54, 0.20))):
        bpy.ops.mesh.primitive_cylinder_add(vertices=6, radius=r, depth=h, location=(0, 0, z))
        bpy.context.active_object.data.materials.append(slab_mat)
        bpy.ops.mesh.primitive_torus_add(major_radius=r * 1.01, minor_radius=0.025, location=(0, 0, z + h / 2.0))
        bpy.context.active_object.data.materials.append(gold_mat if idx == 2 else glass_mat)

    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=0.88, location=(0, 0, 2.30))
    core = bpy.context.active_object
    core.data.materials.append(gold_mat)
    core.rotation_euler = (0, 0, 0)
    core.keyframe_insert("rotation_euler", frame=1)
    core.rotation_euler = (math.radians(22), math.radians(32), math.radians(170))
    core.keyframe_insert("rotation_euler", frame=num_frames)

    for idx, (r, tilt) in enumerate(((1.65, 55), (2.05, -48))):
        bpy.ops.mesh.primitive_torus_add(major_radius=r, minor_radius=0.032, location=(0, 0, 2.30))
        rg = bpy.context.active_object
        rg.data.materials.append(glass_mat if idx == 0 else gold_mat)
        rg.rotation_euler = (math.radians(tilt), 0, 0)
        rg.keyframe_insert("rotation_euler", frame=1)
        rg.rotation_euler = (math.radians(tilt), 0, math.radians(140 if idx == 0 else -140))
        rg.keyframe_insert("rotation_euler", frame=num_frames)

    metric = str(spec.get("metric") or "KEY INSIGHT").upper()[:14]
    title = str(spec.get("headline") or "CORE MECHANISM").upper()[:22]
    add_3d_text(title, (0, 0, 4.60), size=0.42, extrude=0.05, mat=white_glow)
    add_3d_text(metric, (0, -1.65, 0.96), size=0.48, extrude=0.06, mat=gold_mat)
    animate_camera_orbit(cam, target, num_frames, radius=8.2, z_start=3.4, z_end=2.5, deg_start=-20, deg_end=20, target_z=1.95)


def main():
    spec_path, frames_dir = parse_args()
    os.makedirs(frames_dir, exist_ok=True)
    with open(spec_path, "r", encoding="utf-8") as f:
        spec = json.load(f)

    num_frames = int(spec.get("frames") or 45)
    w = int(spec.get("width") or 540)
    h = int(spec.get("height") or 960)
    tmpl = str(spec.get("template") or "3d_podium_rank").strip().lower()

    scene, cam, target = setup_studio(frames_dir, width=w, height=h, num_frames=num_frames, fps=30)
    if tmpl in ("3d_nasa_globe", "3d_relief_globe"):
        build_nasa_globe(spec, cam, target, num_frames)
    elif tmpl == "3d_cutaway_stage":
        build_cutaway_stage(spec, cam, target, num_frames)
    else:
        build_podium_rank(spec, cam, target, num_frames)

    bpy.ops.render.render(animation=True)
    print(f"[Blender3D DONE] template={tmpl} frames={num_frames}")


if __name__ == "__main__":
    main()
