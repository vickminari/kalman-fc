"""Leitura adiantada e gravação em thread (report 048)."""
import numpy as np

from src.video import AsyncWriter, prefetch


def test_prefetch_mantem_a_ordem_e_entrega_tudo():
    assert list(prefetch(iter(range(100)), size=3)) == list(range(100))


def test_prefetch_de_sequencia_vazia():
    assert list(prefetch(iter([]))) == []


class _FakeWriter:
    def __init__(self):
        self.frames, self.released = [], False

    def write(self, img):
        self.frames.append(int(img[0, 0]))

    def release(self):
        self.released = True


def test_async_writer_grava_todos_em_ordem_antes_de_fechar():
    fake = _FakeWriter()
    w = AsyncWriter(fake, size=2)
    for i in range(50):
        w.write(np.full((2, 2), i, np.uint8))
    w.release()
    assert fake.frames == list(range(50)) and fake.released
