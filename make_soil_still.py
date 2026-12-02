"""Draws the first-load background picture: the EMPTY farm (sky, three hills, bare ploughed soil),
seen from the same camera, with the same shapes, as the 3D farm in farm_component/index.html.

It is painted pixel by pixel with the scene's own maths (no 3D screenshot), and the colours are
matched to a real screenshot of the login page. The page shows it at once, then the live 3D
farm fades in on top without a jump.

Run:  python make_soil_still.py   ->  farm_soil.webp (wide screens), farm_soil_tall.webp (phones)
"""
import math

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

CAM, TARGET = np.array([0.0, 9.5, 19.0]), np.array([0.0, 2.0, -8.0])
SUN = np.array([-0.55, 0.3, -1.0]) / np.linalg.norm([-0.55, 0.3, -1.0])
FOG_DENSITY = .016
HILLS = [  # zFront, depth, height, seed, f, top colour, lower colour   (shapes as in hill(...))
    (-150, 90, 34, 4.1, .016, (168, 182, 168), (196, 196, 178)),
    (-110, 70, 22, 2.3, .022, (128, 146, 110), (170, 172, 140)),
    (-78, 50, 12, 1.1, .03, (92, 121, 66), (58, 86, 45)),
]
MIST = np.array([206, 191, 157.0])            # haze at the foot of the hills (measured)
SOIL_NEAR = np.array([112, 78, 52.0])         # bare soil close to the camera (measured)
SOIL_FAR = np.array([214, 196, 162.0])        # soil far away, inside the morning haze (measured)
rng = np.random.default_rng(7)


class Camera:
    def __init__(self, w, h, fov):
        self.w, self.h = w, h
        self.f = (TARGET - CAM) / np.linalg.norm(TARGET - CAM)
        self.r = np.cross(self.f, [0, 1, 0]); self.r /= np.linalg.norm(self.r)
        self.u = np.cross(self.r, self.f)
        self.t = math.tan(math.radians(fov) / 2)
        self.aspect = w / h

    def rays(self):
        xs = (np.arange(self.w) + .5) / self.w * 2 - 1
        ys = 1 - (np.arange(self.h) + .5) / self.h * 2
        X, Y = np.meshgrid(xs * self.t * self.aspect, ys * self.t)
        d = self.f[None, None] + X[..., None] * self.r + Y[..., None] * self.u
        return d / np.linalg.norm(d, axis=2, keepdims=True)

    def project(self, P):                       # P: (..., 3) -> screen x, y, depth
        d = P - CAM
        z = d @ self.f
        x, y = (d @ self.r) / z, (d @ self.u) / z
        return self.w / 2 + x / (self.t * self.aspect) * self.w / 2, self.h / 2 - y / self.t * self.h / 2, z


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def hash2(ix, iz, s):
    v = np.sin(ix * 127.1 + iz * 311.7 + s * 74.7) * 43758.5453
    return v - np.floor(v)


def value_noise(x, z, s):
    ix, iz = np.floor(x), np.floor(z)
    fx, fz = x - ix, z - iz
    ux, uz = fx * fx * (3 - 2 * fx), fz * fz * (3 - 2 * fz)
    a, b = hash2(ix, iz, s), hash2(ix + 1, iz, s)
    c, d = hash2(ix, iz + 1, s), hash2(ix + 1, iz + 1, s)
    return (a + (b - a) * ux) * (1 - uz) + (c + (d - c) * ux) * uz


