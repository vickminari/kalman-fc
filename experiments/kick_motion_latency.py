"""Roda a reserva de movimento com estabilização e renderização online em F1.

    python -m experiments.kick_motion_latency videos/campo_lateral.MOV videos/campo_centro.MOV

Cronometra da leitura ao quadro composto e verifica as medições contra o replay.
"""
from __future__ import annotations

import argparse
from copy import deepcopy
from dataclasses import replace
from pathlib import Path
from time import perf_counter

import cv2
import numpy as np
import pandas as pd

from experiments.aerial_ablation import Appearance
from experiments.kick_blur import WINDOW, shape_predictions
from experiments.kick_motion import SharedDetector, Variant, VideoCase, fit_ranking, load_case, training_proposals
from src.field import Calibration, FieldModel
from src.minimap import Minimap
from src.scoring import BallScorer
from src.stabilize import Stabilizer
from src.tracker import TrackState, TrackStep
from src.video import frames, open_video, processing_size, video_info
from src.viz import Overlay

MODES = ('retomada', 'paralela', 'sob_demanda')


class StreamingTrack:
    def __init__(self, fps: float, model: Appearance, mode: str):
        self.main = Variant(fps, None)
        self.shadow = Variant(fps, model, continuous=True) if mode == 'paralela' else None
        self.fps, self.model, self.mode = fps, model, mode
        self.fork_frame: int | None = None
        self.shadow_frames = 0
        self.roi_calls = 0

    def step(self, frame: int, H: np.ndarray, image: np.ndarray, inputs) -> tuple[TrackStep, bool]:
        original, restart, _ = self.main.update(frame, H, image, *inputs)
        self.last_original = original  # saída da trilha principal, antes da reserva
        if self.fork_frame is not None and frame - self.fork_frame > WINDOW:
            self.shadow, self.fork_frame = None, None
        published, used_blob = original, False
        if self.shadow is not None:
            self.shadow_frames += 1
            prev = len(self.shadow.decisions)
            alternative, _, blob = self.shadow.update(frame, H, image, *inputs)
            self.roi_calls += len(self.shadow.decisions) - prev
            if original.z is None and blob:
                state = alternative.x.copy()
                state[:2] = alternative.z
                published, used_blob = replace(alternative, x=state), True
        if self.mode == 'sob_demanda' and restart:
            # O estado da referência já incorporou a medição que confirmou a retomada.
            # A cópia pode aceitar blobs sem mudar retroativamente a referência.
            self.shadow = Variant(self.fps, self.model, continuous=True)
            self.shadow.pipeline = deepcopy(self.main.pipeline)
            self.shadow.last_measurement = frame
            self.fork_frame = frame
        return published, used_blob


def measure(video: Path, model: Appearance, mode: str, out: Path) -> dict:
    scorer = BallScorer.load(f'data/models/ball_scorer_{video.stem}.json')
    cap = open_video(str(video))
    info = video_info(cap, str(video))
    hardware = cap.get(cv2.CAP_PROP_HW_ACCELERATION)
    width, height = processing_size(info.width, info.height, 640)
    field = FieldModel(Calibration.load(Path(f'data/calib/{video.stem}_field.json')), width)
    detector = SharedDetector(scorer, keep_blob_history=mode != 'retomada')
    tracking, stabilizer = StreamingTrack(info.fps, model, mode), Stabilizer()
    overlay, minimap = Overlay(), Minimap(field, height, (width, height))
    times, points = [], []
    it = iter(frames(cap, width, stop=info.n_frames))
    try:
        while True:
            started = perf_counter()
            try:
                frame, image = next(it)
            except StopIteration:
                break
            H = stabilizer.update(image).H
            choice, blob = tracking.step(frame, H, image, detector.inputs(image, H))
            inverse = np.linalg.inv(H)
            measure_xy = (Stabilizer.apply(inverse, choice.z.reshape(1, 2)) if choice.z is not None
                          else np.empty((0, 2)))
            estimate_xy = (Stabilizer.apply(inverse, choice.x[:2].reshape(1, 2))[0] if choice.x is not None
                           else (np.nan, np.nan))
            points.append((frame, *(measure_xy[0] if len(measure_xy) else (np.nan, np.nan)), *estimate_xy, blob))
            step = replace(choice, z_index=0 if len(measure_xy) else None)
            overlay_img = overlay.draw(image, step, H, measure_xy, info.fps)
            if blob:
                cv2.putText(overlay_img, 'MEDICAO | BLOB LOCAL', (12, 40), cv2.FONT_HERSHEY_SIMPLEX,
                            .5, (240, 244, 110), 1, cv2.LINE_AA)
            estimate_world = None if step.x is None else field.to_world(step.x[:2])[0]
            measure_world = None if step.z is None else field.to_world(step.z)[0]
            map_img = minimap.draw(estimate_world, measure_world, None, new_track=step.new_track,
                                   dark=step.state == TrackState.DARK)
            composed = np.hstack((overlay_img, map_img))
            times.append((perf_counter() - started) * 1000)
            if frame % 1200 == 0:
                print(video.stem, mode, frame, flush=True)
    finally:
        cap.release()
    if len(points) != info.n_frames:
        raise RuntimeError(f'{video}: o número de quadros processados divergiu do original')
    log = pd.DataFrame(points, columns=['frame', 'z_x', 'z_y', 'est_x', 'est_y', 'blob_measurement'])
    log['ms'] = times
    log.to_csv(out / f'{video.stem}_{mode}.csv', index=False)
    replay_label = 'retomada_local' if mode == 'retomada' else 'blob_protegido'
    reference = Path('outputs/experiments/kick_motion') / f'{video.stem}_{replay_label}.csv'
    changed = None
    if reference.is_file():
        columns = ['z_x', 'z_y', 'est_x', 'est_y']
        old = pd.read_csv(reference)
        equal = np.isclose(log[columns], old[columns], atol=1e-6, rtol=0, equal_nan=True).all(axis=1)
        changed = int((~equal | log.blob_measurement.ne(old.blob_measurement)).sum())
        if changed:
            log.loc[~equal | log.blob_measurement.ne(old.blob_measurement), ['frame', *columns]].to_csv(
                out / f'{video.stem}_{mode}_divergentes.csv', index=False)
    p50, p95, p99, worst = np.percentile(times, (50, 95, 99, 100))
    return dict(video=video.stem, mode=mode, frames=len(times), width=composed.shape[1], height=composed.shape[0],
                mean_ms=round(float(np.mean(times)), 3), p50=round(p50, 3), p95=round(p95, 3),
                p99=round(p99, 3), max_ms=round(worst, 3), over_budget=int(np.sum(np.array(times) > 1000 / 30)),
                shadow_frames=tracking.shadow_frames, roi_calls=tracking.roi_calls, blobs=int(log.blob_measurement.sum()),
                different_vs_replay=changed, hw_accel=hardware)


