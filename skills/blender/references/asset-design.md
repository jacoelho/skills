# Asset design

A game asset or prop is parametric industrial design, not free-form sculpting. Every position follows from a dimension or from the surface that supports the part: a bolt sits on the plate it fastens, a cap on the post that holds it, the fifth tooth where the ring formula puts it. A relationship written as a formula stays consistent when a dimension changes; a coordinate typed in drifts.

Scope: rigid, hard-surface assets with flat material finishes. For textured assets, also write UVs (`calc_uvs=True` on `bmesh.ops.create_*`, `generate_uvs=True` on primitive operators) and set `require_uv` in the spec. Sculpted, skinned or deforming assets need other methods. The checks take one asset per collection: a file holding several assets at one origin needs a collection per asset, checked with `--collection`. Open surfaces such as glass panes and decals go in `open`. Metaballs are checked through their family's base object (the name without a `.NNN` suffix). Curve- and text-derived meshes work but check slower (a 127k-triangle text asset takes about 4 s).

Priorities, in order: geometric correctness, agreement with the collision shape, readability from the game camera, consistency with the other assets, detail. Never trade an earlier one for a later one. Drop a detail that cannot be placed convincingly.

## Process

1. **Contract.** Collect what the asset must agree with: its collision shape, the game camera (closest gameplay distance, field of view, vertical resolution), the triangle budget, the engine's spec (player height, door width, grid size), the real-world size, or a reference drawing with dimensions. Write them down in metres. When two sources disagree, report the conflict instead of picking one.
2. **Dimension sheet.** Declare every value as a named entry at the top of the build script, derived from the contract and from each other: radii, heights, bevel width, margins, gaps, fastener size, segment counts. No literal coordinate appears in placement code except 0. Write the check spec from the same entries.
3. **Assemble** from the ground up and from the largest part down: base, body, mechanism, contact surface, cover, indicators, fasteners. Add fasteners and indicators after the primary assembly passes the checks.
4. **Check** the separate parts with `check_model.py`, then **inspect** with `render_views.py`. Fix, rebuild, check and inspect again: a fix often moves another part.
5. **Ship** with `ship_model.py`: it applies modifiers, joins each rigid unit into one triangulated object at its pivot, turns on backface culling and exports a GLB. Verify the GLB with `check_gltf.py`. Ship only after the parts pass: a joined unit hides which part was wrong, and the shared-mesh and coplanar checks need the parts apart.

## Camera budget

Detail the camera cannot show costs triangles and adds nothing. From the contract's camera:

```text
px_per_m   = resolution_y / (2 * distance * tan(fov / 2))
chord      = 0.5 / px_per_m                                  allowed deviation of a facet from the true curve
segments   = ceil(pi / acos(1 - chord / r))                  for a circle of radius r; round up to a multiple of 4
min_detail = 2 / px_per_m                                    smallest feature worth modelling
```

- Bevel only when the bevel width is at least 1 px (`bevel * px_per_m >= 1`); otherwise shade smooth with sharp edges by angle (`mesh.shade_smooth()` then `mesh.set_sharp_from_angle(angle=...)`).
- Drop a detail whose smallest visible dimension is under `min_detail`.
- `chord` is also the surface tolerance for the checks: a 32-segment circle of radius 0.1 m departs from the true circle by up to 0.48 mm.
- Give the spec a `max_triangles` budget; both checks report triangles per part and per unit.

## Frame and origin

