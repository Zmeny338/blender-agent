#!/usr/bin/env python3
"""
Blender 3D Model Agent
Агент для автоматического создания 3D-моделей через headless Blender (bpy).

Использование (из обычной оболочки):
    python3 agent.py --model snowman --output out/snowman.blend --render
    blender -b --python agent.py -- --model table --output out/table.glb

Запускается внутри Blender автоматически, если вызвать его через `blender -b --python agent.py`.
"""

import argparse
import json
import math
import os
import subprocess
import sys
import time

BLENDER_BIN = os.environ.get("BLENDER_BIN", "blender")


# ----------------------------------------------------------------------------
# Внутренняя часть: выполняется ВНУТРИ Blender (интерпретатор bpy)
# ----------------------------------------------------------------------------
def _inside_blender(model: str, output_path: str, render: bool) -> None:
    import bpy

    # Чистим сцену от объектов по умолчанию
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete()
    for block in (bpy.data.meshes, bpy.data.materials, bpy.data.curves):
        for item in list(block):
            if item.users == 0:
                block.remove(item)

    builders = {
        "cube": build_cube,
        "sphere": build_sphere,
        "snowman": build_snowman,
        "table": build_table,
        "chair": build_chair,
        "rocket": build_rocket,
    }
    builder = builders.get(model)
    if builder is None:
        raise SystemExit(
            f"[agent] Неизвестная модель '{model}'. Доступны: {', '.join(builders)}"
        )

    print(f"[agent] Генерация модели '{model}' ...")
    t0 = time.time()
    builder(bpy)
    print(f"[agent] Модель создана за {time.time() - t0:.2f} c")

    os.makedirs(os.path.dirname(os.path.abspath(output_path)) or ".", exist_ok=True)
    output_path = os.path.abspath(output_path)
    root, ext = os.path.splitext(output_path)

    def do_export(path):
        if ext in (".glb", ".gltf"):
            try:
                bpy.ops.export_scene.gltf(filepath=path)
            except Exception as e:
                print(f"[agent] GLTF-экспорт недоступен ({e}), сохраняю OBJ вместо него")
                obj_path = os.path.splitext(path)[0] + ".obj"
                bpy.ops.wm.obj_export(filepath=obj_path)
                return obj_path
        elif ext == ".obj":
            bpy.ops.wm.obj_export(filepath=path)
        elif ext == ".fbx":
            bpy.ops.export_scene.fbx(filepath=path)
        else:
            path = path if ext == ".blend" else path + ".blend"
            bpy.ops.wm.save_as_mainfile(filepath=path)
        return path

    final_path = do_export(output_path)
    print(f"[agent] Сохранено: {final_path}")

    if render:
        png = root + ".png"
        scene = bpy.context.scene
        scene.render.engine = "BLENDER_EEVEE"
        scene.camera = find_or_add_camera(bpy)
        scene.render.resolution_x = 960
        scene.render.resolution_y = 540
        scene.render.filepath = png
        bpy.ops.render.render(write_still=True)
        print(f"[agent] Рендер сохранён: {png}")


def find_or_add_camera(bpy):
    for obj in bpy.data.objects:
        if obj.type == "CAMERA":
            return obj
    cam_data = bpy.data.cameras.new("Camera")
    cam = bpy.data.objects.new("Camera", cam_data)
    bpy.context.collection.objects.link(cam)
    cam.location = (6, -6, 4)
    constraint = cam.constraints.new(type="TRACK_TO")
    target = bpy.data.objects.new("CamTarget", None)
    bpy.context.collection.objects.link(target)
    constraint.target = target
    return cam


def add_material(bpy, name, rgba):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = rgba
    return mat


def primitive_mesh(bpy, op_name, **kwargs):
    """Создать примитив через ops и вернуть объект."""
    getattr(bpy.ops.mesh, op_name)(**kwargs)
    return bpy.context.active_object


# ------------------------------ Модели --------------------------------------

def build_cube(bpy):
    cube = primitive_mesh(bpy, "primitive_cube_add", size=2)
    cube.data.materials.append(add_material(bpy, "RedPlastic", (0.8, 0.1, 0.1, 1)))
    bev = cube.modifiers.new("Bevel", "BEVEL")
    bev.width = 0.1
    bev.segments = 4


def build_sphere(bpy):
    sph = primitive_mesh(bpy, "primitive_uv_sphere_add", radius=1.5, segments=64, ring_count=32)
    bpy.ops.object.shade_smooth()
    sph.data.materials.append(add_material(bpy, "Metal", (0.7, 0.7, 0.75, 1)))


