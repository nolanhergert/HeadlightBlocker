"""Stage 3: what a pattern of gaps does to your view.  Knows nothing about strokes.

Give it two pictures of one pupil-sized window (1 = gap, 0 = electrode), one per glass,
and it returns four numbers.  Lower is better for all of them:

  ghost   brightest false spot around a lamp, beyond 0.5 mrad
  far     light thrown wider than 4 mrad (closer haze is not penalised)
  ripple  unevenness of the grey after a 2 mm blur: std / mean
  area    share of the window that is gap

HOW ghost and far WORK.  A lamp is so distant that its light arrives as a flat wave.  The
pattern delays or dims parts of that wave, and the lens of the eye turns the result into its
Fourier transform: position on the retina = angle.  We average the clear and dark lens.

These are calculations.  ITO_PHASE, DARK_T and PUPIL in settings.py are guesses, so trust
comparisons between patterns more than absolute values.

Out:  design/3_optics.png    a plain square grid put through the tests: the yardstick
Run:  python s3_optics.py
"""
import functools, os
import numpy as np, jax, jax.numpy as jnp
import settings as S
from s1_lens import DESIGN, pyplot


class Optics:
    """The tests at one resolution: `dx` mm per sample, `nfft` samples per transform."""
    def __init__(self, dx, nfft):
        self.dx, self.nfft, n = dx, nfft, int(round(S.PUPIL/dx))
        soft_disk = lambda r, radius: 1/(1+np.exp((r-radius)/dx))
        self.grid = (np.arange(n)-n/2+0.5)*dx                       # sample positions in the window
        self.pupil = soft_disk(np.hypot(*np.meshgrid(self.grid, self.grid)), S.PUPIL/2)
        self.angle = np.fft.fftfreq(nfft, dx)*S.WAVE*1e3            # mrad
        self.off_axis = np.hypot(*np.meshgrid(self.angle, self.angle))
        f = np.fft.fftfreq(nfft, self.angle[1])
        self.eye_blur = np.exp(-2*(np.pi*S.EYE_BLUR)**2*np.add.outer(f**2, f[:nfft//2+1]**2))
        d = (np.arange(n)-n//2)*dx; disk = soft_disk(np.hypot(*np.meshgrid(d, d)), 1.0)
        self.disk = np.fft.rfft2(np.fft.ifftshift(disk/disk.sum())); self.margin = int(1.0/dx)+1

    def scatter(self, front, back):
        """Light around a lamp of brightness 1, apart from the lamp itself: [angle y, angle x]."""
        gap = jnp.maximum(front, back); total = 0
        clear = jnp.exp(1j*S.ITO_PHASE*((1-front)+(1-back)))        # electrodes delay the light
        dark = S.DARK_T+(1-S.DARK_T)*gap                            # gaps stay bright
        for wave in (clear, dark):
            even = (self.pupil*wave).sum()/self.pupil.sum()         # the part that goes straight on
            spread = jnp.fft.fft2(self.pupil*(wave-even), s=(self.nfft, self.nfft))
            total += jnp.abs(spread/self.pupil.sum())**2/2
        return jnp.clip(jnp.fft.irfft2(jnp.fft.rfft2(total)*self.eye_blur, s=total.shape), 0)

    def metrics(self, front, back):
        light = self.scatter(front, back)
        ring = jnp.where(self.off_axis > 0.5, light, 0); top = ring.max()+1e-20
        gap = jnp.maximum(front, back); grey = gap+(1-gap)*S.DARK_T**2
        grey = jnp.fft.irfft2(jnp.fft.rfft2(grey)*self.disk, s=grey.shape)
        m = self.margin; grey = grey[m:-m, m:-m]                    # the blur wraps at the edges
        return dict(ghost=top*jnp.sum((ring/top)**12)**(1/12),      # a maximum with a usable slope
                    far=jnp.where(self.off_axis > 4.0, light, 0).sum(),
                    ripple=grey.std()/grey.mean(), area=gap.mean())


# For searching, for reporting.  Softer edges scatter less, so `far` itself depends on the
# resolution; its ratio to the square grid does not.  Compare ratios, at one resolution.
FAST, FINE = Optics(0.025, 512), Optics(0.0125, 1024)


def soft_gap(distance, dx):
    """1 inside a gap, 0 outside, with a soft edge so a moving line changes it smoothly."""
    return jax.nn.sigmoid((S.GAP/2-distance)/(dx/2))      # not 1/(1+exp()): its slope overflows


def square_grid(o, shift=0.0):
    """Gap pictures of 1 mm square pixels: the yardstick."""
    p = np.arange(len(o.grid))*o.dx-shift
    line = soft_gap(np.abs(p % 1-0.5), o.dx)        # same edge softness as the strokes get in stage 4
    front = jnp.tile(line, (len(p), 1)); return front, front.T


@functools.cache
def yardstick(o=FINE):
    """The square grid's numbers, averaged over three pupil positions."""
    ms = [o.metrics(*square_grid(o, s)) for s in (0, 1.625, 3.25)]
    return {k: float(np.mean([m[k] for m in ms])) for k in ms[0]}


def show_scatter(ax, light, o=FINE):
    c = np.abs(o.angle) < 8
    im = ax.imshow(np.log10(np.fft.fftshift(np.asarray(light)[c][:, c])+1e-9), vmin=-6.5, vmax=-2.5,
                   cmap="inferno", extent=[-8, 8, -8, 8], origin="lower")
    ax.add_patch(pyplot().Circle((0, 0), 4, fill=False, color="w", ls=":"))
    ax.set(title="light around a lamp (log); ring = 4 mrad", xlabel="mrad"); return im


def draw(path):
    plt = pyplot(); o = FINE; front, back = square_grid(o); gap = np.maximum(front, back)
    grey = np.fft.irfft2(np.fft.rfft2(gap+(1-gap)*S.DARK_T**2)*o.disk, s=gap.shape)
    m = o.margin; half = S.PUPIL/2
    fig, ax = plt.subplots(1, 3, figsize=(15, 4.6), layout="constrained")
    ax[0].imshow(gap*o.pupil, cmap="gray_r", extent=[-half, half]*2)
    ax[0].set(title="gaps of a 1 mm square grid, through the pupil", xlabel="mm")
    fig.colorbar(show_scatter(ax[1], o.scatter(front, back)), ax=ax[1], label="log10 of brightness, lamp = 0")
    im = ax[2].imshow(grey[m:-m, m:-m], cmap="gray", vmin=0, vmax=0.22, extent=[-half+1, half-1]*2)
    fig.colorbar(im, ax=ax[2], label="light let through"); ax[2].set(title="dark lens after a 2 mm blur", xlabel="mm")
    os.makedirs(os.path.dirname(path), exist_ok=True); fig.savefig(path, dpi=80); plt.close(fig)


if __name__ == "__main__":
    print("square 1 mm grid:", {k: float(f"{v:.3g}") for k, v in yardstick().items()})
    draw(os.path.join(DESIGN, "3_optics.png"))
