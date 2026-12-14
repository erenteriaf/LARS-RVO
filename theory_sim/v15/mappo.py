"""V13 fase 2: MAPPO recurrente con crítico centralizado, dos etapas (v13/ESPEC_FASE2.md §2; modelo_v13.tex §8).

- Recolección en trabajadores (`ProcessPoolExecutor`, torch con 1 hilo, inferencia en CPU) con episodios COMPLETOS. Semilla de cada
  episodio = (semilla de entrenamiento, iteración, trabajador, índice) -> entorno.Episodio la deriva con SeedSequence; el ruido de la
  acción y los guiones/σ salen de otro generador derivado de la misma clave. Todo es determinista dados pesos y semilla.
- GAE (γ, λ) por agente y episodio: terminal -> V = 0; TRUNCADO (T_MAX) -> arranque con V(o', s') del crítico. Tras llegar, el agente
  sigue en la pérdida del crítico (recompensa de equipo) pero sale de la del actor.
- PPO recortado con tramos de 32 pasos y su estado oculto inicial guardado (BPTT dentro del tramo), ventajas normalizadas por lote,
  retornos normalizados con media y desviación corrientes, parada de épocas si la KL aproximada supera kl_max.
- Etapa A: σ = 0.5; con p = p_guion un agente es de guion (asertivo 0.4, tímido 0.3, quieto 0.3; «ciego» sólo en evaluación).
  Se entrenan la rama simétrica, log_std_A y el
  crítico A. Etapa B: σ_i ∈ {0, 0.25, 0.5, 0.75, 1} independientes; la rama simétrica CONGELADA (se comprueba por hash en cada
  iteración); se entrenan la rama de prioridad, log_std_B (inicial = log_std_A final) y el crítico B (inicial = crítico A).
- Puntos de control con pesos, optimizador, normalizador de retornos e iteración: reanudación exacta (las semillas dependen sólo de
  la iteración; el barajado de minilotes usa un generador sembrado con (semilla, iteración)).
"""
import hashlib
import io
import json
import math
import multiprocessing as mp
import os
import time
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np
import torch

from v15 import entorno as EN
from v15 import perfil as PF
from v15 import red as RD

GUIONES = ('asertivo', 'timido', 'quieto')     # [fase 2b] compañeros de guion de la etapa A
P_GUIONES = (0.4, 0.3, 0.3)
GUIONES_EVAL = ('asertivo', 'timido', 'ciego', 'quieto')   # «ciego» sólo para evaluación (fuera del contrato del escudo)
SIGMAS_B = (0.0, 0.25, 0.5, 0.75, 1.0)
P_SIGMAS_B = (0.225, 0.225, 0.10, 0.225, 0.225)     # [v15, REC-7] P(σ = 0.5) = 0.1 (con compuerta cero no hay gradiente)
SIGMAS_IGUALES = (0.0, 0.25, 0.75, 1.0)              # [v15, REC-7] 20 % de episodios con todas las σ iguales (desempate alta–alta)
P_IGUALES = 0.2


def sortear_sigmas(rng, N):
    """[v15] σ de la etapa B con consumo FIJO de números aleatorios (no desplaza el ruido de la acción)."""
    u = rng.random()
    idx = rng.choice(len(SIGMAS_B), size=N, p=P_SIGMAS_B)
    e = int(rng.integers(len(SIGMAS_IGUALES)))
    if u < P_IGUALES:
        return [SIGMAS_IGUALES[e]] * N
    return [float(SIGMAS_B[k]) for k in idx]


@dataclass
class CfgEntreno:
    modelo: str = 'alfa'              # 'alfa' | 'mov' (v15: d = 2 en ambos)
    variante: str = 'aprendida'       # [v15] 'mano' | 'aprendida' (la etapa A es común: se entrena con 'aprendida', σ = 0.5)
    lam_B: float = 0.97               # [v15, REC-6] λ de GAE en la etapa B
    c_ent_B0: float = 0.01            # [v15, REC-7] entropía en el primer 30 % de la etapa B (luego c_ent)
    frac_ent_B: float = 0.3
    etapa: str = 'A'
    semilla: int = 130_900_000
    directorio: str = 'rl/results/v15/humo'
    iteraciones: int = 100            # presupuesto en iteraciones (si presupuesto_pasos = 0)
    presupuesto_pasos: int = 0        # [fase 2b] presupuesto en PASOS DE AGENTE: termina en la primera iteración que lo alcanza
    n_trab: int = 16
    pasos_iter: int = 16384           # pasos de agente entrenable por iteración (episodios completos: algo más)
    gamma: float = 0.995
    lam: float = 0.95
    clip: float = 0.2
    epocas: int = 4
    minilotes: int = 8
    tramo: int = 32
    c_ent: float = 0.003
    c_vf: float = 0.5
    max_grad: float = 0.5
    lr0: float = 3e-4
    lr1: float = 3e-5
    kl_max: float = 0.03
    estrato: str = 'mezcla'
    p_guion: float = 0.3
    cada_chk: int = 25
    dispositivo: str = 'auto'          # 'auto' | 'cpu' | 'cuda' (sólo para la actualización)
    desde_A: str = ''                 # etapa B: punto de control final de la etapa A
    max_segundos: float = 0.0         # corte por tiempo de pared (humo); 0 = sin corte

    @property
    def d(self):
        return RD.D_ACC


