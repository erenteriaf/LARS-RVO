"""Fault injection sin hardware: retries, deadline, shutdown y error de salud."""
import sys
import unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "driver"))
import lidar_lib as lib

class Clock:
    now = 0.0
    def monotonic(self): return self.now
    def sleep(self, n): self.now += max(n, 0.001)

class Fake(lib.Puerto):
    def __init__(self, clock, failures=0, health=0):
        self.clock, self.failures, self.health = clock, failures, health
        self.fd, self.rounds, self.running = 42, 0, False
        self.reg = lambda *a, **k: None
    def motor(self, on): self.running = on
    def vaciar(self): pass
    def lineas(self): return {}
    def salud(self, espera): return {'ok': self.health == 0, 'estado': self.health}
    def info(self, espera): return {'ok': True, 'serie': 'fake'}
    def leer(self, seg, maxb=None):
        self.clock.sleep(seg)
        if maxb:
            self.rounds += 1
            return lib.DESC_SCAN
        if self.rounds <= self.failures: return b''
        return b'\x05\x01\x00\xa0\x0f' * 250

class StartupTests(unittest.TestCase):
    def run_case(self, failures=0, health=0, cancel=None, budget=30):
        c = Clock(); p = Fake(c, failures, health)
        with patch.object(lib.time, 'monotonic', c.monotonic), patch.object(lib.time, 'sleep', c.sleep), \
             patch.object(lib.os, 'write', return_value=2), patch.object(lib.termios, 'tcdrain'):
            r = p.arranque_robusto(presupuesto=budget, cancelar=(lambda: cancel(c)) if cancel else None)
        return p, r
    def test_retry_recovers(self):
        p,r = self.run_case(failures=1)
        self.assertTrue(r['ok']); self.assertEqual(r['rondas'], 2); self.assertTrue(p.running)
    def test_exhaustion_stops_motor(self):
        p,r = self.run_case(failures=100, budget=12)
        self.assertFalse(r['ok']); self.assertFalse(p.running); self.assertLess(r['seg'], 22)
    def test_cancel_during_settle(self):
        p,r = self.run_case(cancel=lambda c: c.now > 0.5)
        self.assertFalse(r['ok']); self.assertFalse(p.running); self.assertLess(r['seg'], 1)
    def test_health_error_prevents_scan(self):
        p,r = self.run_case(health=2)
        self.assertEqual(r['error'], 'salud_error'); self.assertEqual(p.rounds, 0); self.assertFalse(p.running)

if __name__ == '__main__': unittest.main()
