"""Export the public Blender scene for the browser without modifying the .blend."""
import json
from math import cos, pi, sin
from pathlib import Path
from random import Random

import bmesh
import bpy
from mathutils import Matrix

OUTPUT = Path(__file__).resolve().parents[1] / "docs" / "models" / "campus.raw.glb"


def tree_variant(index):
    """Use a handful of foliage clusters per tree to keep mobile rendering light."""
    rng = Random(780 + index)
    mesh = bpy.data.meshes.new(f"Web tree {index}")
    names = ["Bark", "Leaf | 0", "Leaf | 1", "Leaf | 2", "Leaf | 3"]
    for name in names:
        mesh.materials.append(bpy.data.materials[name])
    builder = bmesh.new()
    height = 4.5 + index * .32
    trunk = bmesh.ops.create_cone(
        builder, cap_ends=True, cap_tris=False, segments=7, radius1=.16, radius2=.065,
        depth=height, matrix=Matrix.Translation((0, 0, height / 2)),
    )
    for vertex in trunk["verts"]:
        for face in vertex.link_faces:
            face.material_index = 0
    for branch in range(12):
        angle = branch * 2.4
        radius = 1.57 * sin(pi * ((branch + 1) / 14))
        size = rng.uniform(.69, 1.21)
        offset = Matrix.Translation((radius * cos(angle), radius * sin(angle), 2.4 + branch * .295))
        scale = Matrix.Diagonal((size * 1.24, size, size * .93, 1))
        foliage = bmesh.ops.create_icosphere(builder, subdivisions=2, radius=1, matrix=offset @ scale)
        for vertex in foliage["verts"]:
            for face in vertex.link_faces:
                face.material_index = 1 + branch % 4
                face.smooth = True
    builder.to_mesh(mesh)
    builder.free()
    return mesh


def walls_at_eye_level(obj, eye_height=1.72):
    """Slice the exterior meshes horizontally and convert Blender XY to glTF XZ."""
    transform = obj.matrix_world
    points = [transform @ vertex.co for vertex in obj.data.vertices]
    for face in obj.data.polygons:
        vertices = [points[index] for index in face.vertices]
        cut = []
        for a, b in zip(vertices, vertices[1:] + vertices[:1]):
            if (a.z > eye_height) != (b.z > eye_height):
                t = (eye_height - a.z) / (b.z - a.z)
                point = a.lerp(b, t)
                cut.append((round(point.x, 2), round(-point.y, 2)))
        if len(cut) == 2 and cut[0] != cut[1]:
            yield tuple(sorted(cut))


def export():
    scene = bpy.context.scene
    bpy.ops.object.select_all(action="DESELECT")
    trees = {}
    walls = set()
    for obj in scene.objects:
        if obj.type not in {"MESH", "FONT"} or obj.name.startswith("Forecourt grass"):
            continue
        if obj.name.startswith("Canopy planting"):
            source = obj.data.name
            if source not in trees:
                trees[source] = tree_variant(len(trees))
            obj.data = trees[source]
        is_building = any(col.name.startswith(("01 ", "02 ", "03 ", "04 ", "05 ", "06 ", "07 ", "13 "))
                          for col in obj.users_collection)
        is_road = obj.name in {"North approach", "North precinct access", "Eastern precinct access"}
        if is_building and obj.type == "MESH" and not is_road:
            walls.update(walls_at_eye_level(obj))
        obj.select_set(True)
    # glTF cannot store Blender procedural color and bump nodes. Export their base
    # swatches, while preserving the two image-based ground materials.
    for material in bpy.data.materials:
        if not material.use_nodes:
            continue
        shader = material.node_tree.nodes.get("Principled BSDF")
        if shader is None:
            continue
        color = shader.inputs["Base Color"]
        for link in list(color.links):
            if link.from_node.type != "TEX_IMAGE":
                material.node_tree.links.remove(link)
                color.default_value = material.diffuse_color

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    result = bpy.ops.export_scene.gltf(
        filepath=str(OUTPUT), export_format="GLB", use_selection=True,
        export_animations=False,
        export_image_format="JPEG", export_jpeg_quality=90,
        export_copyright="Contains modified Copernicus Sentinel data 2026. See CREDITS.md.",
    )
    if result != {"FINISHED"}:
        raise RuntimeError(f"glTF export failed: {result}")
    collision = [(*a, *b) for a, b in sorted(walls)]
    OUTPUT.with_name("campus-walls.json").write_text(json.dumps(collision, separators=(",", ":")) + "\n")
    print(f"Exported {OUTPUT.name} ({OUTPUT.stat().st_size:,} bytes)")


export()
