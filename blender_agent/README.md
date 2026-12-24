# Blender 3D Model Agent

Агент для автоматического создания 3D-моделей в Blender без GUI (headless),
через Python API (`bpy`). Устанавливается и работает полностью в терминале.

## Требования
- Установленный Blender (в системе: `apt-get install blender` или с blender.org)
- Для рендера EEVEE в headless-режиме — библиотеки OpenGL/EGL
  (`libegl1 libgl1`, уже решены при установке)

## Запуск

```bash
# Из обычной оболочки (агент сам запускает blender -b):
python3 agent.py --model snowman --output out/snowman.blend --render

# Напрямую внутри Blender:
blender -b --python agent.py -- --model rocket --output out/rocket.glb
```

## Параметры
| Параметр   | Описание                                                        |
|------------|-----------------------------------------------------------------|
| `--model`  | cube, sphere, snowman, table, chair, rocket                     |
| `--output` | путь к результату: `.blend`, `.obj`, `.fbx`, `.glb` (fallback → OBJ) |
| `--render` | дополнительно сохранить PNG-превью (EEVEE, 960×540)             |

## Как добавить свою модель
1. Напишите функцию-билдер, например:

```python
def build_mushroom(bpy):
    stem = primitive_mesh(bpy, "primitive_cylinder_add", radius=0.3, depth=0.8)
    stem.location.z = 0.4
    cap = primitive_mesh(bpy, "primitive_uv_sphere_add", radius=0.7)
    cap.scale = (1, 1, 0.6)
    cap.location.z = 0.9
    cap.data.materials.append(add_material(bpy, "Cap", (0.8, 0.05, 0.05, 1)))
```

2. Зарегистрируйте её в словаре `builders` внутри `_inside_blender`:

```python
"mushroom": build_mushroom,
```

3. Готово: `python3 agent.py --model mushroom --output out/mushroom.blend --render`

## Примеры вывода (уже сгенерированы)
- `out/snowman.blend` + `out/snowman.png` — снеговик со сценой и рендером
- `out/rocket.obj` + `out/rocket.mtl` — ракета (экспорт в OBJ)

## Примечания
- Blender 3.4 из репозиториев Debian имеет баг в аддоне GLTF — агент
  автоматически делает fallback на экспорт `.obj`.
- Все пути конвертируются в абсолютные (Blender этого требует).
