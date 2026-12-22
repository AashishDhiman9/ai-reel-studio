"""Reusable, bevelled hardware, silicon, signal and mechanical object builders."""

from __future__ import annotations

import math

import bpy
from mathutils import Matrix, Vector


def _parent(obj, group):
    if group is not None:
        obj.parent = group
        obj.matrix_parent_inverse = Matrix.Identity(4)
    return obj


def empty_group(name: str, origin=(0.0, 0.0, 0.0)):
    group = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(group)
    group.location = origin
    return group


def box(name, dimensions, location, material, group=None, bevel=0.08):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=location)
    obj = bpy.context.object
    obj.name = name
    obj.dimensions = dimensions
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if bevel:
        modifier = obj.modifiers.new("Machined edge radii", "BEVEL")
        modifier.width = min(bevel, min(dimensions) * 0.42)
        modifier.segments = 3
        modifier.limit_method = "ANGLE"
        normal = obj.modifiers.new("Corner normals", "WEIGHTED_NORMAL")
        normal.keep_sharp = True
    obj.data.materials.append(material)
    obj.color = material.diffuse_color
    return _parent(obj, group)


def cylinder(name, radius, depth, location, material, group=None, vertices=32, rotation=None, bevel=0.025):
    bpy.ops.mesh.primitive_cylinder_add(vertices=vertices, radius=radius, depth=depth, location=location)
    obj = bpy.context.object
    obj.name = name
    if rotation is not None:
        obj.rotation_euler = rotation
    if bevel:
        modifier = obj.modifiers.new("Rounded machined rim", "BEVEL")
        modifier.width = min(bevel, depth * 0.35)
        modifier.segments = 2
        obj.modifiers.new("Corner normals", "WEIGHTED_NORMAL")
    obj.data.materials.append(material)
    return _parent(obj, group)


def sphere(name, radius, location, material, group=None, segments=20, rings=12):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=segments, ring_count=rings, radius=radius, location=location)
    obj = bpy.context.object
    obj.name = name
    obj.data.materials.append(material)
    for polygon in obj.data.polygons:
        polygon.use_smooth = True
    return _parent(obj, group)


def curve(name, points, material, group=None, width=0.025, cyclic=False):
    data = bpy.data.curves.new(name, "CURVE")
    data.dimensions = "3D"
    data.resolution_u = 2
    data.bevel_depth = width
    data.bevel_resolution = 2
    spline = data.splines.new("POLY")
    spline.points.add(len(points) - 1)
    for point, position in zip(spline.points, points):
        point.co = (*position, 1.0)
    spline.use_cyclic_u = cyclic
    obj = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(material)
    return _parent(obj, group)


def text_object(body, location, material, group=None, size=0.34, rotation=(math.radians(90), 0.0, 0.0)):
    bpy.ops.object.text_add(location=location, rotation=rotation)
    obj = bpy.context.object
    obj.name = "3D label • " + body[:28]
    obj.data.body = body
    obj.data.size = size
    obj.data.extrude = 0.008
    obj.data.bevel_depth = 0.002
    obj.data.align_x = "CENTER"
    obj.data.align_y = "CENTER"
    obj.data.materials.append(material)
    return _parent(obj, group)


def cylinder_between(name, start, end, radius, material, group=None):
    start_vector = Vector(start)
    end_vector = Vector(end)
    direction = end_vector - start_vector
    obj = cylinder(name, radius, direction.length, (start_vector + end_vector) * 0.5, material, group, vertices=12, bevel=0.01)
    obj.rotation_mode = "QUATERNION"
    obj.rotation_quaternion = direction.to_track_quat("Z", "Y")
    return obj


def build_processor(m, group, scale=1.0, location=(0.0, 0.0, 0.45)):
    x, y, z = location
    base = box("Laminated processor carrier", (2.7 * scale, 2.7 * scale, 0.28 * scale), (x, y, z), m["graphite"], group, 0.15 * scale)
    box("Silicon die • dark encapsulation", (2.15 * scale, 2.15 * scale, 0.28 * scale), (x, y, z + 0.24 * scale), m["silicon"], group, 0.11 * scale)
    box("Exposed silicon core", (1.52 * scale, 1.52 * scale, 0.08 * scale), (x, y, z + 0.42 * scale), m["graphite"], group, 0.055 * scale)
    box("Core highlight bevel", (1.24 * scale, 1.24 * scale, 0.025 * scale), (x, y, z + 0.477 * scale), m["violet"], group, 0.04 * scale)
    box("Core face", (1.08 * scale, 1.08 * scale, 0.03 * scale), (x, y, z + 0.5 * scale), m["graphite"], group, 0.035 * scale)
    for side in (-1, 1):
        for number in range(12):
            offset = (number - 5.5) * 0.19 * scale
            for axis in ("x", "y"):
                if axis == "x":
                    position = (x + offset, y + side * 1.39 * scale, z + 0.06 * scale)
                    dimensions = (0.085 * scale, 0.52 * scale, 0.12 * scale)
                else:
                    position = (x + side * 1.39 * scale, y + offset, z + 0.06 * scale)
                    dimensions = (0.52 * scale, 0.085 * scale, 0.12 * scale)
                box("Gold package contact", dimensions, position, m["gold"], group, 0.025 * scale)
    for row in range(5):
        for column in range(5):
            offset_x = (column - 2) * 0.2 * scale
            offset_y = (row - 2) * 0.2 * scale
            box("Processor micro-grid", (0.11 * scale, 0.035 * scale, 0.018 * scale),
                (x + offset_x, y + offset_y, z + 0.52 * scale), m["cyan"] if (row + column) % 3 == 0 else m["copper"], group, 0.006 * scale)
    return base