def build_snowman(bpy):
    sizes = [(1.2, 0), (0.9, 1.9), (0.65, 3.4)]
    for i, (r, z) in enumerate(sizes):
        s = primitive_mesh(bpy, "primitive_uv_sphere_add", radius=r, segments=48, ring_count=24)
        s.location = (0, 0, z)
        bpy.ops.object.shade_smooth()
        s.data.materials.append(add_material(bpy, f"Snow{i}", (0.95, 0.97, 1.0, 1)))
    # Морковка
    nose = primitive_mesh(bpy, "primitive_cone_add", radius1=0.08, radius2=0.0, depth=0.5)
    nose.rotation_euler = (math.radians(-90), 0, 0)
    nose.location = (0, -0.62, 3.5)
    nose.data.materials.append(add_material(bpy, "Carrot", (0.9, 0.35, 0.05, 1)))
    # Глаза
    for sx in (-0.22, 0.22):
        eye = primitive_mesh(bpy, "primitive_uv_sphere_add", radius=0.07, segments=24, ring_count=12)
        eye.location = (sx, -0.58, 3.7)
        bpy.ops.object.shade_smooth()
        eye.data.materials.append(add_material(bpy, "Coal", (0.02, 0.02, 0.02, 1)))
    # Пуговицы
    for z in (1.6, 2.1, 2.6):
        b = primitive_mesh(bpy, "primitive_uv_sphere_add", radius=0.09, segments=24, ring_count=12)
        b.location = (0, -0.85 if z < 2 else -0.75, z)
        bpy.ops.object.shade_smooth()
        b.data.materials.append(add_material(bpy, "Coal", (0.02, 0.02, 0.02, 1)))


def build_table(bpy):
    wood = add_material(bpy, "Wood", (0.45, 0.28, 0.12, 1))
    top = primitive_mesh(bpy, "primitive_cube_add", size=1)
    top.scale = (1.2, 0.8, 0.04)
    top.location = (0, 0, 0.75)
    top.data.materials.append(wood)
    for x in (-1.05, 1.05):
        for y in (-0.65, 0.65):
            leg = primitive_mesh(bpy, "primitive_cylinder_add", radius=0.05, depth=0.75)
            leg.location = (x, y, 0.375)
            leg.data.materials.append(wood)


def build_chair(bpy):
    wood = add_material(bpy, "WoodDark", (0.3, 0.18, 0.08, 1))
    seat = primitive_mesh(bpy, "primitive_cube_add", size=1)
    seat.scale = (0.3, 0.3, 0.03)
    seat.location = (0, 0, 0.45)
    seat.data.materials.append(wood)
    back = primitive_mesh(bpy, "primitive_cube_add", size=1)
    back.scale = (0.3, 0.03, 0.35)
    back.location = (0, 0.28, 0.8)
    back.data.materials.append(wood)
    for x in (-0.26, 0.26):
        for y in (-0.26, 0.26):
            leg = primitive_mesh(bpy, "primitive_cylinder_add", radius=0.025, depth=0.45)
            leg.location = (x, y, 0.225)
            leg.data.materials.append(wood)


def build_rocket(bpy):
    body = primitive_mesh(bpy, "primitive_cylinder_add", radius=0.5, depth=2.4)
    body.data.materials.append(add_material(bpy, "Body", (0.85, 0.85, 0.9, 1)))
    nose = primitive_mesh(bpy, "primitive_cone_add", radius1=0.5, radius2=0.0, depth=1.0)
    nose.location = (0, 0, 1.7)
    nose.data.materials.append(add_material(bpy, "Nose", (0.8, 0.1, 0.1, 1)))
    for i in range(3):
        fin = primitive_mesh(bpy, "primitive_cube_add", size=1)
        ang = math.radians(120 * i)
        fin.scale = (0.06, 0.5, 0.7)
        fin.location = (math.cos(ang) * 0.55, math.sin(ang) * 0.55, -1.0)
        fin.rotation_euler = (0, 0, ang)
        fin.data.materials.append(add_material(bpy, "Fin", (0.8, 0.1, 0.1, 1)))
    nozzle = primitive_mesh(bpy, "primitive_cone_add", radius1=0.25, radius2=0.4, depth=0.4)
    nozzle.location = (0, 0, -1.4)
    nozzle.data.materials.append(add_material(bpy, "Nozzle", (0.2, 0.2, 0.2, 1)))


# ----------------------------------------------------------------------------
# Внешняя часть: обычный Python, запускает Blender в фоне
# ----------------------------------------------------------------------------
def run_in_blender(model: str, output_path: str, render: bool) -> int:
    script = os.path.abspath(__file__)
    cmd = [BLENDER_BIN, "-b", "--python", script, "--",
           "--model", model, "--output", output_path]
    if render:
        cmd.append("--render")
    print(f"[agent] Запуск: {' '.join(cmd)}")
    return subprocess.call(cmd)


def _parse_args(argv):
    parser = argparse.ArgumentParser(
        description="Blender 3D Model Agent", prog="blender-agent")
    parser.add_argument("--model", required=True,
                        help="cube | sphere | snowman | table | chair | rocket")
    parser.add_argument("--output", default=None,
                        help="Путь к файлу результата (.blend/.glb/.obj/.fbx)")
    parser.add_argument("--render", action="store_true", help="Сделать превью-рендер PNG")
    args, _unknown = parser.parse_known_args(argv)
    return args


def main():
    if "bpy" in sys.modules:
        # Запущены внутри Blender: аргументы идут после '--'
        argv = sys.argv
        if "--" in argv:
            argv = argv[argv.index("--") + 1:]
        else:
            argv = []
        args = _parse_args(argv)
        output = args.output or f"out/{args.model}.blend"
        _inside_blender(args.model, output, args.render)
    else:
        args = _parse_args(sys.argv[1:])
        output = args.output or f"out/{args.model}.blend"
        rc = run_in_blender(args.model, output, args.render)
        result = {"model": args.model, "output": output, "returncode": rc}
        print("[agent] Итог: " + json.dumps(result, ensure_ascii=False))
        sys.exit(rc)


if __name__ == "__main__":
    main()