@np.errstate(invalid="ignore", over="ignore")
def paint(w, h, fov):
    cam = Camera(w, h, fov)
    D = cam.rays()

    # ---- sky (shader formula, then toned to the screenshot: paler blue, warm glow from the sun) ----
    hgt = D[..., 1]
    zen, mid, hor = np.array([.62, .72, .80]), np.array([.80, .84, .86]), np.array([.97, .86, .70])
    sky = hor + (mid - hor) * smooth(0, .18, hgt)[..., None]
    sky = sky + (zen - sky) * smooth(.18, .7, hgt)[..., None]
    s = np.clip(D @ SUN, 0, 1)
    sky = sky + np.array([1, .9, .75]) * (s ** 6 * .55)[..., None] + np.array([1, .97, .9]) * (s ** 40 * .5)[..., None]
    img = np.clip(sky, 0, 1) * 255

    # ---- hills, far to near: top outline per pixel column, then a soft vertical colour ramp ----
    cols = np.arange(w)
    for zf, depth, height, seed, f, top_c, low_c in HILLS:
        xs = np.linspace(-300, 300, 2400)
        wave = .55 + .3 * np.sin(xs * f + seed) + .15 * np.sin(xs * f * 2.3 + seed * 1.7)
        top = np.full(w, np.inf)
        for u in np.linspace(0, 1, 40):
            rise = min(1, u / .7); shape = rise * rise * (3 - 2 * rise)
            P = np.stack([xs, height * shape * wave, np.full_like(xs, zf - u * depth)], axis=1)
            sx, sy, _ = cam.project(P)
            order = np.argsort(sx)
            top = np.minimum(top, np.interp(cols, sx[order], sy[order], left=np.inf, right=np.inf))
        base_y = cam.project(np.array([[0, 0, zf]]))[1][0]
        Y = np.arange(h)[:, None]
        inside = Y >= top[None, :]
        k = np.clip((Y - top[None, :]) / np.maximum(base_y - top[None, :], 1), 0, 1)   # 0 at the ridge, 1 at the foot
        c = np.array(top_c) + (np.array(low_c) - np.array(top_c)) * np.clip(k * 1.4, 0, 1)[..., None]
        c = c + (MIST - c) * (smooth(.55, 1.0, k) * .85)[..., None]                    # haze at the foot
        lit = 1 + .10 * (1 - cols / w)[None, :, None]                                   # sun from the left
        img = np.where(inside[..., None], np.clip(c * lit, 0, 255), img)

    # ---- bare soil: every pixel below the horizon hits the ground; texture lives on the ground ----
    far_y = cam.project(np.array([[0, 0, -78]]))[1][0]
    t = np.where(D[..., 1] < 0, -CAM[1] / np.minimum(D[..., 1], -1e-6), np.inf)
    gx, gz = CAM[0] + D[..., 0] * t, CAM[2] + D[..., 2] * t
    ground = np.isfinite(t) & (gz > -78) & (np.arange(h)[:, None] >= far_y - 1)
    dist = np.where(ground, t, 300)
    # clods and grain (foreshortened naturally because they are in world units)
    n = (value_noise(gx * 9, gz * 9, 1) * .45 + value_noise(gx * 22, gz * 22, 2) * .35 + value_noise(gx * 2.2, gz * 2.2, 3) * .2)
    clod = np.clip((value_noise(gx * 6.5, gz * 6.5, 4) - .62) * 4, 0, 1)
    tex = .80 + .34 * n + .22 * clod
    # ploughed furrows across the field (|x| < 60, z > -70): light on the sun side of each ridge
    fur = np.where((np.abs(gx) < 60) & (gz > -70), np.cos(gx * 2.1) * np.sign(np.sin(gx * 2.1)) * .045, 0)
    tex = tex * (1 + fur)
    # same fog as the scene; the near colour also brightens on the sun side (left)
    fog = 1 - np.exp(-(FOG_DENSITY * dist) ** 2)
    near = SOIL_NEAR[None, None] * tex[..., None] * (1 + .12 * (1 - cols / w))[None, :, None]
    soil = near + (SOIL_FAR - near) * fog[..., None] ** .8
    mist_band = smooth(far_y + 28, far_y - 4, np.arange(h))[:, None, None] * .7         # soft mist on the far edge
    soil = soil + (MIST - soil) * mist_band
    img = np.where(ground[..., None], np.clip(soil, 0, 255), img)

    im = Image.fromarray(img.astype(np.uint8)).filter(ImageFilter.GaussianBlur(.6))

    # ---- a few dry grass tufts, as in the scene (smaller and fainter far away) ----
    dr = ImageDraw.Draw(im, "RGBA")
    for _ in range(320 if w > h else 160):
        edge = rng.random() < .6
        x = (rng.choice([-1, 1]) * (27 + rng.random() * 20)) if edge else (rng.random() - .5) * 60
        z = 14 - rng.random() * 60
        sx, sy, dz = cam.project(np.array([[x, 0.05, z]]))
        sx, sy, dz = sx[0], sy[0], dz[0]
        if not (0 <= sx < w and far_y < sy < h) or dz <= 0:
            continue
        size = (.45 + rng.random() * .4) / dz * (h / 2) / cam.t
        fade = math.exp(-(FOG_DENSITY * dz) ** 2)
        for _b in range(5):
            ang = (rng.random() - .5) * 1.3
            col = (int(135 + rng.random() * 45), int(125 + rng.random() * 35), int(65 + rng.random() * 25), int(170 * fade))
            dr.line([(sx, sy), (sx + math.sin(ang) * size * .6, sy - math.cos(ang) * size)], fill=col, width=max(1, int(size / 14)))
    return im


if __name__ == "__main__":
    import os
    paint(1600, 900, 45).save("farm_soil.webp", quality=80, method=6)        # laptops / desktops (fov 45)
    paint(800, 1600, 58).save("farm_soil_tall.webp", quality=80, method=6)   # phones, portrait (fov 58)
    print({f: os.path.getsize(f) for f in ("farm_soil.webp", "farm_soil_tall.webp")})