def build_phone(m, group):
    # Keep the opening hardware centered in a portrait composition. The
    # processor sits in front of the lower phone edge as the first visual cue
    # for the camera's move into the device.
    phone_x = 0.0
    phone_y = 0.88
    phone_z = 2.72
    box("Smartphone • precision graphite frame", (2.85, 0.34, 5.12), (phone_x, phone_y, phone_z), m["silver"], group, 0.24)
    box("Ceramic rear glass", (2.69, 0.12, 4.96), (phone_x, phone_y - 0.06, phone_z), m["graphite"], group, 0.19)
    box("Screen • sapphire dark glass", (2.51, 0.055, 4.68), (phone_x, phone_y - 0.14, phone_z), m["silicon"], group, 0.16)
    for row in range(4):
        width = 1.7 if row == 0 else 1.95
        z = 4.05 - row * 0.66
        box("Display interface light bar", (width, 0.025, 0.075), (phone_x, phone_y - 0.18, z), m["cyan"] if row == 0 else m["violet"], group, 0.025)
    for x in (-0.83, 0.0, 0.83):
        cylinder("Display app lens", 0.2, 0.03, (phone_x + x, phone_y - 0.18, 1.62), m["pcb"] if x else m["cyan"], group, 24)
    box("Speaker slot", (0.56, 0.045, 0.055), (phone_x, phone_y - 0.19, 4.95), m["silver"], group, 0.025)
    for x in (-0.95, 0.95):
        cylinder("Front camera glass", 0.105, 0.035, (phone_x + x, phone_y - 0.19, 4.98), m["graphite"], group, 24)
    for z in (0.72, 1.15, 1.58):
        curve("Phone-to-processor flex cable", [(phone_x + 1.2, phone_y - 0.13, z), (0.15, 0.22, z - 0.2), (0.65, -0.18, z - 0.27), (1.0, -0.28, z - 0.24)], m["gold"], group, 0.024)
    processor_group = empty_group("Processor Reveal Assembly")
    _parent(processor_group, group)
    processor_group.location = (0.0, 1.15, 0.0)
    processor_group.scale = (0.08, 0.08, 0.08)
    build_processor(m, processor_group, scale=0.42, location=(0.0, -0.3, 0.55))
    for x in (-0.82, 0.82):
        for z in (0.4, 1.0):
            box("Phone board component", (0.34, 0.38, 0.18), (x, -0.15, z), m["copper"], group, 0.045)


def build_wafer(m, group):
    cylinder("Silicon wafer • polished edge", 2.18, 0.2, (0.0, 0.0, 0.05), m["silicon"], group, vertices=96, bevel=0.045)
    cylinder("Wafer face", 2.03, 0.055, (0.0, 0.0, 0.16), m["silver"], group, vertices=96, bevel=0.015)
    for radius in (0.55, 1.12, 1.68):
        for angle_step in range(0, 360, 30):
            angle = math.radians(angle_step)
            point = (radius * math.cos(angle), radius * math.sin(angle), 0.2)
            box("Wafer reticle cell", (0.22, 0.22, 0.025), point, m["copper"] if angle_step % 60 else m["cyan"], group, 0.015)


def build_crystal(m, group):
    spacing = 0.82
    atoms = {}
    for layer in range(3):
        for row in range(4):
            for column in range(4):
                location = ((column - 1.5) * spacing, (row - 1.5) * spacing, 0.75 + layer * spacing)
                atom = sphere("Silicon lattice atom", 0.18, location, m["silver"] if (row + column + layer) % 3 else m["cyan"], group, 16, 10)
                atoms[(column, row, layer)] = atom
    for (column, row, layer), atom in atoms.items():
        start = atom.location
        for delta in ((1, 0, 0), (0, 1, 0), (0, 0, 1)):
            neighbour = atoms.get((column + delta[0], row + delta[1], layer + delta[2]))
            if neighbour:
                cylinder_between("Silicon covalent bond", start, neighbour.location, 0.034, m["cyan"], group)


