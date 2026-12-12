# Assets and visual scenes

## Conventions

- Record the project's units (metres in 3D), axes, pivots and snap increments. Godot 3D is +Y up with `-Z` as forward; check each imported model's forward and scale after import.
- Wrap an imported `.glb` in an authored scene that adds scripts, collision and markers, instead of editing the imported scene. Change import options in the Import dock, which writes them to the asset's `.import` file.
- Keep collision separate from the visible mesh and use the simplest shape that fits. Concave (trimesh) shapes are for static bodies, not moving ones. Do not scale collision shapes non-uniformly; set the shape's size instead.
- Mark attachment points, spawn points and sockets with named `Marker3D`/`Marker2D` nodes and align parts through their transforms, not by typing world coordinates.
- Lights, particles, audio and animation observe gameplay; they do not change score or rules.
- Generate procedural geometry from validated parameters, and derive mesh, collision and markers from the same values so they cannot drift apart.

## Example: a hinged part

A pinball flipper shows how these fit together:

```text
Flipper (Node3D)
  Base (StaticBody3D)
  PivotBody (RigidBody3D)
    MeshInstance3D
    CollisionShape3D
    TipMarker (Marker3D)
  HingeJoint3D
  FlipperController (Node)
```

The root exposes a typed `actuate(pressed: bool)`; the controller drives the joint's motor and limits; the physics body owns movement, and the mesh, collision and marker move with it. Place the hinge origin and axis on the pivot geometry and check rest and active angles and left/right mirroring in the running game.

## Visual review

- Look through the gameplay camera and from orthographic top and side views.
- Check that objects sit on their surfaces, with no floating meshes, unintended overlap, seams or flipped normals.
- Check repeated pieces for consistent dimensions, alignment and symmetry.
- Run with `--debug-collisions` to check collision at seams, curves and fast contacts.
- Judge readability with gameplay effects on. Only a running scene is a visual test; reading the `.tscn` is not.
