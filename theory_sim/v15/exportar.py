"""V13 fase 2: exportación del actor a .npz e inferencia en NumPy (sin torch), con la GRU incluida (ESPEC_FASE2 §4).

`exportar(actor, ruta, modelo)` guarda todos los tensores de las dos ramas y las desviaciones. `PoliticaNP` reproduce el actor de
`red.py` paso a paso: μ = μ0 + (2·σ_ef − 1)·μσ (etapa B) o μ = μ0 (etapa A / brazo B2). Paridad con torch < 1e-5 (prueba).
"""
import numpy as np

from v15 import red as RD


def exportar(actor, ruta, modelo, etapa='B', meta=None):
    sd = {k: v.detach().cpu().numpy().astype(np.float64) for k, v in actor.state_dict().items()}
    meta = dict(meta or {})
    meta.setdefault('variante', actor.variante)          # [v15, S2R-4 / IMP-3] la variante viaja con la política
    np.savez(ruta, modelo=modelo, etapa=etapa, d=actor.d, variante=actor.variante,
             **{'p__' + k.replace('.', '__'): v for k, v in sd.items()}, meta=np.array(repr(meta)))


def _sig(x):
    return 1.0 / (1.0 + np.exp(-x))


class RamaNP:
    def __init__(self, P, pref, con_sigma):
        g = lambda k: P['p__' + (pref + '.' + k).replace('.', '__')]
        self.c1w, self.c1b, self.c2w, self.c2b = g('c1.weight'), g('c1.bias'), g('c2.weight'), g('c2.bias')
        self.ls_w, self.ls_b = g('l_sec.weight'), g('l_sec.bias')
        self.p1w, self.p1b, self.p2w, self.p2b = g('p1.weight'), g('p1.bias'), g('p2.weight'), g('p2.bias')
        self.lr_w, self.lr_b = g('l_res.weight'), g('l_res.bias')
        self.lf_w, self.lf_b = g('l_fus.weight'), g('l_fus.bias')
        self.wih, self.whh, self.bih, self.bhh = g('gru.weight_ih_l0'), g('gru.weight_hh_l0'), g('gru.bias_ih_l0'), g('gru.bias_hh_l0')
        self.cw, self.cb = g('cabeza.weight'), g('cabeza.bias')
        self.con_sigma = con_sigma
        self.n = self.whh.shape[1]

    @staticmethod
    def _conv_circ(x, w, b, stride, pad):
        """x (C, L), w (O, C, K): convolución 1D con relleno circular (como torch padding_mode='circular')."""
        L = x.shape[1]
        K = w.shape[2]
        xp = np.concatenate([x[:, L - pad:], x, x[:, :pad]], 1) if pad else x
        Lo = (L + 2 * pad - K) // stride + 1
        cols = np.stack([xp[:, i * stride:i * stride + K] for i in range(Lo)], 0)      # (Lo, C, K)
        return np.einsum('lck,ock->ol', cols, w) + b[:, None]

    def paso(self, obs, h):
        sec = obs[0:72].reshape(2, 36)
        x = np.tanh(self._conv_circ(sec, self.c1w, self.c1b, 1, 2))
        x = np.tanh(self._conv_circ(x, self.c2w, self.c2b, 2, 1))
        x = self.ls_w @ x.reshape(-1) + self.ls_b
        pis = np.concatenate([obs[72:96].reshape(3, 8), obs[113:125].reshape(3, 4)], 1)       # [v15] 3 × 12
        p = np.tanh(np.tanh(pis @ self.p1w.T + self.p1b) @ self.p2w.T + self.p2b)
        m = pis[:, 7] > 0.5
        p = p[m].max(0) if m.any() else np.zeros(p.shape[1])
        r = np.concatenate([obs[96:112], obs[125:127]] + ([obs[112:113]] if self.con_sigma else []))   # [v15] 18 (+ σ)
        r = np.tanh(self.lr_w @ r + self.lr_b)
        f = np.tanh(self.lf_w @ np.concatenate([x, p, r]) + self.lf_b)
        gi = self.wih @ f + self.bih
        gh = self.whh @ h + self.bhh
        n = self.n
        rr = _sig(gi[:n] + gh[:n])
        z = _sig(gi[n:2 * n] + gh[n:2 * n])
        nn_ = np.tanh(gi[2 * n:] + rr * gh[2 * n:])
        h2 = (1 - z) * nn_ + z * h
        return self.cw @ h2 + self.cb, h2


class PoliticaNP:
    def __init__(self, ruta):
        P = dict(np.load(ruta, allow_pickle=False))
        self.d = int(P['d'])
        self.variante = str(P['variante'])
        self.compuerta = self.variante == 'aprendida'
        self.sim = RamaNP(P, 'sim', False)
        self.prio = RamaNP(P, 'prio', self.compuerta)
        self.log_std_A = P['p__log_std_A']
        self.log_std_B = P['p__log_std_B']

    def h0(self):
        return np.zeros(self.sim.n), np.zeros(self.prio.n)

    def paso(self, obs, sig_ef, h, etapa='B'):
        """obs (127,), σ_ef escalar, h = (h_sim, h_prio) -> (μ (d,), h')."""
        obs = np.asarray(obs, np.float64)
        mu0, hs = self.sim.paso(obs, h[0])
        if etapa == 'A':
            return mu0, (hs, h[1])
        mus, hp = self.prio.paso(obs, h[1])
        return mu0 + ((2.0 * sig_ef - 1.0) * mus if self.compuerta else mus), (hs, hp)


def paridad(actor, ruta, obs_seq, sig_seq, etapa='B'):
    """máxima diferencia |μ_torch − μ_numpy| a lo largo de una secuencia (obs_seq (T, 113), sig_seq (T,))."""
    import torch
    pol = PoliticaNP(ruta)
    hs, hp = actor.h0(1)
    h = pol.h0()
    peor = 0.0
    for t in range(len(obs_seq)):
        with torch.no_grad():
            mu, _, hs, hp, _, _ = actor(torch.tensor(obs_seq[t][None, None], dtype=torch.float32),
                                        torch.tensor([[sig_seq[t]]], dtype=torch.float32), hs, hp, etapa)
        m2, h = pol.paso(obs_seq[t], sig_seq[t], h, etapa)
        peor = max(peor, float(np.max(np.abs(mu[0, 0].numpy() - m2))))
    return peor


__all__ = ['exportar', 'PoliticaNP', 'paridad', 'RD']
