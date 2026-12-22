"""Reusable procedural materials tuned for dark technical macro scenes."""

from __future__ import annotations

import bpy


PALETTE = {
    "background": (0.006, 0.018, 0.016, 1.0),
    "mat": (0.018, 0.075, 0.058, 1.0),
    "pcb": (0.035, 0.29, 0.19, 1.0),
    "pcb_edge": (0.015, 0.10, 0.07, 1.0),
    "copper": (0.86, 0.25, 0.055, 1.0),
    "gold": (0.95, 0.58, 0.12, 1.0),
    "graphite": (0.025, 0.038, 0.046, 1.0),
    "silicon": (0.10, 0.20, 0.26, 1.0),
    "silver": (0.52, 0.63, 0.65, 1.0),
    "cyan": (0.025, 0.75, 1.0, 1.0),
    "violet": (0.34, 0.18, 0.9, 1.0),
    "white": (0.72, 0.91, 0.88, 1.0),
}


def make_material(name: str, colour: tuple[float, float, float, float], metallic: float = 0.0,
                  roughness: float = 0.38, emission: float = 0.0, texture: bool = False):
    material = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    material.diffuse_color = colour
    material.use_nodes = True
    nodes = material.node_tree.nodes
    links = material.node_tree.links
    nodes.clear()
    output = nodes.new("ShaderNodeOutputMaterial")
    shader = nodes.new("ShaderNodeBsdfPrincipled")
    shader.inputs["Base Color"].default_value = colour
    shader.inputs["Metallic"].default_value = metallic
    shader.inputs["Roughness"].default_value = roughness
    if "Emission Color" in shader.inputs:
        shader.inputs["Emission Color"].default_value = colour
        shader.inputs["Emission Strength"].default_value = emission
    elif "Emission" in shader.inputs:
        shader.inputs["Emission"].default_value = colour
    links.new(shader.outputs["BSDF"], output.inputs["Surface"])
    if texture:
        noise = nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = 58.0
        noise.inputs["Detail"].default_value = 2.0
        bump = nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = 0.11
        bump.inputs["Distance"].default_value = 0.035
        links.new(noise.outputs["Fac"], bump.inputs["Height"])
        links.new(bump.outputs["Normal"], shader.inputs["Normal"])
    return material


def build_materials():
    result = {
        "background": make_material("AR • Carbon-green backdrop", PALETTE["background"], 0.12, 0.52),
        "mat": make_material("AR • Technical work mat", PALETTE["mat"], 0.05, 0.72, texture=True),
        "pcb": make_material("AR • Emerald PCB substrate", PALETTE["pcb"], 0.22, 0.34, texture=True),
        "pcb_edge": make_material("AR • PCB edge laminate", PALETTE["pcb_edge"], 0.18, 0.45),
        "copper": make_material("AR • Copper foil", PALETTE["copper"], 0.76, 0.27, texture=True),
        "gold": make_material("AR • Gold contacts", PALETTE["gold"], 0.88, 0.2),
        "graphite": make_material("AR • Graphite ceramic", PALETTE["graphite"], 0.45, 0.29),
        "silicon": make_material("AR • Silicon wafer", PALETTE["silicon"], 0.56, 0.24, texture=True),
        "silver": make_material("AR • Brushed metal", PALETTE["silver"], 0.83, 0.24),
        "cyan": make_material("AR • Signal cyan", PALETTE["cyan"], 0.12, 0.24, emission=3.5),
        "violet": make_material("AR • Data violet", PALETTE["violet"], 0.1, 0.25, emission=2.3),
        "white": make_material("AR • Signal ceramic", PALETTE["white"], 0.18, 0.32, emission=0.2),
    }
    return result
