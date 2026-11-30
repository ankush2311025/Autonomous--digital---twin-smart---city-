"""Builds SUMO network (city.net.xml) and seeded baseline routes (city.rou.xml)."""

from __future__ import annotations

import random
import shutil
import subprocess
from pathlib import Path
from typing import List, Tuple
import xml.etree.ElementTree as ET

SUMO_DIR = Path(__file__).resolve().parent

# Standard cross-city routes traversing the 2x3 grid
CORRIDOR_ROUTES: List[Tuple[str, ...]] = [
    ("W1_J1", "J1_J2", "J2_J3", "J3_E1"),
    ("E1_J3", "J3_J2", "J2_J1", "J1_W1"),
    ("W2_J4", "J4_J5", "J5_J6", "J6_E2"),
    ("E2_J6", "J6_J5", "J5_J4", "J4_W2"),
    ("N1_J1", "J1_J4", "J4_S1"),
    ("S1_J4", "J4_J1", "J1_N1"),
    ("N2_J2", "J2_J5", "J5_S2"),
    ("S2_J5", "J5_J2", "J2_N2"),
    ("N3_J3", "J3_J6", "J6_S3"),
    ("S3_J6", "J6_J3", "J3_N3"),
    # Turning routes across the grid
    ("W1_J1", "J1_J4", "J4_J5", "J5_E2" if False else "J5_J6", "J6_E2"),
    ("N1_J1", "J1_J2", "J2_J5", "J5_S2"),
    ("S1_J4", "J4_J5", "J5_J2", "J2_J3", "J3_E1"),
    ("E1_J3", "J3_J6", "J6_J5", "J5_J4", "J4_W2"),
]


def generate_routes_xml(seed: int = 42, duration_s: int = 1200, demand_per_min: int = 18) -> Path:
    """Create a deterministic seeded city.rou.xml file without external tools."""
    rng = random.Random(seed)
    root = ET.Element("routes")

    ET.SubElement(
        root,
        "vType",
        id="car",
        accel="2.6",
        decel="4.5",
        sigma="0.5",
        length="4.5",
        minGap="2.5",
        maxSpeed="13.89",
        color="0.2,0.6,0.9",
    )
    ET.SubElement(
        root,
        "vType",
        id="emergency",
        vClass="emergency",
        accel="3.5",
        decel="5.0",
        sigma="0.2",
        length="6.0",
        minGap="2.0",
        maxSpeed="19.44",
        color="1.0,0.15,0.15",
        guiShape="emergency",
    )

    for idx, edges in enumerate(CORRIDOR_ROUTES):
        ET.SubElement(root, "route", id=f"r_{idx}", edges=" ".join(edges))

    # Deterministic Poisson-like vehicle arrivals
    spawn_prob_per_s = demand_per_min / 60.0
    veh_idx = 0
    for t in range(0, duration_s):
        # Allow up to 2 spawns per second under high demand
        if rng.random() < spawn_prob_per_s:
            route_id = f"r_{rng.randrange(len(CORRIDOR_ROUTES))}"
            ET.SubElement(
                root,
                "vehicle",
                id=f"veh_{veh_idx}",
                type="car",
                route=route_id,
                depart=f"{t}.00",
                departLane="best",
                departSpeed="max",
            )
            veh_idx += 1

    out_path = SUMO_DIR / "city.rou.xml"
    tree = ET.ElementTree(root)
    ET.indent(tree, space="    ")
    tree.write(out_path, encoding="utf-8", xml_declaration=True)
    return out_path


def build_sumo_network() -> bool:
    """Compile city.net.xml using SUMO's netconvert if installed."""
    netconvert = shutil.which("netconvert")
    if not netconvert:
        try:
            import sumo  # type: ignore

            sumo_home = getattr(sumo, "SUMO_HOME", None)
            if sumo_home:
                for ext in (".exe", ""):
                    cand = Path(sumo_home) / "bin" / f"netconvert{ext}"
                    if cand.exists():
                        netconvert = str(cand)
                        break
        except Exception:
            pass
    if not netconvert:
        return False

    cmd = [
        netconvert,
        "--node-files", str(SUMO_DIR / "city.nod.xml"),
        "--edge-files", str(SUMO_DIR / "city.edg.xml"),
        "--output-file", str(SUMO_DIR / "city.net.xml"),
        "--default.lanenumber", "2",
        "--default.speed", "13.89",
        "--no-turnarounds", "true",
        "--tls.default-type", "static",
    ]
    subprocess.run(cmd, check=True)
    return True


if __name__ == "__main__":
    generate_routes_xml()
    built = build_sumo_network()
    print(f"Routes generated. netconvert built city.net.xml: {built}")
