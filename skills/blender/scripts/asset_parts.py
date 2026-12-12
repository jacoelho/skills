"""Rules the scripts share for which objects are parts, collision proxies or other engine-only objects; imported, not run.

Works under blender --python and plain python3; it imports nothing from Blender.
"""
import fnmatch
import re

GEOMETRY_TYPES = {"MESH", "CURVE", "SURFACE", "META", "FONT"}
PROXY_SUFFIXES = ("convcolonly", "colonly")
ENGINE_ONLY_SUFFIXES = PROXY_SUFFIXES + ("navmesh", "occonly", "noimp")


def has_suffix(name, suffixes):
    """Mirror Godot's suffix test: it drops trailing digits, spaces and underscores ('.' imports as '_')."""
    stem = re.sub(r"[\d\s_.]+$", "", name)
    group = "(?:" + "|".join(suffixes) + ")"
    return bool(re.search(rf"[-_]{group}$", stem, re.IGNORECASE) or re.search(rf"\${group}", stem, re.IGNORECASE))


def is_proxy(name):
    """-col and -convcol keep the mesh visible in Godot, so they count as parts, not proxies."""
    return has_suffix(name, PROXY_SUFFIXES)


def is_part(name):
    """Godot shows the mesh: no collision-only, navmesh, occluder-only or not-imported suffix."""
    return not has_suffix(name, ENGINE_ONLY_SUFFIXES)


def matches(name, pattern):
    """Part names in a spec are shell globs: Bolt.* matches every bolt, * every part. Globs never match engine-only objects."""
    return is_part(name) and fnmatch.fnmatchcase(name, pattern)


def unit_errors(spec):
    """Problems with the spec's 'units', each naming its unit and key; ship_model.py and check_gltf.py refuse a spec that has any."""
    units = spec.get("units")
    if not isinstance(units, dict) or not units:
        return ["'units' must map each unit name to its entry"]
    errors = []
    for name, unit in units.items():
        if not isinstance(unit, dict):
            errors.append(f"unit {name}: entry must be an object")
            continue
        parts = unit.get("parts")
        if not is_part(name):
            if "parts" in unit:
                errors.append(f"unit {name}: an engine-only unit ships the object of its own name and takes no 'parts'")
        elif not (isinstance(parts, list) and parts and all(isinstance(p, str) for p in parts)):
            errors.append(f"unit {name}: 'parts' must be a non-empty list of name globs")
        for key in ("pivot", "min", "max"):
            value = unit.get(key, [0, 0, 0])
            if not (isinstance(value, list) and len(value) == 3 and all(isinstance(c, (int, float)) for c in value)):
                errors.append(f"unit {name}: '{key}' must be three numbers")
        if ("min" in unit) != ("max" in unit):
            errors.append(f"unit {name}: 'min' and 'max' must be given together")
        if not isinstance(unit.get("primitives", 1), int):
            errors.append(f"unit {name}: 'primitives' must be an integer")
    return errors


def visible_geometry(objects):
    """A metaball named with a .NNN suffix merges into its family's base object and evaluates to nothing itself."""
    return [o for o in objects if o.type in GEOMETRY_TYPES and o.visible_get()
            and not (o.type == "META" and re.search(r"\.\d+$", o.name))]
