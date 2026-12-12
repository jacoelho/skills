"""Check an exported GLB or glTF against the units in a spec; exit 1 when a check fails.

Usage: python3 check_gltf.py model.glb --spec spec.json [--out report.json]
   or: blender -b --python-exit-code 1 --python check_gltf.py -- model.glb --spec spec.json
Bounds in the spec are in Blender build coordinates; the check maps them to glTF Y-up as (x, z, -y) and compares them with each node's vertex bounds plus its translation.
"""
import argparse
import json
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from asset_parts import is_part, unit_errors  # noqa: E402  # blender --python does not put the script's folder on sys.path


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    parser = argparse.ArgumentParser(prog="check_gltf.py")
    parser.add_argument("path")
    parser.add_argument("--spec", required=True)
    parser.add_argument("--out")
    return parser.parse_args(argv)


def load_gltf(path):
    with open(path, "rb") as handle:
        data = handle.read()
    if data[:4] == b"glTF":
        length = struct.unpack_from("<I", data, 12)[0]
        return json.loads(data[20:20 + length])
    return json.loads(data)


def to_gltf(low, high):
    return [low[0], low[2], -high[1]], [high[0], high[2], -low[1]]


def close(a, b, tol):
    return all(abs(x - y) <= tol for x, y in zip(a, b))


def check_node(node, gltf, unit, tol):
    result = {"ok": True}
    translation = node.get("translation", [0, 0, 0])
    pivot = unit.get("pivot", [0, 0, 0])
    expected_translation = [pivot[0], pivot[2], -pivot[1]]
    if not close(translation, expected_translation, tol) or "rotation" in node or "scale" in node:
        result.update(ok=False, transform={"translation": translation, "expected": expected_translation,
                                           "rotation": node.get("rotation"), "scale": node.get("scale")})
    if "mesh" not in node:
        result.update(ok=False, detail="node has no mesh")
        return result
    primitives = gltf["meshes"][node["mesh"]]["primitives"]
    accessors = gltf["accessors"]
    triangles = sum(accessors[p["indices"]]["count"] // 3 if "indices" in p else accessors[p["attributes"]["POSITION"]]["count"] // 3
                    for p in primitives)
    low = [translation[i] + min(accessors[p["attributes"]["POSITION"]]["min"][i] for p in primitives) for i in range(3)]
    high = [translation[i] + max(accessors[p["attributes"]["POSITION"]]["max"][i] for p in primitives) for i in range(3)]
    result.update(primitives=len(primitives), triangles=triangles, min=[round(c, 6) for c in low], max=[round(c, 6) for c in high])
    if "primitives" in unit and len(primitives) != unit["primitives"]:
        result.update(ok=False, expected_primitives=unit["primitives"])
    if any(p.get("mode", 4) != 4 for p in primitives):
        result.update(ok=False, detail="primitive is not a triangle list")
    if "min" in unit:
        exp_low, exp_high = to_gltf(unit["min"], unit["max"])
        result.update(expected_min=exp_low, expected_max=exp_high)
        if not (close(low, exp_low, tol) and close(high, exp_high, tol)):
            result["ok"] = False
    return result


def main():
    args = parse_args()
    with open(args.spec, encoding="utf-8") as handle:
        spec = json.load(handle)
    errors = unit_errors(spec)
    if errors:
        raise SystemExit("check_gltf.py: invalid spec: " + "; ".join(errors))
    units, tol = spec["units"], spec.get("tolerance", 1e-4)
    gltf = load_gltf(args.path)
    roots = gltf["scenes"][gltf.get("scene", 0)]["nodes"]
    nodes = {gltf["nodes"][i]["name"]: gltf["nodes"][i] for i in roots}
    checks = {"node_names": {"ok": sorted(nodes) == sorted(units), "found": sorted(nodes), "expected": sorted(units)}}
    for name, unit in units.items():
        if name in nodes:
            checks[f"unit:{name}"] = check_node(nodes[name], gltf, unit, tol)
    double_sided = [m.get("name") for m in gltf.get("materials", []) if m.get("doubleSided", False)]
    checks["single_sided"] = {"ok": not double_sided, "double_sided_materials": double_sided}
    visible = sum(c.get("triangles", 0) for n, c in checks.items() if n.startswith("unit:") and is_part(n[5:]))
    budget = spec.get("max_triangles")
    checks["triangles"] = {"ok": budget is None or visible <= budget, "visible_total": visible, "budget": budget}
    report = {"file": args.path, "ok": all(c["ok"] for c in checks.values()), "checks": checks}
    text = json.dumps(report, indent=2)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as handle:
            handle.write(text + "\n")
    else:
        print(text)
    for name, check in checks.items():
        print(f"{'PASS' if check['ok'] else 'FAIL'} {name}")
    sys.exit(0 if report["ok"] else 1)


main()
