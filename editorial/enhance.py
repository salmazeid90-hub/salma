"""Photo enhancement for the editorial: faithful upscaling + gentle grading.

Upscaling uses Real-ESRGAN "general v3" (a small, conservative model), run
with onnxruntime. The PyTorch weights are converted to ONNX here without
needing PyTorch. The denoise strength is set by blending the two official
weight sets (x4v3 and wdn-x4v3), exactly like Real-ESRGAN's own -dn option.

The upscaled photo is then blended with a plain Lanczos upscale, so skin keeps its
real texture and nothing is invented (no face-restoration model is used).
"""
import io
import pickle
import zipfile
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

ROOT = Path(__file__).resolve().parent
MODELS = ROOT / "cache" / "models"
RELEASE = "https://github.com/xinntao/Real-ESRGAN/releases/download/v0.2.5.0/"


# ---- read a PyTorch .pth without torch ---------------------------------------
class _Dict(dict):
    """dict that also accepts the attributes PyTorch pickles onto OrderedDict"""

def load_pth(path):
    zf = zipfile.ZipFile(path)
    prefix = zf.namelist()[0].split("/")[0]
    dtypes = {"FloatStorage": np.float32, "HalfStorage": np.float16}

    def rebuild(storage, offset, size, stride, *a):
        arr = storage[offset:]
        return np.lib.stride_tricks.as_strided(
            arr, shape=size, strides=[s * arr.itemsize for s in stride]).copy()

    class U(pickle.Unpickler):
        def find_class(self, mod, name):
            if name == "_rebuild_tensor_v2":
                return rebuild
            if name.endswith("Storage"):
                return name
            if name == "OrderedDict":
                return _Dict
            return super().find_class(mod, name)

        def persistent_load(self, pid):
            _, stype, key, _, _ = pid
            raw = zf.read(f"{prefix}/data/{key}")
            return np.frombuffer(raw, dtype=dtypes[stype])

    return U(io.BytesIO(zf.read(f"{prefix}/data.pkl"))).load()


def build_onnx(sd, out_path):
    import onnx
    from onnx import TensorProto, helper, numpy_helper

    nodes, inits = [], []
    n_layers = max(int(k.split(".")[1]) for k in sd) + 1
    x = "input"
    for i in range(n_layers):
        w = sd[f"body.{i}.weight"].astype(np.float32)
        if w.ndim == 4:
            inits += [numpy_helper.from_array(w, f"w{i}"),
                      numpy_helper.from_array(sd[f"body.{i}.bias"].astype(np.float32), f"b{i}")]
            nodes.append(helper.make_node("Conv", [x, f"w{i}", f"b{i}"], [f"c{i}"], pads=[1, 1, 1, 1]))
            x = f"c{i}"
        else:  # PReLU, one slope per channel
            inits.append(numpy_helper.from_array(w.reshape(-1, 1, 1), f"p{i}"))
            nodes.append(helper.make_node("PRelu", [x, f"p{i}"], [f"a{i}"]))
            x = f"a{i}"
    nodes.append(helper.make_node("DepthToSpace", [x], ["ps"], blocksize=4, mode="CRD"))
    inits.append(numpy_helper.from_array(np.array([1, 1, 4, 4], np.float32), "scales"))
    nodes.append(helper.make_node("Resize", ["input", "", "scales"], ["up"], mode="nearest"))
    nodes.append(helper.make_node("Add", ["ps", "up"], ["output"]))
    g = helper.make_graph(
        nodes, "srvgg",
        [helper.make_tensor_value_info("input", TensorProto.FLOAT, [1, 3, None, None])],
        [helper.make_tensor_value_info("output", TensorProto.FLOAT, [1, 3, None, None])],
        inits)
    m = helper.make_model(g, opset_imports=[helper.make_opsetid("", 13)])
    m.ir_version = 8
    onnx.save(m, out_path)


_session = None