def hash_tensores(mod):
    h = hashlib.sha256()
    for k, v in sorted(mod.state_dict().items()):
        h.update(k.encode())
        h.update(v.detach().cpu().numpy().tobytes())
    return h.hexdigest()


# ---------------------------------------------------------------- trabajadores
_W = {}


def _ini_trabajador(perfil_esperado=None):
    """V14: con perfil_esperado (perfil.RESUMEN del proceso principal) el trabajador aborta si su perfil efectivo es otro."""
    torch.set_num_threads(1)
    os.environ['OPENBLAS_NUM_THREADS'] = '1'
    if perfil_esperado is not None:
        PF.comprobar(perfil_esperado)
        from v15 import escudo, nominal, percepcion  # noqa: F401  (fuerza la lectura de todas las variables en el trabajador)


def _pesos_a_bytes(actor):
    b = io.BytesIO()
    torch.save({k: v.detach().cpu() for k, v in actor.state_dict().items()}, b)
    return b.getvalue()


def _actor_local(d, pesos, variante='aprendida'):
    key = hashlib.sha1(pesos).hexdigest() + variante
    if _W.get('key') != key:
        a = RD.Actor(d, variante)
        a.load_state_dict(torch.load(io.BytesIO(pesos)))
        a.eval()
        _W['actor'], _W['key'] = a, key
    return _W['actor']


def episodio(actor, cfg, clave, determinista=False, guiones=None, sigmas=None, sigma_conducta=None, modo=None, etapa=None,
             estrato=None, devolver_traza=False, familia=None, N_esc=None):
    """corre un episodio completo con el actor. clave: semilla del entorno (entero de banco o tupla). Devuelve (trayectorias por agente
    entrenable, métricas). guiones / sigmas: si None, se sortean según la etapa con un generador derivado de la clave."""
    etapa = etapa or cfg.etapa
    modo = modo or cfg.modelo
    estrato = estrato or cfg.estrato
    ent = list(clave) if isinstance(clave, (tuple, list)) else [int(clave)]
    rng = np.random.default_rng(ent + [99])
    sonda = EN.Episodio(EN.CfgEpisodio(estrato=estrato, modo=modo, familia=familia, N=N_esc), clave)
    sonda.reset()
    N = sonda.N
    if guiones is None:
        guiones = [None] * N
        if etapa == 'A' and N >= 2 and rng.random() < cfg.p_guion:
            guiones[int(rng.integers(N))] = GUIONES[int(rng.choice(len(GUIONES), p=P_GUIONES))]
    if sigmas is None:
        sigmas = [0.5] * N if etapa == 'A' else sortear_sigmas(rng, N)
    ep = EN.Episodio(EN.CfgEpisodio(estrato=estrato, modo=modo, guiones=tuple(guiones), sigmas=tuple(sigmas), variante=actor.variante,
                                    familia=familia, N=N_esc,
                                    sigma_conducta=None if sigma_conducta is None else tuple(sigma_conducta)), clave)
    obs, info = ep.reset()
    hs, hp = actor.h0(N)
    aprende = np.array([g is None for g in guiones])
    T = {i: dict(obs=[], priv=[], a=[], mu=[], logp=[], r=[], sig=[], hs=[], hp=[], m_act=[]) for i in range(N) if aprende[i]}
    d = actor.d
    while True:
        priv = ep.privilegiado_todo()
        sig = info['sigma_ef'].astype(np.float32)
        with torch.no_grad():
            mu, ls, hs2, hp2, _, _ = actor(torch.from_numpy(obs[:, None, :]), torch.from_numpy(sig[:, None]), hs, hp, etapa)
        mu = mu[:, 0].numpy().astype(np.float64)
        std = np.exp(ls.numpy().astype(np.float64))
        eps = rng.standard_normal((N, d))
        a = mu if determinista else mu + std * eps
        logp = (-0.5 * ((a - mu) / std) ** 2 - np.log(std) - 0.5 * math.log(2 * math.pi)).sum(-1)
        llego = ep.llego.copy()
        for i in T:
            Ti = T[i]
            Ti['obs'].append(obs[i])
            Ti['priv'].append(priv[i])
            Ti['a'].append(a[i].astype(np.float32))
            Ti['mu'].append(mu[i].astype(np.float32))
            Ti['logp'].append(logp[i])
            Ti['sig'].append(sig[i])
            Ti['hs'].append(hs[0, i].numpy().copy())
            Ti['hp'].append(hp[0, i].numpy().copy())
            Ti['m_act'].append(0.0 if llego[i] else 1.0)
        acc = np.clip(a, -1.0, 1.0) if modo != 'nominal' else None
        obs, r, term, trunc, info = ep.step(acc)
        hs, hp = hs2, hp2
        for i in T:
            T[i]['r'].append(float(r[i]))
        if term or trunc:
            break
    out = []
    priv_sig = ep.privilegiado_todo()
    for i, Ti in T.items():
        tr = {k: np.array(v, np.float32) for k, v in Ti.items()}
        tr['terminal'] = bool(term)
        tr['truncado'] = bool(trunc)
        tr['obs_sig'] = obs[i].astype(np.float32)
        tr['priv_sig'] = priv_sig[i].astype(np.float32)
        out.append(tr)
    m = info['metricas']
    m['retorno_medio'] = float(np.mean([t['r'].sum() for t in out])) if out else 0.0
    m['pasos_agente'] = int(sum(len(t['r']) for t in out))
    return out, m


