"""[v15: ver OBS más abajo] V13 fase 2: red del actor (dos ramas) y del crítico (v13/ESPEC_FASE2.md §1; modelo_v13.tex §8).

Observación (113, ver entorno.py): [0:72] sectores (2 × 36), [72:96] pistas (3 × 8, máscara en la columna 7), [96:112] resto
(meta 4, propio 6, nominal 2, encuentro 4), [112] σ_i.
- Rama simétrica (etapa A): NO recibe σ. Sectores: Conv1d(2,16,5,circular) → tanh → Conv1d(16,16,3,stride 2,circular) → tanh → aplanar
  → Linear → 32; pistas: MLP por pista 8 → 32 → 32 (tanh) y máximo enmascarado → 32 (ceros sin pistas); resto: Linear(16, 32) + tanh;
  concatenación (96) → Linear 128 + tanh → GRU(128, 64) → Linear(64, d) INICIALIZADA EN CERO.
- Rama de prioridad (etapa B): igual pero más estrecha (16 / 16 / 16 → 64 → GRU 32), con σ_i en el bloque resto (17); cabeza en cero.
- μ = μ0 + (2·σ_ef − 1)·μσ (σ_ef lo da el entorno por agente y tick). En la etapa A, μ = μ0 (la rama de prioridad no interviene).
- log_std por dimensión y etapa (inicial −1.5, acotado a [−3.0, −0.3]; fase 2b); la etapa B parte del final de la A.
- Crítico: MLP 256 × 2 (tanh) sobre [observación, estado privilegiado (37)] → V (en unidades normalizadas por el entrenador).
"""
import torch
import torch.nn as nn

# [v15] observación 127: pistas 3 × 12 (8 de V14 + 4 nuevas en obs[113:125]), resto 18 (16 de V14 + 2 de estado de acción en
# obs[125:127]), σ en obs[112]. Acción de 2 dimensiones en los dos modelos (α: (a_α, a_s); M: (a_v, a_ω)).
# Variantes (REC-10): 'aprendida' -> rama de prioridad CON σ y compuerta (2σ_ef − 1); 'mano' -> rama residual del mismo tamaño SIN σ y
# sin compuerta (μ = μ0 + μ_b): la etapa B tiene la misma capacidad y presupuesto, sólo cambia la fuente de la prioridad.
OBS = 127
PRIV = 42
D_ACC = 2
N_PIS = 12
N_RES = 18
LOGSTD_B0 = -1.0      # [v15, REC-7] desviación inicial de la etapa B 0.37 (V14 heredaba la de A, ~0.17)
LOGSTD_MIN, LOGSTD_MAX, LOGSTD_0 = -3.0, -0.3, -1.5   # [fase 2b] desviación inicial 0.22 (antes −1.0 y cota inferior −2.5)


def partir(obs):
    """[v15] obs (..., 127) -> sectores (..., 2, 36), pistas (..., 3, 12), resto (..., 18), sigma (..., 1)."""
    sh = obs.shape[:-1]
    pis = torch.cat([obs[..., 72:96].reshape(*sh, 3, 8), obs[..., 113:125].reshape(*sh, 3, 4)], -1)
    res = torch.cat([obs[..., 96:112], obs[..., 125:127]], -1)
    return obs[..., 0:72].reshape(*sh, 2, 36), pis, res, obs[..., 112:113]