def sr_session(denoise=0.5):
    global _session
    if _session:
        return _session
    import onnxruntime as ort
    import urllib.request
    MODELS.mkdir(parents=True, exist_ok=True)
    onnx_path = MODELS / f"realesr-general-x4v3-dn{denoise:.2f}.onnx"
    if not onnx_path.exists():
        sds = []
        for name in ["realesr-general-x4v3", "realesr-general-wdn-x4v3"]:
            p = MODELS / f"{name}.pth"
            if not p.exists():
                urllib.request.urlretrieve(RELEASE + name + ".pth", p)
            d = load_pth(p)
            sds.append(d.get("params_ema", d.get("params", d)))
        # Real-ESRGAN's dni: weight on the sharp model = denoise strength
        sd = {k: denoise * sds[0][k] + (1 - denoise) * sds[1][k] for k in sds[0]}
        build_onnx(sd, str(onnx_path))
    so = ort.SessionOptions()
    so.intra_op_num_threads = 4
    _session = ort.InferenceSession(str(onnx_path), so, providers=["CPUExecutionProvider"])
    return _session


def upscale4(img: Image.Image, tile=256, pad=12) -> Image.Image:
    sess = sr_session()
    a = np.asarray(img.convert("RGB"), np.float32) / 255.0
    h, w, _ = a.shape
    out = np.zeros((h * 4, w * 4, 3), np.float32)
    for y0 in range(0, h, tile):
        for x0 in range(0, w, tile):
            y1, x1 = min(y0 + tile, h), min(x0 + tile, w)
            ya, xa = max(y0 - pad, 0), max(x0 - pad, 0)
            yb, xb = min(y1 + pad, h), min(x1 + pad, w)
            patch = a[ya:yb, xa:xb].transpose(2, 0, 1)[None]
            res = sess.run(None, {"input": patch})[0][0].transpose(1, 2, 0)
            out[y0 * 4:y1 * 4, x0 * 4:x1 * 4] = res[(y0 - ya) * 4:(y0 - ya + y1 - y0) * 4,
                                                    (x0 - xa) * 4:(x0 - xa + x1 - x0) * 4]
    return Image.fromarray((np.clip(out, 0, 1) * 255 + 0.5).astype(np.uint8))


# ---- grading -------------------------------------------------------------------
def srgb_to_lin(c):
    c = c / 255.0
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def lin_to_srgb(c):
    c = np.clip(c, 0, 1)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - 0.055) * 255


def grade(rgb, skin_patch, target_skin, strength=0.6, exposure=1.0):
    """Nudge white balance/exposure so skin tones match across the series."""
    x0, y0, x1, y1 = skin_patch
    lin = srgb_to_lin(rgb.astype(np.float32))
    skin = np.median(lin[y0:y1, x0:x1].reshape(-1, 3), 0)
    tgt = srgb_to_lin(np.array(target_skin, np.float32))
    gain = (tgt / np.maximum(skin, 1e-4)) ** strength
    gain = np.clip(gain, 0.8, 1.25) * exposure
    return lin_to_srgb(lin * gain)


def local_contrast(img: Image.Image, amount=0.18, radius=40):
    """Soft clarity: boost mid-frequency luminance contrast a little."""
    a = np.asarray(img, np.float32)
    blur = np.asarray(img.filter(ImageFilter.GaussianBlur(radius)), np.float32)
    out = a + (a - blur) * amount
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8))


def enhance(src: Image.Image, crop_box, skin_patch, target_skin, scale, exposure=1.0):
    """Return the graded, upscaled crop of `src` (crop_box in source px) at `scale`."""
    x0, y0, x1, y1 = crop_box
    graded = Image.fromarray(grade(np.asarray(src), skin_patch, target_skin,
                                   exposure=exposure).astype(np.uint8))
    crop = graded.crop(crop_box)
    size = (round((x1 - x0) * scale), round((y1 - y0) * scale))
    sr = upscale4(crop).resize(size, Image.LANCZOS)
    plain = crop.resize(size, Image.LANCZOS)
    # 70 % model, 30 % plain: crisp edges, real skin texture
    out = Image.blend(plain, sr, 0.7)
    return local_contrast(out)
