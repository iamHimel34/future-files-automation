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
FPS_BY_QUALITY = {"preview": 20, "final": 24}
RESOLUTION_BY_QUALITY = {"preview": (480, 854), "final": (720, 1280)}
SAMPLES_BY_QUALITY = {"preview": 8, "final": 20}


def arguments():
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    parser = argparse.ArgumentParser(description="Render the Midnight Museum in Blender.")
    parser.add_argument("--story", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--quality", choices=("preview", "final"), default="preview")
    parser.add_argument("--smoke-test", action="store_true", help="Render one low-resolution still to test the Blender scene.")
    return parser.parse_args(argv)


def material(name, color, metallic=0.0, roughness=0.55, emission=None, strength=0.0):
    mat = bpy.data.materials.new(name=name)
    mat.diffuse_color = (*color, 1.0)
    mat.use_nodes = True
    shader = mat.node_tree.nodes.get("Principled BSDF")
    if shader:
        shader.inputs["Base Color"].default_value = (*color, 1.0)
        shader.inputs["Metallic"].default_value = metallic
        shader.inputs["Roughness"].default_value = roughness
        if emission is not None:
            emission_socket = shader.inputs.get("Emission Color") or shader.inputs.get("Emission")
            if emission_socket:
                emission_socket.default_value = (*emission, 1.0)
            strength_socket = shader.inputs.get("Emission Strength")
            if strength_socket:
                strength_socket.default_value = strength
    return mat


def assign(obj, mat):
    if mat:
        obj.data.materials.append(mat)
    return obj


def smooth(obj):
    if obj.type == "MESH":
        for polygon in obj.data.polygons:
            polygon.use_smooth = True
    return obj


def bevel(obj, width=0.06, segments=3):
    modifier = obj.modifiers.new("Soft manufactured edges", "BEVEL")
    modifier.width = width
    modifier.segments = segments
    obj.modifiers.new("Weighted corner normals", "WEIGHTED_NORMAL")
    return obj


def cube(name, location, dimensions, mat, edge=0.04):
    bpy.ops.mesh.primitive_cube_add(size=1, location=location)
    obj = bpy.context.object
    obj.name = name
    obj.dimensions = dimensions
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    assign(obj, mat)
    if edge:
        bevel(obj, min(edge, min(dimensions) * 0.22), 3)
    return obj


def sphere(name, location, scale, mat, segments=24):
    bpy.ops.mesh.primitive_uv_sphere_add(
        segments=segments, ring_count=max(12, segments // 2), radius=1, location=location
    )
    obj = bpy.context.object
    obj.name = name
    obj.scale = scale
    assign(obj, mat)
    smooth(obj)
    return obj


def cylinder(name, location, radius, depth, mat, rotation=(0, 0, 0), vertices=32):
    bpy.ops.mesh.primitive_cylinder_add(
        vertices=vertices, radius=radius, depth=depth, location=location, rotation=rotation
    )
    obj = bpy.context.object
    obj.name = name
    assign(obj, mat)
    bevel(obj, min(0.025, radius * 0.18), 2)
    return smooth(obj)


def torus(name, location, major, minor, mat, rotation=(0, 0, 0)):
    bpy.ops.mesh.primitive_torus_add(
        major_radius=major, minor_radius=minor, major_segments=40, minor_segments=10,
        location=location, rotation=rotation
    )
    obj = bpy.context.object
    obj.name = name
    assign(obj, mat)
    return smooth(obj)


def cone(name, location, radius, depth, mat, rotation=(0, 0, 0)):
    bpy.ops.mesh.primitive_cone_add(
        vertices=24, radius1=radius, radius2=0.025, depth=depth,
        location=location, rotation=rotation
    )
    obj = bpy.context.object
    obj.name = name
    assign(obj, mat)
    bevel(obj, 0.025, 2)
    return smooth(obj)


def make_empty(name, location=(0, 0, 0)):
    obj = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(obj)
    obj.location = location
    return obj


def parent_keep_transform(obj, parent):
    world_matrix = obj.matrix_world.copy()
    obj.parent = parent
    obj.matrix_world = world_matrix


def animate_location(obj, frame_a, frame_b, start, finish):
    obj.location = start
    obj.keyframe_insert(data_path="location", frame=frame_a)
    obj.location = finish
    obj.keyframe_insert(data_path="location", frame=frame_b)


def look_at(obj, target):
    direction = Vector(target) - obj.location
    obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()


def curve_line(name, points, mat, bevel_depth=0.025):
    curve = bpy.data.curves.new(name, "CURVE")
    curve.dimensions = "3D"
    curve.bevel_depth = bevel_depth
    curve.bevel_resolution = 3
    spline = curve.splines.new("POLY")
    spline.points.add(len(points) - 1)
    for point, coordinate in zip(spline.points, points):
        point.co = (*coordinate, 1)
    obj = bpy.data.objects.new(name, curve)
    bpy.context.collection.objects.link(obj)
    assign(obj, mat)
    return obj


def create_hero(mats):
    root = make_empty("CHARACTER - RUHAN")
    parts = []

    def add(obj):
        parent_keep_transform(obj, root)
        parts.append(obj)
        return obj

    add(sphere("Ruhan - rounded jacket body", (-0.55, 0.03, 1.02), (0.43, 0.31, 0.62), mats["teal"]))
    add(sphere("Ruhan - head", (-0.55, -0.025, 1.88), (0.37, 0.32, 0.40), mats["skin"]))
    add(sphere("Ruhan - hair cap", (-0.55, 0.005, 2.16), (0.385, 0.33, 0.20), mats["hair"]))
    for dx, dz, size in [
        (-0.26, 2.12, 0.13), (-0.12, 2.23, 0.14), (0.02, 2.25, 0.13),
        (0.18, 2.19, 0.14), (0.27, 2.10, 0.11), (-0.34, 1.99, 0.10),
    ]:
        add(sphere("Ruhan - sculpted hair curl", (-0.55 + dx, -0.12, dz), (size, size, size), mats["hair"], 18))

    # Eyes, pupils, brows and nose face the front camera on the negative Y axis.
    for dx in (-0.135, 0.135):
        add(sphere("Ruhan - eye white", (-0.55 + dx, -0.314, 1.91), (0.071, 0.038, 0.085), mats["white"], 20))
        add(sphere("Ruhan - pupil", (-0.55 + dx, -0.349, 1.91), (0.032, 0.022, 0.044), mats["dark"], 16))
        add(sphere("Ruhan - eyebrow", (-0.55 + dx, -0.322, 2.045), (0.085, 0.025, 0.025), mats["hair"], 16))
    add(sphere("Ruhan - nose", (-0.55, -0.365, 1.82), (0.045, 0.035, 0.04), mats["skin"], 16))
    add(sphere("Ruhan - smile", (-0.55, -0.352, 1.735), (0.075, 0.022, 0.024), mats["dark"], 16))

    # Mustard scarf and a simple seam detail make the silhouette readable.
    scarf = torus("Ruhan - mustard scarf", (-0.55, -0.015, 1.54), 0.235, 0.075, mats["gold"])
    scarf.scale = (1.0, 0.72, 0.72)
    add(scarf)
    add(cube("Ruhan - scarf tail", (-0.40, -0.22, 1.39), (0.13, 0.07, 0.42), mats["gold"], 0.035))

    # Arms are separate pieces so the animator can keyframe clear gestures.
    arms = []
    hands = []
    for side in (-1, 1):
        arm = cylinder(
            f"Ruhan - arm {side}", (-0.55 + side * 0.48, 0.015, 1.29),
            0.115, 0.66, mats["teal"], rotation=(0, side * math.radians(9), side * math.radians(9))
        )
        add(arm)
        hand = sphere(
            f"Ruhan - hand {side}", (-0.55 + side * 0.53, -0.015, 0.96),
            (0.12, 0.12, 0.12), mats["skin"], 18
        )
        add(hand)
        arms.append(arm)
        hands.append(hand)

    legs = []
    for side in (-1, 1):
        leg = cylinder(
            f"Ruhan - trouser leg {side}", (-0.55 + side * 0.17, 0.04, 0.43),
            0.13, 0.53, mats["trouser"], vertices=24
        )
        add(leg)
        add(cube(
            f"Ruhan - boot {side}", (-0.55 + side * 0.18, -0.10, 0.15),
            (0.30, 0.43, 0.18), mats["boot"], 0.055
        ))
        legs.append(leg)

    return root, arms, legs


def create_tikki(mats):
    root = make_empty("CHARACTER - TIKKI")
    parts = []

    def add(obj):
        parent_keep_transform(obj, root)
        parts.append(obj)
        return obj

    add(sphere("Tikki - copper body", (0.88, 0.02, 1.28), (0.36, 0.29, 0.34), mats["copper"]))
    add(sphere("Tikki - fox head", (0.88, -0.015, 1.58), (0.34, 0.29, 0.31), mats["copper"]))
    add(cone("Tikki - left ear", (0.68, 0.00, 1.91), 0.17, 0.48, mats["copper"], rotation=(0, -0.18, 0)))
    add(cone("Tikki - right ear", (1.08, 0.00, 1.91), 0.17, 0.48, mats["copper"], rotation=(0, 0.18, 0)))

    # The circular clock panel is a real 3D object, not a flat reference image.
    add(cylinder("Tikki - ivory clock chest", (0.88, -0.278, 1.31), 0.205, 0.055, mats["ivory"], rotation=(math.pi / 2, 0, 0)))
    add(torus("Tikki - brass clock rim", (0.88, -0.316, 1.31), 0.19, 0.025, mats["gold"], rotation=(math.pi / 2, 0, 0)))
    add(cylinder("Tikki - clock pivot", (0.88, -0.35, 1.31), 0.028, 0.018, mats["dark"], rotation=(math.pi / 2, 0, 0)))
    add(sphere("Tikki - left cyan eye", (0.755, -0.272, 1.61), (0.052, 0.033, 0.062), mats["cyan"], 16))
    add(sphere("Tikki - right cyan eye", (1.005, -0.272, 1.61), (0.052, 0.033, 0.062), mats["cyan"], 16))
    add(sphere("Tikki - nose", (0.88, -0.31, 1.51), (0.05, 0.035, 0.034), mats["dark"], 16))
    tail = torus("Tikki - curled brass tail", (1.20, 0.14, 1.31), 0.17, 0.065, mats["gold"], rotation=(math.pi / 2, 0.25, 0))
    add(tail)
    add(cylinder("Tikki - tiny foot left", (0.73, 0.0, 0.99), 0.09, 0.18, mats["copper"]))
    add(cylinder("Tikki - tiny foot right", (1.03, 0.0, 0.99), 0.09, 0.18, mats["copper"]))
    return root, tail


def create_watch(mats):
    base = cube("Artifact pedestal", (0.62, 0.18, 0.42), (1.25, 0.95, 0.82), mats["pedestal"], 0.12)
    top = cube("Artifact pedestal gold trim", (0.62, 0.18, 0.86), (1.35, 1.02, 0.10), mats["gold"], 0.035)
    watch_root = make_empty("Artifact - the tomorrow watch")
    parts = []

    def add(obj):
        parent_keep_transform(obj, watch_root)
        parts.append(obj)
        return obj

    add(sphere("Watch - enamel face", (0.62, -0.20, 1.36), (0.43, 0.13, 0.43), mats["ivory"], 32))
    add(torus("Watch - brass rim", (0.62, -0.31, 1.36), 0.405, 0.065, mats["gold"], rotation=(math.pi / 2, 0, 0)))
    add(torus("Watch - inner rim", (0.62, -0.333, 1.36), 0.325, 0.014, mats["copper"], rotation=(math.pi / 2, 0, 0)))
    hand = cube("Watch - moving minute hand", (0.62, -0.365, 1.48), (0.035, 0.025, 0.26), mats["dark"], 0.01)
    add(hand)
    add(cube("Watch - short hour hand", (0.70, -0.37, 1.34), (0.18, 0.025, 0.035), mats["dark"], 0.01))
    add(sphere("Watch - center pin", (0.62, -0.39, 1.36), (0.045, 0.025, 0.045), mats["gold"], 16))
    add(torus("Watch - top loop", (0.62, -0.20, 1.82), 0.12, 0.035, mats["gold"], rotation=(math.pi / 2, 0, 0)))
    return watch_root, hand


def build_environment(mats):
    cube("Midnight Museum - polished floor", (0, 1.1, -0.16), (14, 13, 0.30), mats["floor"], 0.06)
    cube("Midnight Museum - rear wall", (0, 3.35, 2.9), (12, 0.32, 6.2), mats["wall"], 0.06)

    # Tall brass-edged display bays create a recognizable recurring museum set.
    for x in (-4.0, -2.25, 2.55, 4.15):
        cylinder(
            "Museum - fluted column", (x, 2.95, 2.5), 0.17, 5.0, mats["gold"],
            vertices=20
        )
        cylinder(
            "Museum - column base", (x, 2.95, 0.12), 0.29, 0.24, mats["dark_gold"],
            vertices=24
        )
        cylinder(
            "Museum - column capital", (x, 2.95, 4.96), 0.28, 0.22, mats["dark_gold"],
            vertices=24
        )

    for x in (-2.8, 2.9):
        torus(
            "Museum - glowing display arch", (x, 3.12, 3.0), 1.05, 0.055,
            mats["cyan"], rotation=(math.pi / 2, 0, 0)
        )
        cube("Museum - arch lower display", (x, 3.10, 1.4), (1.72, 0.08, 2.25), mats["wall"], 0.03)

    for x in (-4.2, 4.2):
        cube("Museum - side balcony", (x, 2.6, 3.9), (1.2, 0.6, 0.12), mats["dark_gold"], 0.04)

    cube("Museum - front step", (0, -0.45, -0.02), (5.8, 1.1, 0.18), mats["dark_gold"], 0.06)
    for x in (-2.4, 2.4):
        cube("Museum - step inlay", (x, -0.48, 0.09), (0.55, 0.12, 0.025), mats["gold"], 0.01)

    # A large suspended ring and clockwork details establish the story's visual motif.
    torus("Museum - suspended celestial ring", (0, 2.15, 5.1), 1.05, 0.035, mats["gold"], rotation=(0.55, 0, 0))
    for index in range(8):
        angle = math.tau * index / 8
        sphere(
            "Museum - ring light",
            (math.cos(angle) * 1.05, 2.10, 5.1 + math.sin(angle) * 1.05),
            (0.055, 0.055, 0.055), mats["amber"], 12
        )


def create_lights():
    world = bpy.context.scene.world
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.025, 0.04, 0.09, 1)
    world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.26

    def area(name, location, color, power, size, target):
        light_data = bpy.data.lights.new(name, type="AREA")
        light_data.energy = power
        light_data.shape = "DISK"
        light_data.size = size
        light_data.color = color
        obj = bpy.data.objects.new(name, light_data)
        bpy.context.collection.objects.link(obj)
        obj.location = location
        look_at(obj, target)
        return obj

    area("Key - warm museum softbox", (-4.5, -4.0, 7.0), (1.0, 0.73, 0.48), 950, 5.5, (0, 0, 1.4))
    area("Fill - cool blue softbox", (4.0, -3.2, 4.8), (0.34, 0.70, 1.0), 680, 4.0, (0, 0, 1.4))
    area("Rim - amber backlight", (0.0, 2.0, 6.0), (1.0, 0.45, 0.17), 1100, 3.5, (0, 0, 1.6))
    area("Floor - gentle frontal fill", (0.0, -5.0, 1.1), (0.62, 0.80, 1.0), 220, 3.0, (0, 0, 1.1))


def animate_scene(story, hero, arms, legs, tikki, tail, watch_root, watch_hand, camera, target_empty, fps):
    cursor = 1
    camera_shots = [
        ((0.0, -9.5, 3.1), (0.0, 0.3, 1.65)),
        ((-0.75, -8.2, 2.85), (-0.15, 0.25, 1.55)),
        ((0.65, -8.4, 2.9), (0.2, 0.15, 1.55)),
        ((0.0, -9.0, 3.35), (0.0, 0.3, 1.65)),
        ((0.6, -8.0, 2.8), (0.25, 0.2, 1.55)),
        ((-0.15, -8.9, 3.0), (0.0, 0.25, 1.6)),
    ]

    for index, scene_data in enumerate(story["scenes"]):
        duration = max(1.0, float(scene_data["duration_seconds"]))
        frames = max(24, int(round(duration * fps)))
        start = cursor
        middle = start + max(1, frames // 2)
        end = start + frames
        action = scene_data["action"]

        # Character animation is keyed per beat. The same model is reused in every episode.
        hero_start = (0.0, 0.0, 0.0)
        hero_end = (0.0, 0.0, 0.0)
        if action == "walk":
            hero_end = (0.31, 0.0, 0.0)
        elif action == "celebrate":
            hero_end = (0.0, 0.0, 0.12)
        animate_location(hero, start, end, hero_start, hero_end)

        for side, arm in zip((-1, 1), arms):
            arm.rotation_euler = (0, side * math.radians(8), side * math.radians(7))
            arm.keyframe_insert(data_path="rotation_euler", frame=start)
            if action in ("point", "activate", "celebrate"):
                arm.rotation_euler = (math.radians(-24), side * math.radians(10), side * math.radians(36))
            elif action == "surprised":
                arm.rotation_euler = (math.radians(-12), side * math.radians(5), side * math.radians(23))
            else:
                arm.rotation_euler = (math.radians(3), side * math.radians(8), side * math.radians(8))
            arm.keyframe_insert(data_path="rotation_euler", frame=middle)
            arm.keyframe_insert(data_path="rotation_euler", frame=end)

        for leg in legs:
            leg.rotation_euler = (0, 0, 0)
            leg.keyframe_insert(data_path="rotation_euler", frame=start)
            leg.rotation_euler = (math.radians(12 if action == "walk" else 0), 0, 0)
            leg.keyframe_insert(data_path="rotation_euler", frame=middle)
            leg.rotation_euler = (0, 0, 0)
            leg.keyframe_insert(data_path="rotation_euler", frame=end)

        animate_location(tikki, start, end, (0.0, 0.0, 0.0), (0.0, 0.0, 0.15 if index % 2 == 0 else 0.06))
        tail.rotation_euler = (math.pi / 2, 0.25, 0)
        tail.keyframe_insert(data_path="rotation_euler", frame=start)
        tail.rotation_euler = (math.pi / 2, 0.25, 0.65)
        tail.keyframe_insert(data_path="rotation_euler", frame=middle)
        tail.rotation_euler = (math.pi / 2, 0.25, 0)
        tail.keyframe_insert(data_path="rotation_euler", frame=end)

        watch_root.rotation_euler = (0, 0, 0)
        watch_root.location = (0, 0, 0)
        watch_root.keyframe_insert(data_path="rotation_euler", frame=start)
        watch_root.location = (0, 0, 0.0)
        watch_root.keyframe_insert(data_path="location", frame=start)
        watch_root.location = (0, 0, 0.10 if action == "activate" else 0.035)
        watch_root.rotation_euler = (0, 0, math.radians(8 if index % 2 == 0 else -8))
        watch_root.keyframe_insert(data_path="location", frame=middle)
        watch_root.keyframe_insert(data_path="rotation_euler", frame=middle)
        watch_root.location = (0, 0, 0.0)
        watch_root.rotation_euler = (0, 0, 0)
        watch_root.keyframe_insert(data_path="location", frame=end)
        watch_root.keyframe_insert(data_path="rotation_euler", frame=end)

        watch_hand.rotation_euler = (0, 0, math.radians(index * 72))
        watch_hand.keyframe_insert(data_path="rotation_euler", frame=start)
        watch_hand.rotation_euler = (0, 0, math.radians(index * 72 - 105))
        watch_hand.keyframe_insert(data_path="rotation_euler", frame=end)

        shot_start, shot_target = camera_shots[index % len(camera_shots)]
        shot_finish = (shot_start[0] * 0.96, shot_start[1] + 0.35, shot_start[2] + 0.06)
        camera.location = shot_start
        look_at(camera, shot_target)
        camera.keyframe_insert(data_path="location", frame=start)
        camera.keyframe_insert(data_path="rotation_euler", frame=start)
        camera.location = shot_finish
        look_at(camera, (shot_target[0], shot_target[1], shot_target[2] + 0.025))
        camera.keyframe_insert(data_path="location", frame=end)
        camera.keyframe_insert(data_path="rotation_euler", frame=end)

        cursor = end + 1

    return cursor - 1


def create_camera():
    camera_data = bpy.data.cameras.new("Midnight Museum - cinematic camera")
    camera = bpy.data.objects.new("Midnight Museum - cinematic camera", camera_data)
    bpy.context.collection.objects.link(camera)
    camera.data.lens = 40
    camera.data.dof.use_dof = True
    camera.data.dof.aperture_fstop = 5.6
    bpy.context.scene.camera = camera
    return camera


def create_particles(mats, frame_end):
    randomizer = random.Random(42)
    for index in range(34):
        x = randomizer.uniform(-3.4, 3.4)
        y = randomizer.uniform(-0.2, 2.8)
        z = randomizer.uniform(0.4, 4.8)
        radius = randomizer.uniform(0.018, 0.045)
        particle = sphere(
            f"Atmosphere - floating light {index:02}",
            (x, y, z),
            (radius, radius, radius),
            mats["amber"] if index % 3 else mats["cyan"],
            12,
        )
        particle.location.z = z - 0.13
        particle.keyframe_insert(data_path="location", frame=1)
        particle.location.z = z + 0.13
        particle.keyframe_insert(data_path="location", frame=max(2, frame_end))
        particle.hide_render = False


def setup_render(quality, output, frame_end, fps):
    scene = bpy.context.scene
    # Eevee is a real-time 3D renderer and is substantially faster than
    # Cycles on GitHub's CPU-only runners. Keep the complete 3D scene,
    # physically based materials, lights, shadows and camera animation.
    scene.render.engine = "BLENDER_EEVEE_NEXT"
    scene.eevee.taa_render_samples = 12 if quality == "preview" else 24
    scene.render.threads_mode = "FIXED"
    scene.render.threads = max(1, min(4, os.cpu_count() or 2))
    scene.render.resolution_x, scene.render.resolution_y = RESOLUTION_BY_QUALITY[quality]
    scene.render.resolution_percentage = 100
    scene.render.fps = fps
    scene.render.fps_base = 1.0
    scene.frame_start = 1
    scene.frame_end = frame_end
    # Blender 5 separates image and video media types. Select VIDEO first
    # so the FFMPEG output format becomes available.
    if bpy.app.version >= (5, 0, 0):
        scene.render.image_settings.media_type = "VIDEO"
    scene.render.image_settings.file_format = "FFMPEG"
    scene.render.ffmpeg.format = "MPEG4"
    scene.render.ffmpeg.codec = "H264"
    scene.render.ffmpeg.constant_rate_factor = "MEDIUM"
    scene.render.ffmpeg.ffmpeg_preset = "GOOD"
    scene.render.filepath = str(output)
    scene.render.use_file_extension = True
    scene.view_settings.view_transform = "AgX" if "AgX" in scene.view_settings.bl_rna.properties["view_transform"].enum_items.keys() else "Standard"
    scene.render.film_transparent = False
    scene.render.image_settings.color_mode = "RGB"
    # Motion blur and depth of field add substantial CPU cost and are not
    # required for this stylized animated short.
    scene.render.use_motion_blur = False
    scene.camera.data.dof.use_dof = False
    scene.render.image_settings.color_depth = "8"


def create_materials():
    return {
        "floor": material("Midnight navy stone", (0.018, 0.035, 0.075), roughness=0.34),
        "wall": material("Blue-black museum walls", (0.028, 0.055, 0.11), roughness=0.68),
        "teal": material("Ruhan teal jacket", (0.035, 0.24, 0.28), roughness=0.48),
        "skin": material("Warm skin", (0.76, 0.43, 0.25), roughness=0.62),
        "hair": material("Deep brown hair", (0.045, 0.022, 0.018), roughness=0.72),
        "gold": material("Warm polished brass", (0.78, 0.42, 0.10), metallic=0.76, roughness=0.26),
        "dark_gold": material("Antique brass", (0.26, 0.13, 0.045), metallic=0.68, roughness=0.34),
        "copper": material("Tikki copper enamel", (0.72, 0.23, 0.075), metallic=0.58, roughness=0.31),
        "ivory": material("Warm ivory", (0.90, 0.80, 0.61), roughness=0.34),
        "cyan": material("Cyan glow", (0.045, 0.48, 0.78), metallic=0.12, roughness=0.25, emission=(0.04, 0.54, 1.0), strength=1.6),
        "amber": material("Amber glow", (0.96, 0.46, 0.09), roughness=0.28, emission=(1.0, 0.31, 0.045), strength=1.2),
        "white": material("Eye white", (0.96, 0.93, 0.84), roughness=0.35),
        "dark": material("Deep ink", (0.018, 0.022, 0.032), roughness=0.32),
        "trouser": material("Charcoal trousers", (0.075, 0.085, 0.12), roughness=0.64),
        "boot": material("Brown boots", (0.16, 0.075, 0.036), roughness=0.50),
        "pedestal": material("Velvet display plinth", (0.065, 0.08, 0.13), roughness=0.38),
    }


def main():
    args = arguments()
    story_path = Path(args.story).resolve()
    output_path = Path(args.output).resolve()
    story = json.loads(story_path.read_text(encoding="utf-8"))
    if len(story.get("scenes", [])) != 6:
        raise SystemExit("Blender renderer expects exactly six scenes.")
    for scene_data in story["scenes"]:
        if args.smoke_test:
            scene_data["duration_seconds"] = 0.5
        elif not scene_data.get("duration_seconds"):
            raise SystemExit("Run render_audio.py before Blender; scene timings are missing.")

    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    for datablocks in (bpy.data.meshes, bpy.data.curves, bpy.data.materials, bpy.data.cameras, bpy.data.lights):
        for block in list(datablocks):
            if block.users == 0:
                datablocks.remove(block)

    mats = create_materials()
    build_environment(mats)
    hero, arms, legs = create_hero(mats)
    tikki, tail = create_tikki(mats)
    watch, watch_hand = create_watch(mats)
    create_lights()
    camera = create_camera()
    target_empty = make_empty("Camera focus target", (0, 0, 1.6))
    camera.data.dof.focus_object = target_empty
    camera.data.dof.aperture_fstop = 8.0

    fps = FPS_BY_QUALITY[args.quality]
    frame_end = animate_scene(
        story, hero, arms, legs, tikki, tail, watch, watch_hand,
        camera, target_empty, fps
    )
    create_particles(mats, frame_end)
    setup_render(args.quality, output_path, frame_end, fps)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    bpy.context.scene.frame_set(1)
    print(
        f"Rendering {story.get('title', 'Midnight Museum')} | "
        f"{args.quality} | {fps} fps | {frame_end} frames | "
        f"Eevee real-time, {bpy.context.scene.eevee.taa_render_samples} samples"
    )
    if args.smoke_test:
        scene = bpy.context.scene
        # Switch the output back to still-image mode for this one-frame test.
        if bpy.app.version >= (5, 0, 0):
            scene.render.image_settings.media_type = "IMAGE"
        scene.render.image_settings.file_format = "PNG"
        scene.render.use_file_extension = False
        scene.render.resolution_percentage = 50
        scene.render.use_motion_blur = False
        scene.frame_end = 1
        bpy.ops.render.render(write_still=True)
        if not output_path.exists() or output_path.stat().st_size < 10_000:
            raise SystemExit("Blender smoke test did not produce a valid still image.")
        print(f"Blender scene smoke test passed: {output_path} ({output_path.stat().st_size} bytes)")
        return
    bpy.ops.render.render(animation=True)
    if not output_path.exists() or output_path.stat().st_size < 100_000:
        raise SystemExit("Blender did not create a valid rendered video.")
    print(f"Rendered silent 3D animation: {output_path} ({output_path.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