class Rama(nn.Module):
    def __init__(self, d, c=16, n_sec=32, n_pis=32, n_res=32, n_fus=128, n_gru=64, con_sigma=False):
        super().__init__()
        self.con_sigma = con_sigma
        self.c1 = nn.Conv1d(2, c, 5, padding=2, padding_mode='circular')
        self.c2 = nn.Conv1d(c, c, 3, stride=2, padding=1, padding_mode='circular')
        self.l_sec = nn.Linear(c * 18, n_sec)
        self.p1 = nn.Linear(N_PIS, n_pis)
        self.p2 = nn.Linear(n_pis, n_pis)
        self.l_res = nn.Linear(N_RES + (1 if con_sigma else 0), n_res)
        self.l_fus = nn.Linear(n_sec + n_pis + n_res, n_fus)
        self.gru = nn.GRU(n_fus, n_gru, batch_first=True)
        self.cabeza = nn.Linear(n_gru, d)
        nn.init.zeros_(self.cabeza.weight)
        nn.init.zeros_(self.cabeza.bias)
        self.n_gru = n_gru

    def rasgos(self, obs):
        """obs (B, T, 113) -> (B, T, n_fus)."""
        B, T = obs.shape[:2]
        sec, pis, res, sig = partir(obs)
        x = torch.tanh(self.c1(sec.reshape(B * T, 2, 36)))
        x = torch.tanh(self.c2(x))
        x = self.l_sec(x.reshape(B * T, -1)).reshape(B, T, -1)
        p = torch.tanh(self.p2(torch.tanh(self.p1(pis))))                 # (B, T, 3, n)
        m = pis[..., 7:8] > 0.5
        p = torch.where(m, p, torch.full_like(p, -1e9)).max(dim=-2).values
        p = torch.where(m.any(dim=-2), p, torch.zeros_like(p))
        r = torch.cat([res, sig], -1) if self.con_sigma else res
        r = torch.tanh(self.l_res(r))
        return torch.tanh(self.l_fus(torch.cat([x, p, r], -1)))

    def forward(self, obs, h):
        """obs (B, T, 113), h (1, B, n_gru) -> μ (B, T, d), h'."""
        y, h2 = self.gru(self.rasgos(obs), h)
        return self.cabeza(y), h2


class Actor(nn.Module):
    def __init__(self, d=D_ACC, variante='aprendida'):
        super().__init__()
        if variante not in ('mano', 'aprendida'):
            raise ValueError('variante %r' % variante)
        self.d = d
        self.variante = variante
        self.compuerta = variante == 'aprendida'
        self.sim = Rama(d)
        self.prio = Rama(d, c=16, n_sec=16, n_pis=16, n_res=16, n_fus=64, n_gru=32, con_sigma=self.compuerta)
        self.log_std_A = nn.Parameter(torch.full((d,), LOGSTD_0))
        self.log_std_B = nn.Parameter(torch.full((d,), LOGSTD_0))

    def h0(self, B):
        return torch.zeros(1, B, self.sim.n_gru), torch.zeros(1, B, self.prio.n_gru)

    def forward(self, obs, sig_ef, h_sim, h_prio, etapa):
        """obs (B, T, 113), sig_ef (B, T) -> (μ, log_std, h_sim', h_prio', μ0, μσ)."""
        mu0, hs = self.sim(obs, h_sim)
        if etapa == 'A':
            return mu0, self.log_std_A.clamp(LOGSTD_MIN, LOGSTD_MAX), hs, h_prio, mu0, torch.zeros_like(mu0)
        mus, hp = self.prio(obs, h_prio)
        mu = mu0 + ((2.0 * sig_ef.unsqueeze(-1) - 1.0) * mus if self.compuerta else mus)
        return mu, self.log_std_B.clamp(LOGSTD_MIN, LOGSTD_MAX), hs, hp, mu0, mus

    def parametros_etapa(self, etapa):
        if etapa == 'A':
            return list(self.sim.parameters()) + [self.log_std_A]
        return list(self.prio.parameters()) + [self.log_std_B]


class Critico(nn.Module):
    def __init__(self):
        super().__init__()
        self.net = nn.Sequential(nn.Linear(OBS + PRIV, 256), nn.Tanh(), nn.Linear(256, 256), nn.Tanh(), nn.Linear(256, 1))

    def forward(self, obs, priv):
        return self.net(torch.cat([obs, priv], -1)).squeeze(-1)


def log_prob(a, mu, log_std):
    """log-probabilidad de la gaussiana diagonal SIN recortar."""
    var = torch.exp(2.0 * log_std)
    return (-0.5 * (a - mu) ** 2 / var - log_std - 0.5 * torch.log(torch.tensor(2.0 * torch.pi))).sum(-1)


def entropia(log_std, shape):
    return (0.5 + 0.5 * torch.log(torch.tensor(2.0 * torch.pi)) + log_std).sum(-1).expand(shape)