def _recolectar(args):
    pesos, cfgd, it, w, cuota = args
    cfg = CfgEntreno(**cfgd)
    actor = _actor_local(cfg.d, pesos, cfg.variante)
    trs, mets, n, k = [], [], 0, 0
    while n < cuota:
        t, m = episodio(actor, cfg, (cfg.semilla, it, w, k))
        trs += t
        mets.append(m)
        n += m['pasos_agente']
        k += 1
    return trs, mets


def _alfa_aprenden(mets, clave, f):
    x = [a for m in mets for a, g in zip(m.get(clave, []), m.get('guiones', [])) if g is None and a is not None]
    return float(f(x)) if x else float('nan')


def _p_ok(mets):
    ok = sum(m['p_ok'][0] for m in mets)
    tot = sum(m['p_ok'][1] for m in mets)
    return float(ok / tot) if tot else float('nan')


# ---------------------------------------------------------------- normalizador de retornos
class Normalizador:
    def __init__(self):
        self.n, self.media, self.m2 = 0, 0.0, 0.0

    def actualizar(self, x):
        for v in np.asarray(x, np.float64).ravel():
            self.n += 1
            d = v - self.media
            self.media += d / self.n
            self.m2 += d * (v - self.media)

    @property
    def std(self):
        return math.sqrt(self.m2 / self.n) if self.n > 1 else 1.0

    def estado(self):
        return dict(n=self.n, media=self.media, m2=self.m2)


def gae(r, v, v_sig, terminal, gamma, lam):
    """ventajas y retornos de UNA trayectoria. v: valores reales (desnormalizados) en cada paso; v_sig: valor de arranque tras el último
    paso (se usa sólo si NO es terminal, es decir, truncado)."""
    T = len(r)
    adv = np.zeros(T)
    sig = 0.0 if terminal else v_sig
    last = 0.0
    for t in range(T - 1, -1, -1):
        vn = sig if t == T - 1 else v[t + 1]
        delta = r[t] + gamma * vn - v[t]
        last = delta + gamma * lam * last
        adv[t] = last
    return adv, adv + v