def build_transistor(m, group):
    box("Transistor substrate", (4.6, 3.4, 0.42), (0.0, 0.0, 0.0), m["silicon"], group, 0.16)
    box("P-type source", (1.0, 2.4, 0.42), (-1.35, 0.0, 0.34), m["copper"], group, 0.11)
    box("N-type drain", (1.0, 2.4, 0.42), (1.35, 0.0, 0.34), m["gold"], group, 0.11)
    box("Channel • switching region", (1.55, 1.5, 0.19), (0.0, 0.0, 0.66), m["cyan"], group, 0.07)
    box("Gate oxide", (1.45, 1.72, 0.15), (0.0, 0.0, 0.91), m["graphite"], group, 0.07)
    box("Metal gate", (1.05, 1.32, 0.3), (0.0, 0.0, 1.13), m["silver"], group, 0.08)
    box("Gate top contact", (0.57, 0.72, 0.12), (0.0, 0.0, 1.34), m["gold"], group, 0.05)
    for x in (-1.35, 0.0, 1.35):
        cylinder("Transistor terminal", 0.13, 0.72, (x, -1.86, 0.42), m["gold"], group)
    curve("Current path through the channel", [(-1.8, 0.0, 0.72), (-0.8, 0.0, 0.72), (0.0, 0.0, 0.73), (0.8, 0.0, 0.72), (1.8, 0.0, 0.72)], m["cyan"], group, 0.045)


def build_signal(m, group):
    paths = [
        [(-2.7, -1.65, 0.25), (-1.9, -1.2, 0.25), (-1.0, -1.2, 0.25), (-0.4, -0.55, 0.25), (0.35, -0.55, 0.25), (1.0, 0.15, 0.25), (2.55, 0.15, 0.25)],
        [(-2.7, 1.55, 0.28), (-1.2, 1.55, 0.28), (-0.65, 0.9, 0.28), (0.65, 0.9, 0.28), (1.1, 1.4, 0.28), (2.55, 1.4, 0.28)],
        [(-2.5, 0.0, 0.31), (-1.55, 0.0, 0.31), (-1.1, 0.48, 0.31), (0.9, 0.48, 0.31), (1.4, -0.5, 0.31), (2.55, -0.5, 0.31)],
    ]
    pulses = []
    for index, points in enumerate(paths):
        curve("Copper signal trace", points, m["gold"], group, 0.045)
        curve("Signal light channel", points, m["cyan"], group, 0.018)
        pulse = sphere("Moving signal packet", 0.12, points[0], m["white"], group, 16, 10)
        pulse["route_points"] = [coordinate for point in points for coordinate in point]
        pulses.append(pulse)
    return pulses


def build_binary(m, group):
    bits = "010110100111001011010010101101001011"
    for index, bit in enumerate(bits):
        row, column = divmod(index, 6)
        x = (column - 2.5) * 0.69
        y = (row - 2.5) * 0.72
        z = 0.55 + 0.1 * math.sin(index * 1.7)
        material = m["cyan"] if bit == "1" else m["violet"]
        tile = box("Binary bit carrier", (0.52, 0.57, 0.12), (x, y, z), m["graphite"], group, 0.09)
        text_object(bit, (x, y - 0.02, z + 0.085), material, group, size=0.37)
    for level in range(4):
        curve("Data wave", [(-2.2, -2.6 + level * 1.7, 0.25), (-0.8, -2.7 + level * 1.7, 0.58), (0.65, -2.55 + level * 1.7, 0.25), (2.25, -2.65 + level * 1.7, 0.58)], m["cyan"], group, 0.021)


def build_sensor(m, group):
    cylinder("Sensor chassis", 1.15, 0.85, (0.0, 0.0, 0.4), m["graphite"], group, vertices=64, bevel=0.12)
    cylinder("Machined sensor ring", 0.83, 0.23, (0.0, 0.0, 0.88), m["silver"], group, vertices=64, bevel=0.06)
    cylinder("Optical lens", 0.58, 0.18, (0.0, 0.0, 1.05), m["violet"], group, vertices=64, bevel=0.05)
    cylinder("Lens aperture", 0.27, 0.07, (0.0, 0.0, 1.18), m["cyan"], group, vertices=48, bevel=0.02)
    for angle in range(0, 360, 45):
        a = math.radians(angle)
        cylinder("Sensor retaining screw", 0.1, 0.13, (math.cos(a) * 1.02, math.sin(a) * 1.02, 0.91), m["gold"], group, vertices=12)


