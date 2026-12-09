from __future__ import annotations

import argparse
import json
import math
import os
import random
import sys
from pathlib import Path

import bpy
from mathutils import Vector

ROOT = Path(__file__).resolve().parent
FPS = 12
DURATION = 12.0
WIDTH, HEIGHT = 480, 854

def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser(description="Render a bright 3D kids cartoon pilot.")
    parser.add_argument("--output", required=True)
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--smoke-test", action="store_true")
    return parser.parse_args(argv)

def material(name, color, roughness=0.48, metallic=0.0, emission=0.0):
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = (*color, 1.0)
    mat.use_nodes = True
    shader = mat.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = (*color, 1.0)
    shader.inputs["Roughness"].default_value = roughness
    shader.inputs["Metallic"].default_value = metallic
    if emission:
        socket = shader.inputs.get("Emission Color") or shader.inputs.get("Emission")
        if socket:
            socket.default_value = (*color, 1.0)
        strength = shader.inputs.get("Emission Strength")
        if strength:
            strength.default_value = emission
    return mat

def shade_smooth(obj):
    if obj.type == "MESH":
        for poly in obj.data.polygons:
            poly.use_smooth = True
    return obj

def parent_keep_world(obj, parent):
    # Keep each mesh in the character's intended world layout while preserving
    # a shared animation root. The root stores a horizontal offset; nested
    # controls inherit it so head/arm pivots remain correctly aligned.
    world = obj.matrix_world.copy()
    offset_x = float(parent.get("kids_world_offset_x", 0.0))
    world.translation.x += offset_x
    obj.parent = parent
    obj.matrix_world = world
    obj["kids_world_offset_x"] = offset_x

def empty(name, location=(0, 0, 0), parent=None):
    obj = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(obj)
    obj.location = location
    if parent:
        parent_keep_world(obj, parent)
    return obj

