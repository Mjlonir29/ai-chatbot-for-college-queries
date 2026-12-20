"""Render sketchbook notebook background and hand-drawn mascot art for PPT slides."""

from __future__ import annotations

from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, Ellipse, FancyBboxPatch, Polygon
from PIL import Image, ImageDraw

OUT_DIR = Path(__file__).resolve().parent / "assets"
OUT_DIR.mkdir(parents=True, exist_ok=True)


def make_notebook_bg() -> None:
    """Create a crisp 16:9 (1920x1080) warm cream dot-grid + ruled notebook background."""
    w, h = 1920, 1080
    img = Image.new("RGB", (w, h), (253, 248, 239))  # #FDF8EF
    draw = ImageDraw.Draw(img)

    # Faint horizontal ruled notebook lines
    for y in range(72, h, 42):
        draw.line([(0, y), (w, y)], fill=(231, 229, 222), width=1)

    # Subtle blue dot grid
    for x in range(36, w, 40):
        for y in range(36, h, 40):
            draw.ellipse([(x - 1, y - 1), (x + 1, y + 1)], fill=(196, 212, 238))

    # Faint red vertical notebook margin line
    draw.line([(74, 0), (74, h)], fill=(244, 188, 188), width=2)

    img.save(OUT_DIR / "slide_bg_notebook.png")


def make_mascot_art() -> None:
    """Render the signature CampusAssist AI graduation-cap robot mascot as a crisp PNG."""
    fig, ax = plt.subplots(figsize=(5.2, 4.2), facecolor="#FFFBEB")
    ax.set_facecolor("#FFFBEB")
    ax.set_xlim(0, 340)
    ax.set_ylim(250, 0)  # Invert Y to match SVG coords
    ax.axis("off")

    ink = "#1E293B"

    # Dashed orbit connectors
    ax.plot([48, 130], [110, 105], ls="--", color="#94A3B8", lw=1.8)
    ax.plot([290, 215], [105, 105], ls="--", color="#94A3B8", lw=1.8)
    ax.plot([65, 140], [196, 182], ls="--", color="#94A3B8", lw=1.8)

    # Sparkles
    star = Polygon([[40, 34], [43, 42], [51, 45], [43, 48], [40, 56], [37, 48], [29, 45], [37, 42]],
                   closed=True, fc="#FEF08A", ec=ink, lw=1.8)
    ax.add_patch(star)
    star2 = Polygon([[298, 168], [300, 174], [306, 176], [300, 178], [298, 184], [296, 178], [290, 176], [296, 174]],
                    closed=True, fc="#BAE6FD", ec=ink, lw=1.6)
    ax.add_patch(star2)
    ax.add_patch(Circle((292, 42), 6, fc="#FBCFE8", ec=ink, lw=1.8))

    # Orbiting Badges
    ax.add_patch(FancyBboxPatch((22, 98), 44, 44, boxstyle="round,pad=2,rounding_size=10", fc="#BAE6FD", ec=ink, lw=2))
    ax.add_patch(Circle((44, 117), 9, fc="#FFFFFF", ec=ink, lw=1.8))
    ax.add_patch(Circle((44, 117), 3.2, fc="#2563EB", ec="none"))

    ax.add_patch(FancyBboxPatch((272, 86), 44, 44, boxstyle="round,pad=2,rounding_size=10", fc="#BBF7D0", ec=ink, lw=2))
    ax.add_patch(Circle((294, 106), 9, fc="#FEF08A", ec=ink, lw=1.8))
    ax.plot([289, 299], [120, 120], color=ink, lw=2.2, solid_capstyle="round")

    ax.add_patch(FancyBboxPatch((34, 174), 42, 42, boxstyle="round,pad=2,rounding_size=10", fc="#E9D5FF", ec=ink, lw=2))
    ax.plot([46, 52, 64], [196, 202, 188], color="#15803D", lw=3, solid_capstyle="round", solid_joinstyle="round")

    # Floor shadow
    ax.add_patch(Ellipse((170, 224), 112, 16, fc=(30 / 255, 41 / 255, 59 / 255, 0.14), ec="none"))

    # Graduation Cap
    cap_top = Polygon([[124, 56], [170, 36], [216, 56], [170, 73]], closed=True, fc="#2563EB", ec=ink, lw=2.3)
    ax.add_patch(cap_top)
    cap_base = Polygon([[144, 63], [144, 78], [170, 84], [196, 78], [196, 63]], closed=True, fc="#1D4ED8", ec=ink, lw=2.0)
    ax.add_patch(cap_base)
    ax.plot([212, 212], [57, 79], color="#F59E0B", lw=2.5, solid_capstyle="round")
    ax.add_patch(Circle((212, 81), 3.8, fc="#F59E0B", ec=ink, lw=1.5))

    # Robot Head & Ears
    ax.add_patch(FancyBboxPatch((110, 104), 12, 24, boxstyle="round,pad=0,rounding_size=5", fc="#FEF08A", ec=ink, lw=2))
    ax.add_patch(FancyBboxPatch((218, 104), 12, 24, boxstyle="round,pad=0,rounding_size=5", fc="#FEF08A", ec=ink, lw=2))
    ax.add_patch(FancyBboxPatch((122, 80), 96, 72, boxstyle="round,pad=0,rounding_size=18", fc="#FFFFFF", ec=ink, lw=2.6))
    ax.add_patch(FancyBboxPatch((135, 94), 70, 44, boxstyle="round,pad=0,rounding_size=10", fc="#EFF6FF", ec=ink, lw=2.0))

    # Eyes & Smile
    ax.add_patch(Circle((155, 113), 5.8, fc=ink, ec="none"))
    ax.add_patch(Circle((185, 113), 5.8, fc=ink, ec="none"))
    xs = [159 + i * 2.2 for i in range(11)]
    ys = [125 + 6.5 * (1 - ((x - 170) / 11) ** 2) for x in xs]
    ax.plot(xs, ys, color="#2563EB", lw=2.8, solid_capstyle="round")

    # Robot Body
    ax.add_patch(FancyBboxPatch((134, 158), 72, 50, boxstyle="round,pad=0,rounding_size=14", fc="#FEF08A", ec=ink, lw=2.5))
    ax.add_patch(FancyBboxPatch((150, 170), 40, 22, boxstyle="round,pad=0,rounding_size=6", fc="#FFFFFF", ec=ink, lw=1.8))
    ax.plot([158, 182], [181, 181], color="#0F766E", lw=2.6, solid_capstyle="round")

    # Waving Arms
    ax.plot([134, 114, 105], [172, 164, 144], color=ink, lw=3, solid_capstyle="round")
    ax.add_patch(Circle((104, 140), 6.2, fc="#BBF7D0", ec=ink, lw=2))
    ax.plot([206, 226, 234], [172, 178, 196], color=ink, lw=3, solid_capstyle="round")
    ax.add_patch(Circle((235, 199), 6.2, fc="#BBF7D0", ec=ink, lw=2))

    # Speech Bubble
    ax.add_patch(FancyBboxPatch((218, 16), 104, 34, boxstyle="round,pad=0,rounding_size=10", fc="#FFFFFF", ec=ink, lw=2.2))
    ax.text(270, 34, "Hi! Ask me!", ha="center", va="center", fontsize=11, fontweight="bold", color=ink)

    plt.tight_layout(pad=0.1)
    plt.savefig(OUT_DIR / "slide_mascot.png", dpi=220, facecolor="#FFFBEB")
    plt.close()


if __name__ == "__main__":
    make_notebook_bg()
    make_mascot_art()
    print("Slide assets generated in", OUT_DIR)
