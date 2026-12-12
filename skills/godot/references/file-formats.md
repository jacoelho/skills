# Scene and Resource File Formats

How Godot 4 serializes `.tscn` (scenes) and `.tres` (resources). Both are the same text format: section headers in brackets, then `property = value` lines whose values are Variant literals. They are not GDScript.

## Header

What Godot 4.7 writes when it saves:

```
[gd_scene format=3]
[gd_resource type="Resource" script_class="SpellResource" format=3]
```

- `format=3` is the Godot 4 text format.
- Saved from the editor, the header and each `ext_resource` also carry `uid="uid://..."`. Keep UIDs that are there and do not invent new ones. An `ext_resource` whose UID does not resolve loads from its `path` with a warning, so a hand-written declaration can omit `uid` and rely on `path`.
- Some files have `load_steps=N` in the header. Godot 4.7 does not write it and loads files with or without it, so there is nothing to add or recount.

## External and sub-resources

```
[ext_resource type="Script" path="res://features/player/player.gd" id="1_player"]
[ext_resource type="PackedScene" path="res://features/enemies/enemy.tscn" id="2_enemy"]

[sub_resource type="BoxShape3D" id="BoxShape3D_body"]
size = Vector3(1, 2, 1)
```

- Reference them as `ExtResource("1_player")` and `SubResource("BoxShape3D_body")`. Declare each before the section that uses it.
- An `id` is any string unique within the file. Godot generates `1_ab3cd` for external resources and `Type_ab3cd` for sub-resources; hand-written ids like `"1"` work.
- A sub-resource lives only inside this file. Use an `ext_resource` for anything another file also uses.

## Nodes

```
[node name="Player" type="CharacterBody3D"]
script = ExtResource("1_player")

[node name="Body" type="CollisionShape3D" parent="."]
shape = SubResource("BoxShape3D_body")

[node name="Model" type="Node3D" parent="."]

[node name="Sprite" type="Sprite3D" parent="Model"]
```

- The root node has no `parent`. Direct children use `parent="."`; deeper nodes give the path from the root, such as `parent="Model"` or `parent="Model/Arm"`. A parent path that does not exist loads with only a warning (`Parent path ... has vanished`), and the node ends up under the root.
- Godot 4.7 writes `unique_id=N` on every node. Keep existing values; a hand-written node without one loads.
- `unique_name_in_owner = true` makes the node reachable from scripts as `%Name`.
- A property that holds a node reference is stored as a `NodePath` and listed in the node header:

```
[node name="StateMachine" type="Node" node_paths=PackedStringArray("initial_state")]
initial_state = NodePath("Idle")
```

## Instanced scenes

```
[node name="KeyPickup" parent="." instance=ExtResource("2_pickup")]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 3)

[node name="PickupInteraction" parent="KeyPickup" index="0"]
item_resource = ExtResource("3_key")

[editable path="KeyPickup"]
```

- Properties on the `instance=` node override the instanced scene's root.
- An instance otherwise keeps every value from its source scene. To configure a child of the instance, such as a pickup's item, add a section for that child with `parent` set to the instance and no `type`. Missing overrides are a common cause of "the instance uses the default value" bugs.
- Godot writes `index="N"` (the child's position) on override sections and `[editable path="..."]` at the end when Editable Children is on. Overrides load without either; keep them when they are present.
- Do not put `index` overrides on the instance's own root; set those properties on the `instance=` node.

## Values

```
count = 42
speed = 3.5
enabled = true
title = "text, may contain var or extends"
position = Vector3(1, 2, 3)
color = Color(1, 0, 0, 1)
nums = Array[int]([1, 2, 3])
effects = Array[ExtResource("2_effect")]([SubResource("Effect_damage")])
loose = [1, "a", SubResource("Effect_damage")]
script = ExtResource("1_player")
```

- Write values as constructors with numeric arguments. `Color("#ff0000")` fails to parse in a `.tres` (`Expected float in constructor`) even though it works in GDScript.
- Arrays follow the property's declared type: a property declared `Array[int]` saves as `Array[int]([...])`, one declared `Array[SpellEffect]` as `Array[ExtResource("<script id>")]([...])`, and a plain `Array` as `[...]`.
- Enums save as integers. Properties equal to their default are omitted.
- GDScript constructs (`preload()`, `var`, `const`, `func`) are parse errors that make the whole file fail to load.

## Editing by hand

Property edits, new `ext_resource` declarations and new nodes are safe to write directly. Moving or renaming nodes is riskier: `parent` paths, `NodePath` values, instance overrides and `%Name` lookups in scripts may all refer to the old path, so search for the old name across `.tscn` and `.gd` files before renaming, or do the restructure in the editor.
