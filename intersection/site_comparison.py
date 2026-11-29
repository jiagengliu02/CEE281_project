"""Render the aerial and simulated views of Westwood and Le Conte used in Figure 1."""
import argparse
import hashlib
import io
import json
from pathlib import Path
from urllib.request import urlopen
import warnings

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, Polygon
from PIL import Image

from .geometry import sample
from .model import simulate
from .render_review import draw_road
from .verify import rectangle

ROOT = Path(__file__).resolve().parents[1]
OUTPUT_DIR = ROOT / "results" / "westwood_leconte"
AERIAL_URL = (
    "https://services.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/export"
    "?bbox=-118.4467%2C34.0626%2C-118.4440%2C34.0648&bboxSR=4326&imageSR=3857"
    "&size=1400%2C1400&format=jpg&f=image"
)
PUBLISHED_IMAGE_SHA256 = "4a66829033d5ec3af279412ecf5560f563ccd73cde1962c177fbdb59c799794a"


def load_aerial(path):
    if path is None:
        with urlopen(AERIAL_URL, timeout=60) as response:
            data = response.read()
    else:
        data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != PUBLISHED_IMAGE_SHA256:
        warnings.warn("The image differs from the January 2026 Esri/Vantor export. "
                      "Check the image date and attribution before reusing the caption.")
    with Image.open(io.BytesIO(data)) as image:
        return image.convert("RGB")


def render(aerial, output):
    record = OUTPUT_DIR / "data.json"
    if record.exists():
        run = json.loads(record.read_text())
    else:
        config = json.loads((ROOT / "intersection/configs/default.json").read_text())
        run = simulate(config)
    network = run["network"]
    frame = min(run["frames"], key=lambda entry: abs(entry["t"] - 84))
    fig = plt.figure(figsize=(6.5, 2.4), facecolor="white")
    photo = fig.add_axes([0, .005, .488, .86])
    model = fig.add_axes([.512, .005, .488, .86])
    left, bottom, right, top = network["aerial_bounds"]
    photo.imshow(aerial, extent=(left, right, bottom, top), origin="upper",
                 interpolation="lanczos")
    draw_road(model, network)
    for line in model.lines:
        line.set_linewidth(line.get_linewidth() / 2)
    for car in frame["cars"]:
        route = network["routes"][car[1]]
        model.add_patch(Polygon(rectangle(route, car[2]), facecolor="#62bfdd",
                                edgecolor="#193e54", linewidth=.45, zorder=7))
    for ped in frame["peds"]:
        x, y, _ = sample(network["ped_paths"][ped[1]], ped[2])
        model.add_patch(Circle((x, y), .6, facecolor="#ffc85c", edgecolor="#603d15",
                               linewidth=.35, zorder=8))
    for ax, label in [(photo, "(a)   Aerial image"),
                      (model, f"(b)   Simulation at {frame['t']:g} s")]:
        ax.set(xlim=(-46, 46), ylim=(-30, 30), aspect="equal", xticks=[], yticks=[])
        for spine in ax.spines.values():
            spine.set_visible(False)
        ax.set_title(label, loc="left", fontsize=10.5, fontweight="semibold",
                     color="#203443", pad=4)
    output.parent.mkdir(parents=True, exist_ok=True)
    with matplotlib.rc_context({"pdf.fonttype": 42}):
        fig.savefig(output, dpi=300, bbox_inches="tight", pad_inches=.008)
    plt.close(fig)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--aerial", type=Path, help="use a saved 1400 x 1400 Esri export")
    parser.add_argument("--output", type=Path, default=OUTPUT_DIR / "westwood_site_comparison.pdf")
    args = parser.parse_args()
    render(load_aerial(args.aerial), args.output)
    print(args.output)