def measure_tracking_pair(case: VideoCase, model: Appearance, out: Path) -> dict:
    """Isola as trilhas no mesmo quadro, com detecção e homografia compartilhadas."""
    data = case.replay
    modes = ('paralela', 'sob_demanda')
    tracks = {mode: StreamingTrack(data['fps'], model, mode) for mode in modes}
    scorer = BallScorer.load(f'data/models/ball_scorer_{case.path.stem}.json')
    detector = SharedDetector(scorer)
    cap = open_video(str(case.path))
    rows = []
    try:
        for i, image in frames(cap, data['width'], stop=len(data['frame'])):
            H = data['H'][i]
            inputs = detector.inputs(image, H)
            normal, shapes = inputs[0][0], inputs[2]
            # Quando necessário, compartilha o cálculo do detector de forma antes do relógio.
            active = [v for track in tracks.values() for v in (track.main, track.shadow) if v is not None]
            if any(len(shape_predictions(v.pipeline.kick, i, normal)) for v in active):
                shapes()
            times = {}
            for mode in (modes if i % 2 == 0 else modes[::-1]):
                started = perf_counter()
                tracks[mode].step(i, H, image, inputs)
                times[mode] = (perf_counter() - started) * 1000
            rows.append((i, times['paralela'], times['sob_demanda']))
    finally:
        cap.release()
    if len(rows) != len(data['frame']):
        raise RuntimeError(f'{case.path}: a comparação pareada está incompleta')
    log = pd.DataFrame(rows, columns=['frame', *modes])
    log.to_csv(out / f'{case.path.stem}_pareado.csv', index=False)
    return dict(video=case.path.stem, frames=len(rows),
                paralelo_p50=round(log.paralela.median(), 3),
                sob_demanda_p50=round(log.sob_demanda.median(), 3),
                paralelo_p95=round(log.paralela.quantile(0.95), 3),
                sob_demanda_p95=round(log.sob_demanda.quantile(0.95), 3),
                economia_mediana_ms=round((log.paralela - log.sob_demanda).median(), 3))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('videos', nargs='+', type=Path)
    parser.add_argument('--modes', nargs='+', choices=MODES, default=MODES)
    parser.add_argument('--out', type=Path, default=Path('outputs/experiments/kick_motion_latency'))
    parser.add_argument('--paired', action='store_true', help='compara só as trilhas no mesmo quadro')
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    cv2.ocl.setUseOpenCL(False)
    print(f'OpenCV {cv2.__version__}; OpenCL={cv2.ocl.useOpenCL()}', flush=True)
    cases = [load_case(video) for video in args.videos]
    proposals, labels = training_proposals(cases)
    model = fit_ranking(proposals, labels, color=False)
    if args.paired:
        rows = [measure_tracking_pair(case, model, args.out) for case in cases]
        result = pd.DataFrame(rows)
        result.to_csv(args.out / 'latencia_pareada.csv', index=False)
        print(result.to_string(index=False), flush=True)
        return
    rows = []
    for video in args.videos:
        for mode in args.modes:
            row = measure(video, model, mode, args.out)
            print(row, flush=True)
            rows.append(row)
            pd.DataFrame(rows).to_csv(args.out / 'latencia.csv', index=False)


if __name__ == '__main__':
    main()
