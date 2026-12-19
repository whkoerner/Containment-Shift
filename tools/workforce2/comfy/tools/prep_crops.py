"""Trusted reference preparation (no model-written code). Runs under ComfyUI's embedded Python (numpy + Pillow).
Input: original image + BiRefNet foreground mask (same picture, any size). Output: one padded square crop per separate
subject (largest first) in out_dir/crop_XX.png + reference_prep.json. Text/labels/panels that BiRefNet does not mark as
foreground never reach a crop; everything outside the (slightly grown) subject mask is painted neutral grey.
    python prep_crops.py original.png mask.png out_dir [max_crops]"""
import sys, json, pathlib
import numpy as np
from PIL import Image, ImageFilter


def label(b):
    try:
        from scipy import ndimage
        lab, n = ndimage.label(b, structure=np.ones((3, 3)))
        return lab, n
    except Exception:  # pure numpy/python fallback (small, downscaled mask)
        h, w = b.shape; lab = np.zeros((h, w), np.int32); n = 0
        for y in range(h):
            for x in range(w):
                if b[y, x] and not lab[y, x]:
                    n += 1; st = [(y, x)]; lab[y, x] = n
                    while st:
                        cy, cx = st.pop()
                        for dy in (-1, 0, 1):
                            for dx in (-1, 0, 1):
                                yy, xx = cy + dy, cx + dx
                                if 0 <= yy < h and 0 <= xx < w and b[yy, xx] and not lab[yy, xx]: lab[yy, xx] = n; st.append((yy, xx))
        return lab, n


def main(orig_p, mask_p, out_d, max_crops=8):
    out = pathlib.Path(out_d); out.mkdir(parents=True, exist_ok=True)
    img = Image.open(orig_p).convert("RGB"); W, H = img.size
    m = Image.open(mask_p).convert("L").resize((W, H), Image.BILINEAR)
    s = 384 / max(W, H); sw, sh = max(1, int(W * s)), max(1, int(H * s))
    small = np.asarray(m.resize((sw, sh), Image.BILINEAR)) > 100
    # close tiny gaps (claws/spines separated by antialiasing) without merging neighbouring views
    small = np.asarray(Image.fromarray(small.astype(np.uint8) * 255).filter(ImageFilter.MaxFilter(3))) > 0
    lab, n = label(small)
    comps = []
    for i in range(1, n + 1):
        ys, xs = np.nonzero(lab == i)
        area = len(ys) / float(sw * sh)
        if area < 0.002: continue
        comps.append({"label": i, "area": area, "bbox_small": [int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1]})
    comps.sort(key=lambda c: -c["area"])
    total = sum(c["area"] for c in comps) or 1.0
    full_m = m.filter(ImageFilter.MaxFilter(9))  # grow mask ~4 px so thin claws/teeth survive
    res = []
    for k, c in enumerate(comps[:int(max_crops)]):
        x0, y0, x1, y1 = [v / s for v in c["bbox_small"]]
        side = max(x1 - x0, y1 - y0) * 1.12; cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        box = [int(round(cx - side / 2)), int(round(cy - side / 2)), int(round(cx + side / 2)), int(round(cy + side / 2))]
        region = Image.new("RGB", (box[2] - box[0], box[3] - box[1]), (128, 128, 128))
        crop = img.crop(box); cm = full_m.crop(box)
        # keep only THIS component (other views that intrude into the square are greyed out)
        keep = np.zeros((sh, sw), np.uint8); keep[lab == c["label"]] = 255
        km = Image.fromarray(keep).resize((W, H), Image.NEAREST).filter(ImageFilter.MaxFilter(15)).crop(box)
        alpha = Image.fromarray(np.minimum(np.asarray(cm), np.asarray(km)))
        region.paste(crop, (0, 0), alpha)
        size = 1024 if region.size[0] < 1024 else region.size[0]
        region = region.resize((size, size), Image.LANCZOS)
        name = "crop_%02d.png" % (k + 1); region.save(out / name)
        res.append({"file": name, "rank": k + 1, "area_frac_of_image": round(c["area"], 4), "share_of_foreground": round(c["area"] / total, 3),
                    "bbox_px": [int(v / s) for v in c["bbox_small"]], "source_px": [W, H]})
    rep = {"source": str(orig_p), "components_found": len(comps), "crops": res,
           "multi_subject_sheet": len(comps) > 1, "selected": res[0]["file"] if res else None,
           "rule": "largest separate foreground subject; owner may choose another crop"}
    json.dump(rep, open(out / "reference_prep.json", "w"), indent=1); print(json.dumps(rep))


if __name__ == "__main__":
    main(*sys.argv[1:4], *(sys.argv[4:5] or [8]))
