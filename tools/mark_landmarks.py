"""Marcação dos marcos do campo no quadro 0, para a calibração (minimapa e filtro F2).

Uso (a partir da raiz do repositório):

    python -m tools.mark_landmarks videos/lateral_c.MOV
    python -m tools.mark_landmarks videos/lateral_c.MOV --from campo_lateral

Cada marco liga um ponto da imagem (pixel do quadro 0, no vídeo ORIGINAL) a um ponto do
campo em metros (X, Y, Z), no sistema do report 009:
    X ao longo da linha do gol, X = 0 no escanteio do lado da parede lateral visível
      (trave de longe em X = 5, trave de perto em X = 8);
    Y entrando no campo; Z para cima (Z = 0 é o chão).
Uma coordenada pode ser desconhecida ("-": livre, ex. um ponto qualquer da base da parede
tem X = 0, Z = 0 e Y livre) ou uma incógnita com nome, compartilhada entre marcos (ex. "h",
a altura do travessão). A calibração estima a pose da câmera com todos os marcos.

Por que o quadro 0: a estabilização leva todos os quadros para o quadro 0 (referência), e o
filtro trabalha nessas coordenadas. A calibração precisa ser desse mesmo quadro.

Se data/calib/<vídeo>_landmarks.json existe, ele é aberto para revisão. Senão, a lista de
marcos (nomes e posições no campo, sem os pixels) vem de --from (padrão: campo_lateral).
Marcos sem clique não entram na calibração; ficam em "pending_points" no arquivo.

Mouse:
    clique esquerdo   marca o marco atual neste ponto e passa para o próximo sem marcação

Teclado:
    n / p             próximo / anterior marco
    u                 apaga o pixel do marco atual
    a                 adiciona um marco novo (nome e X Y Z digitados no terminal)
    r                 remove o marco atual (confirma no terminal)
    c                 calibra agora e mostra o campo projetado e o erro de cada marco
    o                 liga/desliga o campo projetado (depois de calibrar)
    z                 liga/desliga a lupa
    + / -             aumenta / diminui o zoom da janela
    s                 salva          ESC  salva e sai

Depois de salvar, gere a calibração definitiva com:
    python -m tools.calibrate_field videos/<vídeo>.MOV
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import cv2
import numpy as np

from src.field import Landmark, LandmarkSet
from tools.calibrate_field import calibrate_with_options, draw_overlay

WINDOW = "marcos do campo"


# ------------------------------------------------------------------ arquivo de marcos
def parse_world(text: str) -> list:
    """'5 0 h' -> [5.0, 0.0, 'h']; '-' ou '?' vira None (coordenada livre)."""
    parts = text.replace(",", " ").split()
    if len(parts) != 3:
        raise ValueError("digite três valores: X Y Z (use - para livre)")
    out: list = []
    for s in parts:
        if s in ("-", "?"):
            out.append(None)
        else:
            try:
                out.append(float(s))
            except ValueError:
                out.append(s)                         # incógnita com nome, ex. h
    return out


def format_world(world: list) -> str:
    return "(" + ", ".join("livre" if v is None else (f"{v:g}" if isinstance(v, float) else str(v))
                           for v in world) + ")"


def load_points(path: Path, template: Path, video: str, size: tuple[int, int]) -> tuple[list[dict], dict]:
    """Marcos [{name, xy (ou None), world}] e o resto do arquivo (notes, calibration)."""
    if path.exists():
        d = json.loads(path.read_text(encoding="utf-8"))
        pts = [dict(name=p["name"], xy=list(p["xy"]), world=list(p["world"])) for p in d["points"]]
        pts += [dict(name=p["name"], xy=None, world=list(p["world"])) for p in d.get("pending_points", [])]
        return pts, {k: v for k, v in d.items() if k not in ("points", "pending_points")}
    t = json.loads(template.read_text(encoding="utf-8"))
    pts = [dict(name=p["name"], xy=None, world=list(p["world"])) for p in t["points"]]
    rest = dict(video=video, frame=0, image_size=list(size),
                notes=f"Marcos do quadro 0 (tools.mark_landmarks), lista inicial de {template.name}.",
                calibration=t.get("calibration", {"fit_f": True}))
    return pts, rest


def save_points(path: Path, pts: list[dict], rest: dict) -> None:
    d = dict(rest)
    d["points"] = [dict(name=p["name"], xy=[round(float(v), 1) for v in p["xy"]], world=p["world"])
                   for p in pts if p["xy"] is not None]
    d["pending_points"] = [dict(name=p["name"], world=p["world"]) for p in pts if p["xy"] is None]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(d, indent=1, ensure_ascii=False), encoding="utf-8")


def as_landmark_set(pts: list[dict], rest: dict) -> LandmarkSet:
    return LandmarkSet(rest["video"], rest.get("frame", 0), tuple(rest["image_size"]),
                       [Landmark(p["name"], tuple(p["xy"]), p["world"]) for p in pts if p["xy"] is not None])


# ------------------------------------------------------------------ janela
def magnifier(img: np.ndarray, x: int, y: int, half: int = 30, zoom: int = 5) -> np.ndarray:
    """Recorte ampliado em volta de (x, y), com uma cruz no centro."""
    h, w = img.shape[:2]
    pad = cv2.copyMakeBorder(img, half, half, half, half, cv2.BORDER_CONSTANT)
    crop = pad[y:y + 2 * half + 1, x:x + 2 * half + 1]
    big = cv2.resize(crop, None, fx=zoom, fy=zoom, interpolation=cv2.INTER_NEAREST)
    c = big.shape[0] // 2
    cv2.line(big, (c, 0), (c, big.shape[0]), (0, 0, 255), 1)
    cv2.line(big, (0, c), (big.shape[1], c), (0, 0, 255), 1)
    return big


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("video")
    ap.add_argument("--from", dest="template", default="campo_lateral",
                    help="vídeo de onde vem a lista inicial de marcos (data/calib/<nome>_landmarks.json)")
    args = ap.parse_args()

    stem = Path(args.video).stem
    path = Path("data/calib") / f"{stem}_landmarks.json"
    cap = cv2.VideoCapture(args.video)
    ok, frame = cap.read()                            # quadro 0: a referência da estabilização
    cap.release()
    if not ok:
        raise SystemExit(f"não consegui ler {args.video}")
    H, W = frame.shape[:2]
    pts, rest = load_points(path, Path("data/calib") / f"{args.template}_landmarks.json", stem, (W, H))

    state = dict(i=0, mouse=(W // 2, H // 2), scale=min(1.0, 1400 / W), lupa=True,
                 overlay=None, show_overlay=False, residuals={})

    def next_unmarked() -> None:
        for k in range(1, len(pts) + 1):
            j = (state["i"] + k) % len(pts)
            if pts[j]["xy"] is None:
                state["i"] = j
                return

    def on_mouse(event, x, y, flags, _):
        s = state["scale"]
        state["mouse"] = (int(x / s), int(y / s))
        if event == cv2.EVENT_LBUTTONDOWN and pts:
            pts[state["i"]]["xy"] = [x / s, y / s]
            save_points(path, pts, rest)
            next_unmarked()

    def calibrate_now() -> None:
        lm = as_landmark_set(pts, rest)
        try:
            calib = calibrate_with_options(lm, rest.get("calibration", {}))
        except Exception as e:                        # poucos marcos ou geometria ruim
            print(f"calibração falhou: {e}")
            return
        state["overlay"], state["show_overlay"] = draw_overlay(frame, calib, lm), True
        state["residuals"] = calib.residuals_px
        print(f"f = {calib.K[0, 0]:.0f} px   rms = {calib.rms_px:.2f} px   "
              f"câmera em ({calib.camera_center[0]:.2f}, {calib.camera_center[1]:.2f}, "
              f"{calib.camera_center[2]:.2f}) m   incógnitas = "
              f"{ {k: round(v, 3) for k, v in calib.shared.items()} }")
        for name, r in calib.residuals_px.items():
            print(f"  {name:28s} {r:6.2f} px" + ("   <- confira" if r > 3 * max(calib.rms_px, 1) else ""))

    cv2.namedWindow(WINDOW, cv2.WINDOW_AUTOSIZE)
    cv2.setMouseCallback(WINDOW, on_mouse)
    print(__doc__.split("Mouse:")[1])
    while True:
        base = state["overlay"] if (state["show_overlay"] and state["overlay"] is not None) else frame
        img = base.copy()
        for k, p in enumerate(pts):
            if p["xy"] is None:
                continue
            u, v = int(round(p["xy"][0])), int(round(p["xy"][1]))
            col = (0, 255, 255) if k == state["i"] else (0, 255, 0)
            cv2.drawMarker(img, (u, v), col, cv2.MARKER_CROSS, 22, 2)
            res = state["residuals"].get(p["name"])
            label = p["name"] + (f" {res:.1f}px" if res is not None else "")
            cv2.putText(img, label, (u + 8, v - 8), cv2.FONT_HERSHEY_SIMPLEX, 0.7, col, 2, cv2.LINE_AA)
        s = state["scale"]
        view = cv2.resize(img, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
        if state["lupa"]:
            mx, my = state["mouse"]
            lupa = magnifier(frame, int(np.clip(mx, 0, W - 1)), int(np.clip(my, 0, H - 1)))
            lh, lw = lupa.shape[:2]
            if lh <= view.shape[0] and lw <= view.shape[1]:
                view[:lh, view.shape[1] - lw:] = lupa
        if pts:
            p = pts[state["i"]]
            done = sum(q["xy"] is not None for q in pts)
            text = (f"[{state['i'] + 1}/{len(pts)}] {p['name']}  campo {format_world(p['world'])}  "
                    f"{'marcado' if p['xy'] is not None else 'CLIQUE PARA MARCAR'}   ({done} marcados)")
        else:
            text = "sem marcos: aperte a para adicionar"
        cv2.rectangle(view, (0, view.shape[0] - 30), (view.shape[1], view.shape[0]), (0, 0, 0), -1)
        cv2.putText(view, text, (8, view.shape[0] - 9), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1,
                    cv2.LINE_AA)
        cv2.imshow(WINDOW, view)

        key = cv2.waitKey(30) & 0xFF
        if key == 27:
            break
        if key == ord("n") and pts:
            state["i"] = (state["i"] + 1) % len(pts)
        elif key == ord("p") and pts:
            state["i"] = (state["i"] - 1) % len(pts)
        elif key == ord("u") and pts:
            pts[state["i"]]["xy"] = None
            save_points(path, pts, rest)
        elif key == ord("a"):
            name = input("nome do marco novo (vazio cancela): ").strip()
            if name:
                try:
                    world = parse_world(input("posição no campo, X Y Z em metros (- para livre): "))
                except ValueError as e:
                    print(e)
                else:
                    pts.append(dict(name=name, xy=None, world=world))
                    state["i"] = len(pts) - 1
                    save_points(path, pts, rest)
                    print(f"{name} {format_world(world)}: clique onde ele aparece na imagem")
        elif key == ord("r") and pts:
            if input(f"remover {pts[state['i']]['name']}? (s/n) ").strip().lower() == "s":
                pts.pop(state["i"])
                state["i"] = min(state["i"], max(len(pts) - 1, 0))
                save_points(path, pts, rest)
        elif key == ord("c"):
            calibrate_now()
        elif key == ord("o"):
            state["show_overlay"] = not state["show_overlay"]
        elif key == ord("z"):
            state["lupa"] = not state["lupa"]
        elif key in (ord("+"), ord("=")):
            state["scale"] = min(2.0, state["scale"] * 1.25)
        elif key == ord("-"):
            state["scale"] = max(0.3, state["scale"] / 1.25)
        elif key == ord("s"):
            save_points(path, pts, rest)
            print(f"salvo em {path}")
    save_points(path, pts, rest)
    cv2.destroyAllWindows()
    print(f"salvo em {path}. Calibração definitiva: python -m tools.calibrate_field {args.video}")


if __name__ == "__main__":
    main()