def sphere(name, location, scale, mat, parent=None, segments=24):
    bpy.ops.mesh.primitive_uv_sphere_add(
        segments=segments, ring_count=max(12, segments // 2), radius=1, location=location
    )
    obj = bpy.context.object
    obj.name = name
    obj.scale = scale
    if mat:
        obj.data.materials.append(mat)
    shade_smooth(obj)
    if parent:
        parent_keep_world(obj, parent)
    return obj

def cylinder(name, location, radius, depth, mat, rotation=(0, 0, 0), parent=None):
    bpy.ops.mesh.primitive_cylinder_add(
        vertices=24, radius=radius, depth=depth, location=location, rotation=rotation
    )
    obj = bpy.context.object
    obj.name = name
    bevel = obj.modifiers.new("Soft cartoon edges", "BEVEL")
    bevel.width = min(0.04, radius * 0.22)
    bevel.segments = 3
    if mat:
        obj.data.materials.append(mat)
    shade_smooth(obj)
    if parent:
        parent_keep_world(obj, parent)
    return obj

def curve(name, points, mat, bevel_depth=0.025, parent=None):
    data = bpy.data.curves.new(name, "CURVE")
    data.dimensions = "3D"
    data.bevel_depth = bevel_depth
    data.bevel_resolution = 3
    spline = data.splines.new("POLY")
    spline.points.add(len(points) - 1)
    for point, co in zip(spline.points, points):
        point.co = (*co, 1)
    obj = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(obj)
    if mat:
        obj.data.materials.append(mat)
    if parent:
        parent_keep_world(obj, parent)
    return obj

def make_bunny(mats):
    root = empty("Momo - character root")
    root.location.x = 0.0
    root["kids_world_offset_x"] = -1.25
    root.scale = (0.92, 0.92, 0.92)
    head = empty("Momo - head control", (0, 0, 1.83), root)
    sphere("Momo - soft cream body", (0, 0, 1.02), (0.43, 0.34, 0.59), mats["cream"], root)
    sphere("Momo - soft pink tummy", (0, -0.305, 1.06), (0.25, 0.055, 0.34), mats["pink"], root, 20)
    sphere("Momo - round head", (0, 0, 1.83), (0.43, 0.37, 0.43), mats["cream"], head)
    sphere("Momo - left cheek", (-0.24, -0.305, 1.70), (0.14, 0.055, 0.09), mats["blush"], head)
    sphere("Momo - right cheek", (0.24, -0.305, 1.70), (0.14, 0.055, 0.09), mats["blush"], head)
    for side in (-1, 1):
        ear = sphere(
            f"Momo - floppy ear {side}",
            (side * 0.21, 0.02, 2.22),
            (0.13, 0.15, 0.43),
            mats["cream"], head
        )
        ear.rotation_euler[1] = side * math.radians(12)
        inner = sphere(
            f"Momo - ear pink {side}",
            (side * 0.21, -0.115, 2.23),
            (0.067, 0.035, 0.31),
            mats["pink"], head, 20
        )
        inner.rotation_euler[1] = side * math.radians(12)
        sphere(
            f"Momo - eye white {side}",
            (side * 0.145, -0.335, 1.845),
            (0.075, 0.04, 0.095), mats["white"], head, 20
        )
        sphere(
            f"Momo - eye pupil {side}",
            (side * 0.145, -0.372, 1.835),
            (0.034, 0.022, 0.052), mats["ink"], head, 16
        )
    sphere("Momo - tiny nose", (0, -0.393, 1.71), (0.055, 0.035, 0.04), mats["pink"], head, 16)
    sphere("Momo - smile", (0, -0.374, 1.625), (0.10, 0.018, 0.027), mats["ink"], head, 16)

    arms = []
    legs = []
    for side in (-1, 1):
        shoulder = empty(f"Momo - arm pivot {side}", (side * 0.34, 0, 1.35), root)
        arm = sphere(
            f"Momo - arm {side}",
            (side * 0.50, -0.025, 1.18),
            (0.145, 0.16, 0.32), mats["cream"], shoulder
        )
        paw = sphere(
            f"Momo - paw {side}",
            (side * 0.53, -0.07, 0.94),
            (0.13, 0.12, 0.13), mats["cream"], shoulder, 18
        )
        arms.append(shoulder)

        hip = empty(f"Momo - leg pivot {side}", (side * 0.16, 0.02, 0.52), root)
        sphere(
            f"Momo - leg {side}",
            (side * 0.16, -0.01, 0.32),
            (0.15, 0.17, 0.29), mats["cream"], hip
        )
        sphere(
            f"Momo - foot {side}",
            (side * 0.16, -0.12, 0.16),
            (0.19, 0.25, 0.12), mats["pink"], hip
        )
        legs.append(hip)
    return root, head, arms, legs

def make_bird(mats, bird_color):
    root = empty("Piku - character root")
    root.location.x = 0.0
    root["kids_world_offset_x"] = 1.22
    root.scale = (0.86, 0.86, 0.86)
    sphere("Piku - round bird body", (0, 0, 1.0), (0.43, 0.34, 0.49), bird_color, root)
    head = empty("Piku - head control", (0, 0, 1.62), root)
    sphere("Piku - round head", (0, 0, 1.62), (0.39, 0.34, 0.37), bird_color, head)
    for side in (-1, 1):
        sphere(
            f"Piku - eye white {side}",
            (side * 0.13, -0.315, 1.645),
            (0.078, 0.04, 0.095), mats["white"], head, 20
        )
        sphere(
            f"Piku - eye pupil {side}",
            (side * 0.13, -0.351, 1.632),
            (0.035, 0.022, 0.052), mats["ink"], head, 16
        )
        wing = empty(f"Piku - wing pivot {side}", (side * 0.31, 0.0, 1.20), root)
        sphere(
            f"Piku - wing {side}",
            (side * 0.48, -0.015, 1.19),
            (0.23, 0.13, 0.34), bird_color, wing, 20
        )
    beak = cylinder(
        "Piku - tiny beak", (0, -0.36, 1.52), 0.115, 0.22,
        mats["orange"], rotation=(math.pi / 2, 0, 0), parent=root
    )
    for side in (-1, 1):
        leg = cylinder(
            f"Piku - leg {side}", (side * 0.15, 0, 0.43),
            0.045, 0.23, mats["orange"], parent=root
        )
        sphere(
            f"Piku - foot {side}", (side * 0.15, -0.09, 0.32),
            (0.14, 0.20, 0.065), mats["orange"], root, 16
        )
    return root, head

def make_balloon(index, x, z, mat, bob_root):
    y = 0.0
    sphere(f"Balloon {index} - glossy body", (x, y, z), (0.25, 0.23, 0.31), mat, bob_root)
    sphere(f"Balloon {index} - shine", (x - 0.075, -0.205, z + 0.10),
           (0.055, 0.018, 0.095), mats_global["white"], bob_root, 16)
    cone = cylinder(
        f"Balloon {index} - knot", (x, y, z - 0.31), 0.04, 0.09,
        mat, rotation=(0, 0, 0), parent=bob_root
    )
    curve(
        f"Balloon {index} - string",
        [(x, y, z - 0.34), (x + 0.04, y, z - 0.56), (x - 0.02, y, z - 0.77)],
        mats_global["white"], 0.009, bob_root
    )

def look_at(obj, target):
    direction = Vector(target) - obj.location
    obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()

def add_cloud(name, x, y, z, scale, mat):
    sphere(name + " puff A", (x, y, z), (scale, scale * 0.62, scale * 0.55), mat, None, 20)
    sphere(name + " puff B", (x + scale * 0.58, y, z + scale * 0.15),
           (scale * 0.72, scale * 0.56, scale * 0.62), mat, None, 20)
    sphere(name + " puff C", (x - scale * 0.55, y, z + scale * 0.06),
           (scale * 0.70, scale * 0.58, scale * 0.55), mat, None, 20)

def add_tree(x, y, height, mats, index):
    trunk = cylinder(f"Tree {index} - trunk", (x, y, 0.55), 0.16, 1.1, mats["trunk"])
    sphere(f"Tree {index} - crown", (x, y, height), (0.62, 0.48, 0.70), mats["leaf"], None, 20)
    sphere(f"Tree {index} - crown highlight", (x - 0.18, y - 0.31, height + 0.15),
           (0.28, 0.12, 0.27), mats["leaf_light"], None, 18)

def create_scene(manifest, output, smoke):
    global mats_global
    # Clear every default object and datablock that is no longer referenced.
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)

    palette = manifest["palette"]
    bird_color = material("Piku - palette enamel", tuple(palette[1]["rgb"]), roughness=0.34)
    mats = {
        "cream": material("Momo - warm vanilla", (0.94, 0.80, 0.66), roughness=0.52),
        "pink": material("Momo - strawberry pink", (0.97, 0.37, 0.57), roughness=0.40),
        "blush": material("Momo - cheek blush", (1.0, 0.53, 0.62), roughness=0.5),
        "white": material("Soft eye white", (1.0, 0.97, 0.89), roughness=0.34),
        "ink": material("Friendly dark eyes", (0.035, 0.045, 0.075), roughness=0.28),
        "orange": material("Piku - orange beak and feet", (1.0, 0.42, 0.09), roughness=0.42),
        "ground": material("Meadow green", (0.17, 0.57, 0.30), roughness=0.82),
        "hill": material("Soft distant hill", (0.23, 0.72, 0.39), roughness=0.86),
        "sky": material("Sky blue", (0.36, 0.75, 0.97), roughness=0.90),
        "cloud": material("Cloud white", (1.0, 0.97, 0.90), roughness=0.9),
        "trunk": material("Tree trunk", (0.35, 0.17, 0.09), roughness=0.9),
        "leaf": material("Tree leaves", (0.10, 0.49, 0.25), roughness=0.8),
        "leaf_light": material("Leaf highlights", (0.24, 0.68, 0.31), roughness=0.8),
        "sun": material("Sun glow", (1.0, 0.74, 0.16), roughness=0.45, emission=0.25),
        "balloons": [material("Balloon " + item["name"], tuple(item["rgb"]), roughness=0.22, metallic=0.05)
                     for item in palette],
    }
    mats_global = mats

    # Studio-like outdoor set with layered hills and a large grass foreground.
    sphere("Endless meadow floor", (0, 2.0, -0.36), (20, 18, 0.45), mats["ground"], None, 32)
    sphere("Left rolling hill", (-5.2, 3.5, 0.10), (4.5, 1.0, 2.1), mats["hill"], None, 24)
    sphere("Right rolling hill", (5.0, 4.0, 0.05), (4.8, 1.0, 2.0), mats["hill"], None, 24)
    sphere("Blue sky backdrop", (0, 7.0, 4.2), (14, 0.35, 8), mats["sky"], None, 24)
    sphere("Big friendly sun", (3.2, 3.6, 5.3), (0.72, 0.25, 0.72), mats["sun"], None, 24)
    add_cloud("Cloud left", -3.4, 2.8, 4.1, 0.62, mats["cloud"])
    add_cloud("Cloud right", 2.7, 2.9, 4.5, 0.57, mats["cloud"])
    add_tree(-3.4, 0.8, 2.15, mats, 1)
    add_tree(3.55, 1.0, 2.25, mats, 2)

    # Flowers make the foreground feel like a real little world.
    for i, x in enumerate([-3.2, -2.6, -2.1, 2.2, 2.8, 3.25]):
        y = -0.2 + (i % 2) * 0.18
        cylinder(f"Flower {i} stem", (x, y, 0.24), 0.025, 0.48, mats["leaf"])
        flower_mat = mats["balloons"][i % 4]
        sphere(f"Flower {i} centre", (x, y - 0.02, 0.49), (0.07, 0.06, 0.07), mats["sun"], None, 14)
        for petal in range(5):
            angle = math.tau * petal / 5
            sphere(
                f"Flower {i} petal {petal}",
                (x + math.cos(angle) * 0.10, y - 0.025, 0.49 + math.sin(angle) * 0.10),
                (0.07, 0.045, 0.07), flower_mat, None, 14
            )

    # A softly glowing rainbow arc behind the characters.
    rainbow_colors = [
        (0.95, 0.12, 0.18), (1.0, 0.47, 0.10), (1.0, 0.82, 0.12),
        (0.12, 0.68, 0.30), (0.12, 0.43, 0.9), (0.48, 0.22, 0.78)
    ]
    for idx, color in enumerate(rainbow_colors):
        rainbow_mat = material(f"Rainbow band {idx}", color, roughness=0.45, emission=0.08)
        radius = 2.55 - idx * 0.13
        points = []
        for j in range(41):
            angle = math.pi * j / 40
            points.append((math.cos(angle) * radius, 2.15, 1.65 + math.sin(angle) * radius))
        curve(f"Rainbow band {idx}", points, rainbow_mat, 0.075)

    # Characters and their visible controls.
    bunny, bunny_head, bunny_arms, bunny_legs = make_bunny(mats)
    bird, bird_head = make_bird(mats, bird_color)
    wing_pivots = [obj for obj in bpy.data.objects if obj.name.startswith("Piku - wing pivot")]

    balloons = []
    for i, x in enumerate([-2.2, -1.35, 1.45, 2.25]):
        z = 3.65 + (i % 2) * 0.38
        root = empty(f"Balloon control {i}")
        make_balloon(i, 0, z, mats["balloons"][i], root)
        balloons.append(root)

    # Camera is portrait and frames both full characters.
    camera_data = bpy.data.cameras.new("Kids cartoon portrait camera")
    camera = bpy.data.objects.new("Kids cartoon portrait camera", camera_data)
    bpy.context.collection.objects.link(camera)
    camera.location = (0, -12.7, 4.25)
    look_at(camera, (0, 0.65, 2.15))
    camera.data.type = "ORTHO"
    camera.data.ortho_scale = 4.0
    bpy.context.scene.camera = camera

    # Broad soft sources create readable forms without noisy path tracing.
    world = bpy.context.scene.world
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.32, 0.55, 0.78, 1)
    world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.7

    def area_light(name, loc, color, power, size, target):
        data = bpy.data.lights.new(name, "AREA")
        data.energy = power
        data.shape = "DISK"
        data.size = size
        data.color = color
        obj = bpy.data.objects.new(name, data)
        bpy.context.collection.objects.link(obj)
        obj.location = loc
        look_at(obj, target)
        return obj

    area_light("Large warm key", (-4.5, -5.0, 8.5), (1.0, 0.82, 0.66), 1250, 6.0, (0, 0, 1.5))
    area_light("Cool fill", (4.5, -3.0, 6.5), (0.68, 0.83, 1.0), 850, 5.0, (0, 0, 1.5))
    area_light("Soft top light", (0, 2.5, 8.0), (1.0, 0.95, 0.78), 900, 4.0, (0, 0, 1.2))

    # Title card object is real 3D text facing the portrait camera.
    title_data = bpy.data.curves.new("Bangla title", "FONT")
    title_data.body = "রঙের মেলা!"
    title_data.align_x = "CENTER"
    title_data.size = 0.52
    title_obj = bpy.data.objects.new("Bangla title - colourful rhyme", title_data)
    bpy.context.collection.objects.link(title_obj)
    title_obj.location = (0, -1.4, 4.22)
    title_obj.rotation_euler = (math.radians(90), 0, 0)
    title_mat = material("Title - warm golden glow", (1.0, 0.82, 0.18), roughness=0.35, emission=0.4)
    title_data.materials.append(title_mat)
    # Use a Bengali font when installed on the hosted runner.
    font_candidates = [
        "/usr/share/fonts/truetype/noto/NotoSansBengali-Regular.ttf",
        "/usr/share/fonts/truetype/noto/NotoSansBengali[wdth,wght].ttf",
    ]
    for font_path in font_candidates:
        if os.path.exists(font_path):
            try:
                title_data.font = bpy.data.fonts.load(font_path)
                break
            except Exception:
                pass

    scene = bpy.context.scene
    # Eevee is a genuine real-time 3D renderer and is practical on CPU-only runners.
    available_engines = scene.render.bl_rna.properties["engine"].enum_items.keys()
    if "BLENDER_EEVEE_NEXT" in available_engines:
        scene.render.engine = "BLENDER_EEVEE_NEXT"
        scene.eevee.taa_render_samples = 8
    elif "BLENDER_EEVEE" in available_engines:
        scene.render.engine = "BLENDER_EEVEE"
        scene.eevee.taa_render_samples = 8
    else:
        scene.render.engine = "CYCLES"
        scene.cycles.samples = 12
        scene.cycles.device = "CPU"

    scene.render.resolution_x = WIDTH
    scene.render.resolution_y = HEIGHT
    scene.render.resolution_percentage = 100
    scene.render.fps = FPS
    scene.frame_start = 1
    scene.frame_end = int(FPS * DURATION)
    scene.render.image_settings.color_mode = "RGB"
    scene.render.film_transparent = False
    scene.view_settings.view_transform = "Standard"
    scene.render.image_settings.file_format = "FFMPEG"
    scene.render.ffmpeg.format = "MPEG4"
    scene.render.ffmpeg.codec = "H264"
    scene.render.ffmpeg.constant_rate_factor = "MEDIUM"
    scene.render.ffmpeg.ffmpeg_preset = "GOOD"
    scene.render.threads_mode = "FIXED"
    scene.render.threads = min(4, max(1, os.cpu_count() or 2))
    scene.render.use_motion_blur = False

    # Continuous movement: characters bounce, wave, flap and react throughout.
    end_frame = 1 if smoke else int(FPS * DURATION)
    def key_location(obj, frame, loc):
        obj.location = loc
        obj.keyframe_insert(data_path="location", frame=frame)

    for frame in range(1, end_frame + 1, 8):
        t = frame / FPS
        bounce = max(0.0, math.sin(t * math.tau * 1.1)) * 0.12
        key_location(bunny, frame, (0.0, 0.0, bounce))
        key_location(bird, frame, (0.0, 0.0, 0.06 + max(0.0, math.sin(t * math.tau * 1.1 + 0.5)) * 0.15))
        bunny_head.rotation_euler[1] = math.sin(t * 2.0) * 0.07
        bunny_head.keyframe_insert(data_path="rotation_euler", frame=frame)
        bird_head.rotation_euler[1] = math.sin(t * 2.3 + 1.0) * 0.06
        bird_head.keyframe_insert(data_path="rotation_euler", frame=frame)
        for idx, arm in enumerate(bunny_arms):
            arm.rotation_euler[1] = math.sin(t * 5.0 + idx * math.pi) * 0.55
            arm.keyframe_insert(data_path="rotation_euler", frame=frame)
        for idx, leg in enumerate(bunny_legs):
            leg.rotation_euler[1] = math.sin(t * 6.0 + idx * math.pi) * 0.28
            leg.keyframe_insert(data_path="rotation_euler", frame=frame)
        for idx, wing in enumerate(wing_pivots):
            wing.rotation_euler[1] = math.sin(t * 10.0 + idx * math.pi) * 0.62
            wing.keyframe_insert(data_path="rotation_euler", frame=frame)
        for idx, balloon in enumerate(balloons):
            balloon.location.z = math.sin(t * 2.0 + idx) * 0.16
            balloon.location.x = [-2.2, -1.35, 1.45, 2.25][idx] + math.sin(t * 1.4 + idx) * 0.06
            balloon.keyframe_insert(data_path="location", frame=frame)

    scene.frame_set(1)
    output_path = Path(output).resolve()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    if smoke:
        scene.render.image_settings.file_format = "PNG"
        scene.render.resolution_percentage = 25
        scene.render.filepath = str(output_path)
        scene.frame_end = 1
        bpy.ops.render.render(write_still=True)
    else:
        scene.render.image_settings.file_format = "FFMPEG"
        scene.render.use_file_extension = True
        scene.render.filepath = str(output_path.with_suffix(""))
        bpy.ops.render.render(animation=True)

    # Blender may append a container extension depending on its build and
    # render settings. Normalize the actual movie file to the path expected
    # by the FFmpeg assembly workflow, rather than failing on a harmless
    # filename difference.
    candidates = [
        path for path in output_path.parent.glob(output_path.stem + "*")
        if path.is_file() and path.stat().st_size >= 10000
    ]
    if not output_path.exists() or output_path.stat().st_size < 10000:
        mp4_candidates = [path for path in candidates if path.suffix.lower() == ".mp4"]
        source = (mp4_candidates or candidates)
        if source:
            source = max(source, key=lambda path: path.stat().st_size)
            if source != output_path:
                source.replace(output_path)
    if not output_path.exists() or output_path.stat().st_size < 10000:
        listing = [
            (path.name, path.stat().st_size)
            for path in sorted(output_path.parent.glob(output_path.stem + "*"))
            if path.is_file()
        ]
        raise SystemExit(
            f"Render output missing/too small at {output_path}; "
            f"matching files: {listing}"
        )
    print(f"3D cartoon render completed: {output_path} ({output_path.stat().st_size} bytes)")

def main():
    args = parse_args()
    manifest_path = ROOT / "artifacts" / "manifest.json"
    if not manifest_path.exists():
        raise SystemExit("Audio manifest missing. Run make_audio.py first.")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    create_scene(manifest, args.output, args.smoke_test)

if __name__ == "__main__":
    main()
