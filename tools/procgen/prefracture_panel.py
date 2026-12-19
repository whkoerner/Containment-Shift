"""Build an intact panel plus four authored shards in Blender for the worldgen spike."""
import json
import sys
from pathlib import Path

import bmesh
import bpy


def prism(name, outline):
    """Create a closed panel or a matching convex shard. Blender uses Z up."""
    thickness = 0.12
    size = len(outline)
    vertices = [(x, y, z) for y in (-thickness / 2, thickness / 2) for x, z in outline]
    faces = [tuple(range(size)), tuple(reversed(range(size, 2 * size)))]
    faces.extend(
        (i, i + size, (i + 1) % size + size, (i + 1) % size)
        for i in range(size)
    )
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    topology = bmesh.new()
    try:
        topology.from_mesh(mesh)
        bmesh.ops.recalc_face_normals(topology, faces=list(topology.faces))
        if not all(edge.is_manifold for edge in topology.edges):
            raise ValueError(f"{name} has an open or non-manifold edge")
        volume = topology.calc_volume()
        topology.to_mesh(mesh)
    finally:
        topology.free()

    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    return obj, {"id": name, "volumeM3": volume, "vertices": len(vertices), "faces": len(faces)}


def export(path, objects):
    bpy.ops.object.select_all(action="DESELECT")
    for obj in objects:
        obj.select_set(True)
    bpy.ops.export_scene.gltf(filepath=str(path), use_selection=True, export_format="GLB")


def main(directory):
    directory.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    corners = [(-1.0, 0.0), (1.0, 0.0), (1.0, 2.2), (-1.0, 2.2)]
    center = (0.23, 0.89)
    intact, intact_stats = prism("inspection_panel_intact", corners)
    shards = [
        prism(f"inspection_panel_shard_{i + 1}", (left, right, center))
        for i, (left, right) in enumerate(zip(corners, corners[1:] + corners[:1]))
    ]
    total = sum(stats["volumeM3"] for _, stats in shards)
    if abs(total - intact_stats["volumeM3"]) > 1e-6:
        raise ValueError("Fragment volume disagrees with the intact panel")
    export(directory / "inspection_panel_intact.glb", [intact])
    export(directory / "inspection_panel_shards.glb", [obj for obj, _ in shards])
    (directory / "inspection_panel.json").write_text(
        json.dumps(
            {
                "schema": 1,
                "blender": bpy.app.version_string,
                "units": "m",
                "dimensions": {"width": 2.0, "height": 2.2, "thickness": 0.12},
                "intact": intact_stats,
                "shards": [stats for _, stats in shards],
                "maxDynamicShards": len(shards),
                "volumeDifferenceM3": abs(total - intact_stats["volumeM3"]),
            },
            indent=2,
        ) + "\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    main(Path(sys.argv[sys.argv.index("--") + 1]))
