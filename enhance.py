"""Reader image adjustments (Pillow, on worker threads). Results are cached next to the page file."""

import hashlib
import json

from PIL import Image, ImageEnhance, ImageFilter, ImageOps

from storage import S

NEUTRAL = {"bright": 100, "contrast": 100, "sat": 100, "sharp": 0, "sepia": 0, "levels": False, "gray": False,
           "invert": False}


def current():
    return {**NEUTRAL, **(S("enhance") or {})}


def tag(v):
    """Short id of these settings for cache file names; '' when nothing is changed."""
    if v == NEUTRAL:
        return ""
    return ".e" + hashlib.md5(json.dumps(v, sort_keys=True).encode()).hexdigest()[:8]


def apply(im, v):
    if im.mode in ("RGBA", "LA", "PA") or "transparency" in im.info:
        im = im.convert("RGBA")
        bg = Image.new("RGB", im.size, "white")
        bg.paste(im, mask=im.getchannel("A"))
        im = bg
    im = im.convert("RGB")
    if v["levels"]:
        im = ImageOps.autocontrast(im, cutoff=1, preserve_tone=True)
    if v["bright"] != 100:
        im = ImageEnhance.Brightness(im).enhance(v["bright"] / 100)
    if v["contrast"] != 100:
        im = ImageEnhance.Contrast(im).enhance(v["contrast"] / 100)
    if v["gray"] or v["sat"] != 100:
        im = ImageEnhance.Color(im).enhance(0 if v["gray"] else v["sat"] / 100)
    if v["sepia"]:
        im = Image.blend(im, ImageOps.colorize(ImageOps.grayscale(im), "#1e1408", "#fbeed3"), v["sepia"] / 100)
    if v["invert"]:
        im = ImageOps.invert(im)
    if v["sharp"]:
        im = im.filter(ImageFilter.UnsharpMask(radius=1.6, percent=int(v["sharp"] * 2), threshold=2))
    return im