- One Blender unit is one metre: the factory scene has `unit_settings.system = "METRIC"` and `scale_length = 1.0`. glTF is metres by definition.
- Z is up. The asset's front faces -Y. The glTF exporter's Y-up conversion maps Blender `(x, y, z)` to glTF `(x, z, -y)`, so -Y becomes +Z, the model front in glTF and Godot.
- The asset's origin is the world origin of its build file. Origin by function: a rotating unit at its pivot, so the engine rotates it without an offset; a prop at the centre of its footprint on the ground; a door at its hinge axis. `units.<name>.pivot` in the spec places each shipped unit.
- Scale is 1 and rotation is identity, except for objects the spec lists in `rotated` (linked copies placed by a ring formula, animated parts). Bake a scale or rotation into the mesh with the recipes in [modeling](modeling.md#transforms-origin-and-parenting).
- Never negative scale: it inverts the object's handedness and turns its faces inside out. Build the other side with a Mirror modifier or mirrored geometry.
- One asset serves every instance: left and right variants differ by placement in the engine, not by a second model.

## Assembly

A part's centre height comes from what it sits on. Keep a running `top` and advance it as you stack:

```text
plate_z = top + plate_h / 2        then top += plate_h
post_z  = top + post_h / 2         then top += post_h
cap_z   = top + cap_h / 2          then top += cap_h
```

Where each primitive's origin is in 5.3:

| Primitive | Origin |
| --- | --- |
| `bmesh.ops.create_cube`, `create_cone` (also a cylinder with `radius1 == radius2`), `create_uvsphere`, `create_icosphere` | centre of the bounding box: spans `-h/2` to `h/2` |
| `bmesh.ops.create_grid`, `create_circle` | in the XY plane at z = 0 |
| `primitive_cube_add`, `primitive_cylinder_add` | centre, at `location` |
| `primitive_torus_add` | centre of the tube ring: the bottom is at `z - minor_radius`; it writes a UV map unless `generate_uvs=False` |

- The lowest stationary part touches z = 0. Nothing floats; nothing sinks below the ground except a documented recess.
- Adjacent parts meet at their connection surfaces. A hidden overlap (a column sunk into its wall, a pin seated in its socket) is fine. A gap is allowed only as a documented clearance, opening or travel.
- Faces of two parts that lie in one plane and face the same way z-fight. Offset one by a real thickness or recess it. Faces that meet back to back, such as a post standing on a plate, are fine, and so are faces buried in a third part or facing into the ground.

## Symmetry and repetition

Symmetry is computed, never eyeballed. Build a repeated part once and place copies by formula:

```text
row:  x(i) = (i - (n - 1) / 2) * pitch                 pitch = width + gap
ring: a(i) = tau * i / n + phase                       position = centre + (r cos a, r sin a, 0)
bank: housing_width = n * width + (n - 1) * gap + 2 * margin
```

- While building and checking, copies are linked duplicates: `bpy.data.objects.new(name, mesh)` with the same mesh, so a change lands on every copy and `check_model.py` can prove they are identical. The ship step joins them into their unit. Do not triangulate with a modifier: with `export_apply=True` it gives every linked copy its own exported mesh.
- For copies inside one object, use modifiers: Mirror (`use_axis`, `use_clip` to stop seam vertices crossing the plane while editing, `use_bisect_axis`, `mirror_object` for a mirror plane other than the origin) or Array (`count`, `relative_offset_displace` or `use_constant_offset` with `constant_offset_displace`, `use_merge_vertices`).
- Each circle's segment count comes from the camera budget. Circular parts that meet along an edge (a post, its cap, the collar round it) share the largest of their counts, so their facets line up; a separate part such as a bolt keeps its own.

## Contact and collision

- The visible surface the player touches lies on the collision boundary, within the surface tolerance. Generate both from the same sheet entries.
- Every visible part stays inside the proxy except by a protrusion the sheet states and justifies (a base plate wider than the post, a lip on a cap); the spec's `envelope.protrusion` lists them. A part outside the proxy is a false contact: other bodies pass through it. Proxy points lie on the visible surface, or within `envelope.standoff` when the sheet states why (a cap narrower than the collision cylinder); proxy beyond that stops bodies in mid-air. Several proxies form one envelope: list them all in `envelope.proxy`.
- Author collision as separate proxy objects named with a Godot suffix: `-convcolonly` for a convex shape such as a cylinder or box, `-colonly` for a concave trimesh (full table in [export](export-and-game-engines.md#godot)). Godot keeps a `-col` or `-convcol` mesh visible, so the scripts treat it as a part, not a proxy. Godot drops trailing digits, spaces and underscores before testing the suffix, and Blender's `.001` imports as `_001`, so `Bollard-convcolonly.001` is still a proxy; the scripts apply the same rule, kept in `scripts/asset_parts.py`. Objects Godot does not show (`-colonly`, `-convcolonly`, `-navmesh`, `-occonly`, `-noimp`) are engine-only: they are not parts, add nothing to the triangle budget and skip the part checks; proxies still get the surface and envelope checks. Give proxies no material, and set `display_type = "WIRE"` and `hide_render = True`.
- Moving parts stay attached through their whole travel. Key both ends of the range (a door closed and open, a lever at both stops, a shape key at value 0 and 1) on separate frames, list the frames in the spec, and render each with `--frame`. The keys exist only for the checks: the engine drives the motion, and the spec's `rest_frame` names the pose that `ship_model.py` exports.

## Materials

- Define each finish once (base colour, metallic, roughness) in a table at the top of the script and build materials from it. Do not tune finishes per part.
- A small palette: at most three dominant structural colours, excluding small indicators. Material boundaries follow part boundaries.
- Set `material.diffuse_color`, `metallic` and `roughness` from the same finish as the Principled inputs: Workbench, the viewport's solid mode and `render_views.py` read those, not the node tree.
- Set `use_backface_culling = True`; the glTF exporter writes `doubleSided: true` for any material without it.
- The asset must read as complete with emission off; light shows state, never hides missing geometry.

## Example

[`scripts/build_bollard.py`](../scripts/build_bollard.py) builds a bollard and writes its check spec from the same values. Run it and read it as the template for a new asset:

```sh
blender -b --factory-startup --python-exit-code 1 --python ${CLAUDE_SKILL_DIR}/scripts/build_bollard.py -- --out bollard.blend --distance 4
```

- Contract: collision is a convex cylinder of radius 0.1 m and height 0.9 m; the camera is `--distance` metres away at 60° vertical field of view and 1080 px; the budget is 600 triangles.
- Sheet: the post radius is the collision radius; post height is the collision height less plate and cap; the plate, bolt ring, collar and cap overhang follow from the radius and stated margins; segment counts, bevel and each detail's survival come from the camera budget; the collar and bolts are dropped below `min_detail`.
- Budget: readability outranks detail. At the camera's chord the script builds every subset of the optional details (bevel, bolts, collar) and keeps the fitting subset whose details, compared largest first, are largest, so one larger detail outranks any number of smaller ones; equal sizes go to the subset with more triangles. It widens the chord only when no subset fits, and stops if no chord fits.
- Spec: `bounds` from the plate and collision height; `envelope` lists the proxy and each part's protrusion from its sheet margin; `units` gives the shipped unit and proxy with pivot, primitive count and build-coordinate bounds; `camera` and `rest_frame` feed the render and ship steps.

At 4 m it gives 233.8 px/m, 20 segments, no bevel and 596 triangles; at 1.5 m the full build at the 0.80 mm chord would need 1156 and the collar alone does not fit, so it keeps the bevel and bolts at 28 segments (484 triangles); at 1 m it keeps only the bolts at 36 segments (468 triangles); at 12 m the collar and bolts fall below `min_detail` (100 triangles).

## Check

```sh
blender -b -q bollard.blend --python-exit-code 1 --python ${CLAUDE_SKILL_DIR}/scripts/check_model.py -- --spec bollard.spec.json
```

The script evaluates modifiers, prints a JSON report with distances and one `PASS` or `FAIL` line per check, and exits 1 when any check fails (`--out report.json` writes the report to a file). Box overlap finds candidate pairs; distances are measured on the surfaces with a BVH tree, at the mesh's vertices and face centres, and for overlap also at the midpoints between where each edge crosses the other part's surface, so a rod through a post links them with no vertex inside it. Whether a point is inside a closed part comes from ray parity, which holds at sharp edges and tips. Proxies are checked for transforms, closed surfaces and the envelope only. A visible object with no faces (a guide curve, a loose edge) fails `faces` and is left out of the other geometry checks.

| Check | Fails when |
| --- | --- |
| `faces` | a visible object evaluates to no faces |
| `transforms` | negative scale, scale other than 1, or a rotation on a part not listed in `rotated` |
| `shared_meshes` | two parts use identical but separate meshes, or a `repeats` prefix does not match its count of objects sharing one mesh |
| `grounded` | the lowest stationary point is not at `ground_z`, or a part sinks below it |
| `supported` | a part is not within `surface_tolerance` of the ground or of a chain of parts leading to it (a part overlapping another counts as linked); the report gives the gap to the nearest supported part |
| `coplanar_overlap` | two parts have overlapping faces in one plane facing the same way, and the space just in front of the overlap is not inside a third part or below the ground |
| `surfaces` | an edge has more than two faces, a part has boundary edges and is not listed in `open`, or a closed part's signed volume is not positive (inverted normals) |
| `triangles` | the visible parts exceed `max_triangles`; the report lists triangles per part |
| `bounds` | the parts' bounding box differs from `bounds.min` and `bounds.max` |
| `envelope` | a part lies outside the union of the `envelope.proxy` list by more than its `protrusion`, or a proxy point is farther than `envelope.standoff` (default 0) from the visible surface; a proxy point inside a closed part counts as covered, so proxies may abut inside the asset |
| `uv` | `require_uv` is set and a part has no UV map |

Spec keys: `tolerance` (placement, default 1e-4 m), `surface_tolerance` (default 5e-4 m; set it to the sheet's chord), `ground_z`, `moving` (parts excluded from grounding), `open` (envelope distances to an open proxy are unsigned), `rotated`, `repeats`, `bounds`, `envelope` (`proxy` list, `protrusion`, `standoff`), `max_triangles`, `require_uv`, `frames`, which reruns every check at each listed frame, and `rest_frame`, the frame checked when `frames` is empty and the pose shipped. Names are shell globs: `Bolt.*` matches every bolt. Globs in `open`, `rotated` and `moving` match any object, proxies included; globs in `units`, `repeats` and `protrusion` never match an engine-only object. `--collection NAME` limits the check to one collection. Expected values must come from the sheet, never from reading the built result back.

## Inspect

```sh
blender -b -q bollard.blend --python-exit-code 1 --python ${CLAUDE_SKILL_DIR}/scripts/render_views.py -- --out sheet.png --spec bollard.spec.json
```

It renders with Workbench, backface culling on (inverted faces show as holes) and specular highlights off (metal stays readable), onto a ground plane at z = 0, with every proxy as a magenta wire cage in the orthographic row. The PNG has top, front (from -Y) and side (from +X) on the first row; front three-quarter, rear three-quarter and the game camera on the second. The game tile uses the spec's `camera` and shows the asset at its on-screen pixel size; when the asset overflows the tile, the script prints the `--size` that fits it. It renders the spec's `rest_frame`, or `--frame N`; `--size` sets each view's pixel size (default 512). Read the PNG and name the view that shows each finding:

- top: symmetry, spacing, margins, fasteners clear of edges, the cage on the contact surface;
- front and side: contact with the ground line, stacking without gaps, concentric layers, nothing outside the cage beyond the stated protrusions;
- three-quarter views: holes, inverted faces, parts hidden from the orthographic views;
- game: the silhouette identifies the asset at its real size; details that vanish there were not worth their triangles.

After each fix, rebuild, check and render again. If rendering fails or did not run, say so; never report a visual inspection that did not happen.

## Ship

```sh
blender -b -q bollard.blend --python-exit-code 1 --python ${CLAUDE_SKILL_DIR}/scripts/ship_model.py -- --spec bollard.spec.json --out bollard.glb
python3 ${CLAUDE_SKILL_DIR}/scripts/check_gltf.py bollard.glb --spec bollard.spec.json
```

`ship_model.py` reads `units`: each unit names its parts and pivot. An engine-only object ships alone as the unit of its own name, which the spec lists with a pivot and no `parts`, so it keeps its suffix in the GLB. Every visible object must belong to exactly one unit, every face of a visible part needs a material after modifiers, and no object outside the shipped parts may hold a unit's name, or it stops; so does a unit missing a key it needs, named with the unit. It sets `rest_frame` first, and stops on an animated scene without one. It bakes modifiers, joins each unit's parts at the pivot with one material slot per finish, triangulates, sets `use_backface_culling` and exports the units as a GLB; `--save` keeps the joined scene and `--collection NAME` ships one collection. `check_gltf.py` needs only Python (Blender's works too) and fails when:

- the root node names differ from the unit names;
- a unit's node is not at its pivot, or has rotation or scale;
- a unit's primitive count differs from `primitives` (one per material), or a primitive is not a triangle list;
- POSITION min and max plus the node translation differ from the unit's `min` and `max`, given in Blender build coordinates and mapped to `(x, z, -y)`;
- a material is double-sided;
- the triangles of units not named as engine-only objects exceed `max_triangles`.

## Done

- The dimension sheet derives from the contract, the camera included; no literal offsets in placement code.
- `check_model.py` passes with expected values from the sheet, at both ends of any travel.
- The contact sheet was rendered after the last change, read, and is clean in every view, the game tile included.
- Origins by function, scale 1, rotation only where the spec allows it, no negative scale; repeated parts share one mesh until shipped.
- Visible surfaces and collision proxies agree within the stated protrusions.
- Finishes come from one table; at most three dominant colours; backface culling on.
- The GLB was shipped from the checked parts and `check_gltf.py` passes on it.