# ---------------------------------------------------------------- entrenador
class Entrenador:
    def __init__(self, cfg):
        self.cfg = cfg
        torch.manual_seed(cfg.semilla)
        self.dev = torch.device('cuda' if (cfg.dispositivo == 'auto' and torch.cuda.is_available()) or cfg.dispositivo == 'cuda'
                                else 'cpu')
        self.actor = RD.Actor(cfg.d, cfg.variante)
        self.critico = RD.Critico()
        self.norm = Normalizador()
        self.it = 0
        self.pasos_tot = 0
        self.dir = Path(cfg.directorio)
        self.dir.mkdir(parents=True, exist_ok=True)
        if cfg.etapa == 'B':
            if not cfg.desde_A:
                raise ValueError('la etapa B necesita el punto de control final de la etapa A (desde_A)')
            ck = torch.load(cfg.desde_A, map_location='cpu', weights_only=False)
            # [v15, IMP-4] la etapa A es COMÚN a las dos variantes: de A se cargan la rama simétrica, log_std_A y el crítico; la rama de
            # prioridad/residual de la variante arranca de su inicialización (cabeza en cero)
            sd = {k: v for k, v in ck['actor'].items() if k.startswith('sim.') or k == 'log_std_A'}
            falta = self.actor.load_state_dict(sd, strict=False)
            if falta.unexpected_keys or any(k.startswith('sim.') or k == 'log_std_A' for k in falta.missing_keys):
                raise RuntimeError('punto de control de A incompatible: %s' % (falta,))
            self.critico.load_state_dict(ck['critico'])
            self.norm.__dict__.update(ck['norm'])
            with torch.no_grad():
                self.actor.log_std_B.fill_(RD.LOGSTD_B0)          # [v15, REC-7]
            # la rama simétrica queda FUERA del optimizador (congelada; se comprueba por hash en cada iteración). DECISIÓN: no se le
            # pone requires_grad = False porque eso cambia el camino de cálculo de la GRU de torch (diferencias de ~1e-6 en μ0) y la
            # identidad «σ = 0.5 ⇒ acción de la etapa A» dejaría de ser exacta en torch.
        self.hash_sim = hash_tensores(self.actor.sim)
        self.params = [p for p in self.actor.parametros_etapa(cfg.etapa)] + list(self.critico.parameters())
        self.actor.to(self.dev)
        self.critico.to(self.dev)
        self.opt = torch.optim.Adam(self.params, lr=cfg.lr0, eps=1e-5)
        chk = self.dir / 'chk.pt'
        if chk.exists():
            self.cargar(chk)
        self.pool = None

    # -- puntos de control --------------------------------------------------------------------------------------------
    def guardar(self, nombre='chk.pt'):
        ck = dict(actor={k: v.cpu() for k, v in self.actor.state_dict().items()},
                  critico={k: v.cpu() for k, v in self.critico.state_dict().items()}, opt=self.opt.state_dict(),
                  norm=self.norm.estado(), it=self.it, pasos_tot=self.pasos_tot, cfg=asdict(self.cfg),
                  hash_sim=self.hash_sim)
        tmp = self.dir / (nombre + '.tmp')
        torch.save(ck, tmp)
        os.replace(tmp, self.dir / nombre)

    def cargar(self, ruta):
        ck = torch.load(ruta, map_location='cpu', weights_only=False)
        self.actor.load_state_dict(ck['actor'])
        self.critico.load_state_dict(ck['critico'])
        self.actor.to(self.dev)
        self.critico.to(self.dev)
        self.opt.load_state_dict(ck['opt'])
        self.norm.__dict__.update(ck['norm'])
        self.it = ck['it']
        self.pasos_tot = ck.get('pasos_tot', 0)
        reg = self.dir / 'registro.jsonl'
        if reg.exists():                         # descarta iteraciones registradas después del punto de control (se repetirán)
            L = [x for x in reg.read_text().splitlines() if x.strip() and json.loads(x)['it'] <= self.it]
            reg.write_text(''.join(x + '\n' for x in L))
        if ck['hash_sim'] != self.hash_sim:
            raise RuntimeError('la rama simétrica del punto de control no coincide con la de partida')

    # -- una iteración -------------------------------------------------------------------------------------------------
    def recolectar(self):
        cfg = self.cfg
        pesos = _pesos_a_bytes(self.actor)
        cuota = int(math.ceil(cfg.pasos_iter / cfg.n_trab))
        args = [(pesos, asdict(cfg), self.it, w, cuota) for w in range(cfg.n_trab)]
        if cfg.n_trab == 1:
            res = [_recolectar(args[0])]
        else:
            if self.pool is None:
                self.pool = ProcessPoolExecutor(cfg.n_trab, initializer=_ini_trabajador, initargs=(PF.RESUMEN,),
                                                mp_context=mp.get_context('spawn'))
            res = list(self.pool.map(_recolectar, args))
        trs = [t for r in res for t in r[0]]
        mets = [m for r in res for m in r[1]]
        return trs, mets

    def _valores(self, obs, priv):
        with torch.no_grad():
            v = self.critico(torch.from_numpy(obs).to(self.dev), torch.from_numpy(priv).to(self.dev)).cpu().numpy()
        return v.astype(np.float64) * self.norm.std + self.norm.media

    def preparar(self, trs):
        cfg = self.cfg
        rets = []
        for t in trs:
            v = self._valores(t['obs'], t['priv'])
            vs = 0.0
            if t['truncado'] and not t['terminal']:
                vs = float(self._valores(t['obs_sig'][None], t['priv_sig'][None])[0])
            adv, ret = gae(t['r'].astype(np.float64), v, vs, t['terminal'], cfg.gamma, cfg.lam_B if cfg.etapa == 'B' else cfg.lam)
            t['adv'], t['ret'] = adv.astype(np.float32), ret
            rets.append(ret)
        self.norm.actualizar(np.concatenate(rets))
        # tramos de longitud fija con relleno
        L = cfg.tramo
        campos = ('obs', 'priv', 'a', 'logp', 'sig', 'adv', 'ret', 'm_act')
        bl = {k: [] for k in campos + ('m', 'hs0', 'hp0')}
        for t in trs:
            n = len(t['r'])
            t['ret'] = ((t['ret'] - self.norm.media) / self.norm.std).astype(np.float32)
            for s in range(0, n, L):
                e = min(n, s + L)
                for k in campos:
                    x = t[k][s:e]
                    pad = np.zeros((L - (e - s),) + x.shape[1:], np.float32)
                    bl[k].append(np.concatenate([x, pad]))
                mm = np.zeros(L, np.float32)
                mm[:e - s] = 1.0
                bl['m'].append(mm)
                bl['hs0'].append(t['hs'][s])
                bl['hp0'].append(t['hp'][s])
        return {k: torch.from_numpy(np.stack(v)).float() for k, v in bl.items()}

    def actualizar(self, B):
        cfg = self.cfg
        frac = (min(1.0, self.pasos_tot / cfg.presupuesto_pasos) if cfg.presupuesto_pasos > 0
                else min(1.0, self.it / max(1, cfg.iteraciones - 1)))
        lr = cfg.lr0 + (cfg.lr1 - cfg.lr0) * frac
        for g in self.opt.param_groups:
            g['lr'] = lr
        n = B['m'].shape[0]
        a_dv = B['adv'][B['m_act'] > 0]
        mu_a, sd_a = a_dv.mean(), a_dv.std() + 1e-8
        gen = torch.Generator().manual_seed(int(cfg.semilla) * 1000 + self.it)
        st = dict(kl=0.0, recorte=0.0, ent=0.0, vl=0.0, pl=0.0, n=0, epocas=0)
        parar = False
        for ep in range(cfg.epocas):
            perm = torch.randperm(n, generator=gen)
            for mb in perm.chunk(cfg.minilotes):
                x = {k: v[mb].to(self.dev) for k, v in B.items()}
                hs = x['hs0'].unsqueeze(0).contiguous()
                hp = x['hp0'].unsqueeze(0).contiguous()
                mu, ls, _, _, _, _ = self.actor(x['obs'], x['sig'], hs, hp, cfg.etapa)
                lp = RD.log_prob(x['a'], mu, ls)
                ma = x['m_act'] * x['m']
                adv = (x['adv'] - mu_a.to(self.dev)) / sd_a.to(self.dev)
                ratio = torch.exp(lp - x['logp'])
                s1 = ratio * adv
                s2 = torch.clamp(ratio, 1 - cfg.clip, 1 + cfg.clip) * adv
                den = ma.sum().clamp(min=1.0)
                pl = -(torch.min(s1, s2) * ma).sum() / den
                ent = (RD.entropia(ls, lp.shape) * ma).sum() / den
                v = self.critico(x['obs'], x['priv'])
                vl = (((v - x['ret']) ** 2) * x['m']).sum() / x['m'].sum().clamp(min=1.0)
                c_ent = cfg.c_ent_B0 if (cfg.etapa == 'B' and frac < cfg.frac_ent_B) else cfg.c_ent
                loss = pl + cfg.c_vf * vl - c_ent * ent
                self.opt.zero_grad()
                loss.backward()
                torch.nn.utils.clip_grad_norm_(self.params, cfg.max_grad)
                if cfg.etapa == 'B':
                    self.actor.sim.zero_grad(set_to_none=True)
                    self.actor.log_std_A.grad = None
                self.opt.step()
                with torch.no_grad():
                    kl = ((x['logp'] - lp) * ma).sum() / den
                    rec = (((ratio - 1).abs() > cfg.clip).float() * ma).sum() / den
                st['kl'] += float(kl)
                st['recorte'] += float(rec)
                st['ent'] += float(ent.detach())
                st['vl'] += float(vl.detach())
                st['pl'] += float(pl.detach())
                st['n'] += 1
            st['epocas'] = ep + 1
            if st['kl'] / max(1, st['n']) > cfg.kl_max:
                parar = True
                break
        out = {k: st[k] / max(1, st['n']) for k in ('kl', 'recorte', 'ent', 'vl', 'pl')}
        out.update(epocas=st['epocas'], parada_kl=parar, lr=lr)
        return out

    def iteracion(self):
        t0 = time.time()
        trs, mets = self.recolectar()
        t1 = time.time()
        B = self.preparar(trs)
        st = self.actualizar(B)
        if self.cfg.etapa == 'B' and hash_tensores(self.actor.sim) != self.hash_sim:
            raise RuntimeError('la rama simétrica cambió en la etapa B')
        self.it += 1
        mu_abs = float(np.mean([np.abs(t['mu']).mean() for t in trs]))
        ls = (self.actor.log_std_A if self.cfg.etapa == 'A' else self.actor.log_std_B).detach().cpu().numpy()
        n_pasos = int(sum(len(t['r']) for t in trs))
        self.pasos_tot += n_pasos
        reg = dict(it=self.it, pasos_agente=n_pasos, pasos_tot=self.pasos_tot, episodios=len(mets), seg_recoleccion=t1 - t0,
                   seg_total=time.time() - t0,
                   pasos_por_s=n_pasos / (time.time() - t0),
                   retorno_medio=float(np.mean([t['r'].sum() for t in trs])),
                   exito=float(np.mean([m['exito'] for m in mets])),
                   contactos=int(sum(1 for m in mets if m['contacto'])),
                   J_sigma=float(np.mean([m['J_sigma'] for m in mets])),
                   inversiones_por_min=float(np.median(np.concatenate([m['inversiones_por_min'] for m in mets]))),
                   frac_parado=float(np.mean(np.concatenate([m['frac_parado'] for m in mets]))),
                   frac_escudo=float(np.mean(np.concatenate([m['frac_escudo'] for m in mets]))),
                   abs_mu_medio=mu_abs, std=np.exp(ls).tolist(),
                   # V14 (sólo registro): α comprometida por N13 de los agentes que aprenden
                   alfa_std_mediana=_alfa_aprenden(mets, 'alfa_std', np.median),
                   alfa_media_media=_alfa_aprenden(mets, 'alfa_media', np.mean),
                   # [v15] señales tempranas de prioridad (REC humo) y titubeo de decisión
                   p_ok=_p_ok(mets), conflictos_por_ep=float(np.mean([m['p_ok'][1] for m in mets])),
                   inv_dec_por_min=float(np.median(np.concatenate([m['inv_dec_por_min'] for m in mets]))),
                   derecho_paso_medio=float(np.mean([sum(c['psi'] for c in m['conflictos']) for m in mets])),
                   exito_real=float(np.mean([m['exito_real'] for m in mets])), **st)
        with open(self.dir / 'registro.jsonl', 'a') as f:
            f.write(json.dumps(reg) + '\n')
        if self.it % self.cfg.cada_chk == 0 or self.terminado():
            self.guardar()
        return reg

    def terminado(self):
        if self.cfg.presupuesto_pasos > 0:
            return self.pasos_tot >= self.cfg.presupuesto_pasos
        return self.it >= self.cfg.iteraciones

    def entrenar(self, hasta=None):
        """entrena hasta agotar el presupuesto (o hasta la iteración `hasta`, para pruebas)."""
        t0 = time.time()
        regs = []
        try:
            while not self.terminado() and (hasta is None or self.it < hasta):
                regs.append(self.iteracion())
                if self.cfg.max_segundos and time.time() - t0 > self.cfg.max_segundos:
                    break
        finally:
            self.guardar()
            if self.pool is not None:
                self.pool.shutdown()
                self.pool = None
        return regs

    def media_politica(self, obs, sig, h):
        """μ determinista para una observación (prueba)."""
        with torch.no_grad():
            return self.actor(obs, sig, *h, self.cfg.etapa)[0]