def build_computer(m, group):
    box("Laptop lower chassis", (4.2, 2.9, 0.24), (0.0, 0.0, 0.14), m["silver"], group, 0.15)
    box("Laptop keyboard deck", (3.6, 1.75, 0.12), (0.0, -0.35, 0.31), m["graphite"], group, 0.07)
    for row in range(4):
        for column in range(12):
            box("Backlit key", (0.19, 0.17, 0.045), ((column - 5.5) * 0.27, -0.95 + row * 0.27, 0.39), m["pcb"] if (row + column) % 9 else m["cyan"], group, 0.025)
    box("Trackpad", (1.0, 0.62, 0.045), (0.0, 0.82, 0.39), m["silver"], group, 0.065)
    display = box("Laptop display shell", (4.18, 2.9, 0.2), (0.0, 1.35, 1.76), m["graphite"], group, 0.15)
    display.rotation_euler.x = math.radians(-12)
    panel = box("Laptop screen", (3.83, 2.53, 0.035), (0.0, 1.35, 1.87), m["silicon"], group, 0.06)
    panel.rotation_euler.x = math.radians(-12)
    for row in range(6):
        curve("Monitor data waveform", [(-1.5, 2.25 - row * 0.34, 1.92), (-0.6, 2.25 - row * 0.34, 2.12), (0.25, 2.25 - row * 0.34, 1.92), (1.45, 2.25 - row * 0.34, 2.0)], m["cyan"] if row % 2 else m["violet"], group, 0.014)


def build_robot(m, group):
    box("Robotic foot", (3.2, 2.5, 0.3), (0.0, 0.0, 0.15), m["graphite"], group, 0.14)
    cylinder("Servo base", 0.75, 0.55, (0.0, 0.0, 0.58), m["gold"], group)
    cylinder("Shoulder joint", 0.55, 0.5, (0.0, 0.0, 1.05), m["silver"], group, rotation=(math.radians(90), 0.0, 0.0))
    beam = box("Robotic upper arm", (0.58, 2.65, 0.48), (0.0, 1.0, 1.35), m["copper"], group, 0.12)
    beam.rotation_euler.x = math.radians(-28)
    cylinder("Wrist bearing", 0.4, 0.5, (0.0, 2.05, 2.05), m["graphite"], group, rotation=(math.radians(90), 0.0, 0.0))
    box("Tool head", (0.8, 0.42, 0.55), (0.0, 2.4, 2.25), m["cyan"], group, 0.11)


def build_mechanical(m, group):
    for x, radius in ((-1.0, 1.0), (1.0, 0.72)):
        cylinder("Precision gear body", radius, 0.38, (x, 0.0, 0.55), m["graphite"], group, vertices=48, bevel=0.07)
        cylinder("Gear hub", radius * 0.34, 0.42, (x, 0.0, 0.59), m["gold"], group, vertices=32, bevel=0.04)
        for tooth in range(12):
            angle = tooth * math.tau / 12
            point = (x + math.cos(angle) * radius * 0.89, math.sin(angle) * radius * 0.89, 0.57)
            box("Gear tooth", (0.24, 0.2, 0.34), point, m["silver"], group, 0.04)


def build_generic(m, group):
    box("Precision object • lower housing", (3.2, 2.8, 0.45), (0.0, 0.0, 0.25), m["graphite"], group, 0.18)
    box("Machined top assembly", (2.1, 1.8, 0.72), (0.0, 0.0, 0.83), m["copper"], group, 0.14)
    for index in range(8):
        angle = index * math.tau / 8
        cylinder("Precision fastener", 0.12, 0.08, (math.cos(angle) * 1.35, math.sin(angle) * 1.15, 0.52), m["gold"], group, vertices=16)


BUILDERS = {
    "smartphone": build_phone,
    "computer": build_computer,
    "board": build_signal,
    "processor": build_processor,
    "silicon": build_wafer,
    "crystal": build_crystal,
    "transistor": build_transistor,
    "signal": build_signal,
    "binary": build_binary,
    "chip": build_processor,
    "sensor": build_sensor,
    "robot": build_robot,
    "mechanical": build_mechanical,
    "generic": build_generic,
}


def build_planned_object(m, plan: dict, visual_type: str, station_index: int):
    location = plan.get("position", [0.0, 0.0, 0.0])
    group = empty_group(f"Beat {station_index + 1:02d} • {plan.get('kind', visual_type)}", (station_index * 6.15, 0.0, 0.0))
    group.location.x += float(location[0])
    group.location.y += float(location[1])
    group.location.z += float(location[2])
    builder = BUILDERS.get(plan.get("kind", visual_type), BUILDERS["generic"])
    scale = float(plan.get("scale", 1.0))
    if builder is build_processor:
        builder(m, group, scale=scale)
    elif builder is build_signal:
        builder(m, group)
    else:
        builder(m, group)
    group.scale = (scale, scale, scale)
    group["scene_motion"] = plan.get("motion", "idle")
    return group

