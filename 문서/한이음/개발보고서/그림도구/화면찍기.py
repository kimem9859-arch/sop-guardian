"""시연 프로그램(Rpi5 origin/main 사본)의 결과창 · 점검 · 설정 화면을 화면 없이 그려 받는다.
화면 구성 = safety_console._relayout 과 같게: 1920×1280 · 가운데 4:3 영상 · 스크림(어둡게) · 그 위 창.
쓰는 법: PyQt6 가 든 임시 가상환경에서 QT_QPA_PLATFORM=offscreen python 화면찍기.py <Demo 사본 폴더(git archive origin/main Demo)> <바탕 사진> <출력 폴더> — 저장소는 읽기만"""
import json, sys, time
from pathlib import Path

데모, 바탕, 출력 = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
sys.path.insert(0, str(데모))
출력.mkdir(parents=True, exist_ok=True)

from PyQt6.QtCore import QRect, Qt
from PyQt6.QtGui import QPixmap, QImage, QTransform
from PyQt6.QtWidgets import QApplication, QWidget, QLabel

app = QApplication(sys.argv)
import config, theme, precheck
from session_stats import SessionStats
from overlay_result import ResultPanel
from overlay_menu import CheckPanel, SettingsPanel

W, H = 1920, 1280
vh, vw = H, int(H * 4 / 3)
vr = QRect((W - vw) // 2, 0, vw, vh)
레시피 = json.loads((데모 / "recipe.json").read_text("utf8"))


def 화면():
    root = QWidget()
    root.resize(W, H)
    root.setStyleSheet("background: black;")
    cam = QLabel(root)
    cam.setGeometry(vr)
    img = QImage(str(바탕))
    # 원본(세로 768×1024) → 설정대로 위아래 뒤집기 · 반시계 90°(config CAMERA_FLIP_VERTICAL · CAMERA_ROTATE_CCW90)
    if config.CAMERA_FLIP_VERTICAL:
        img = img.flipped(Qt.Orientation.Vertical)
    if config.CAMERA_ROTATE_CCW90:
        img = img.transformed(QTransform().rotate(-90))
    cam.setPixmap(QPixmap.fromImage(img).scaled(vw, vh, Qt.AspectRatioMode.IgnoreAspectRatio,
                                                Qt.TransformationMode.SmoothTransformation))
    scrim = QWidget(root)
    scrim.setGeometry(root.rect())
    scrim.setStyleSheet("background-color: rgba(0, 0, 0, 0.55);" if theme.current() == "dark"
                        else "background-color: rgba(0, 0, 0, 0.35);")
    return root


def 찍기(root, 이름, 창=None):
    root.show()
    for _ in range(5):
        app.processEvents()
    pm = root.grab()
    pm.save(str(출력 / f"{이름}_원본.png"))
    if 창 is not None:                      # 창 위치(1920×1280 기준) — 위아래 빈 바탕을 자를 때 쓴다
        g = 창.geometry()
        (출력 / f"{이름}_창.json").write_text(json.dumps([g.x(), g.y(), g.width(), g.height()]))
    pm.scaled(1200, 800, Qt.AspectRatioMode.KeepAspectRatio,
              Qt.TransformationMode.SmoothTransformation).save(str(출력 / f"{이름}.png"))
    root.hide()


# ① 결과창 — 정상 작업 한 판(B1~B4 · 대기 5초 · B2 에서 렌치 쥠)을 기록 장치(SessionStats)에 넣어 채운다
st = SessionStats()
t0 = time.time() - 31.6                     # 시각 = 실제로 그린 때(지어낸 날짜를 쓰지 않음)
st.start(레시피["process_name"], len(레시피["steps"]), now=t0)
때 = {"B1": (4.1, 9.2), "B2": (13.0, 18.6), "B3": (22.5, 27.6), "B4": (31.0, 31.3)}
for s in 레시피["steps"]:
    b = s["button"]
    눌림, 끝 = 때[b]
    st.button_pressed(b, b, True, now=t0 + 눌림)
    sub = s.get("sub") or {}
    if sub.get("type") == "wait_tool":
        st.sub_started(b, sub, now=t0 + 눌림)
        st.tool_grasped(sub["tool"], True, now=t0 + 눌림 + 3.4)
    st.step_done(s["order"], b, s["name"], now=t0 + 끝)
결과 = st.finish(now=t0 + 31.6)
root = 화면()
rp = ResultPanel(root)
rp.relayout(root.rect())
rp.show_result(결과)
찍기(root, "결과창", rp)

# ② 점검(연결) — 기동 점검(precheck.run_stage1)에 모두 연결된 상태를 넣는다 · 모델 이름 = config 의 실제 파일 이름
class 켜짐:
    sock, gave_up, available, connected = object(), False, True, True
import os
점검 = precheck.run_stage1(dict(camera_thread=켜짐(), detector_available=True,
                               detector_name=os.path.basename(config.HEF_MODEL_PATH),
                               hand_tracker=켜짐(), interlock=켜짐(), gpio_input=켜짐()))
root = 화면()
cp = CheckPanel(root)
cp.update_results(점검)
cp.apply_theme()
cp.relayout(vr)
cp.show()
찍기(root, "점검", cp)

# ③ 설정 — 절차서의 공구 서브 작업으로 공구 칸을 채운다(safety_console 과 같은 길)
root = 화면()
sp = SettingsPanel(root)
for s in 레시피["steps"]:
    sub = s.get("sub") or {}
    if sub.get("type") == "wait_tool":
        sp.set_tools(sub.get("tools", []), sub.get("tool"), sub.get("tool_names"), step_order=s.get("order"))
        break
sp.set_tool_editable(True)
sp.apply_theme()
sp.layout().activate()
sp.relayout(vr)
sp.show()
찍기(root, "설정", sp)
print("저장", sorted(p.name for p in 출력.iterdir()))

# ④ 보고서 칸에 넣을 사진 — 창 둘레 여유만 남기고 위아래 빈 바탕을 자름(2026-10-20 쪽 배치 · 9쪽이 5cm 늘어 「시연 콘솔」 행이 11쪽으로 밀림)
#    점검 · 설정 = 두 화면의 가운데 절반을 좌우로 붙인 1장(위아래 2장이면 칸이 4.7cm)
from PIL import Image
창 = {k: json.loads((출력 / f"{k}_창.json").read_text()) for k in ("결과창", "점검", "설정")}
여유 = 24
def 세로(*ks):
    return min(창[k][1] for k in ks) - 여유, max(창[k][1] + 창[k][3] for k in ks) + 여유
결 = Image.open(출력 / "결과창_원본.png").convert("RGB")
a, b = 세로("결과창"); 결 = 결.crop((0, max(0, a), W, min(H, b)))
점, 설 = (Image.open(출력 / f"{k}_원본.png").convert("RGB") for k in ("점검", "설정"))
띠 = lambda im: im.crop((W // 4, 0, W * 3 // 4, H))
합 = Image.new("RGB", (W, H)); 합.paste(띠(점), (0, 0)); 합.paste(띠(설), (W // 2, 0))
a, b = 세로("점검", "설정"); 합 = 합.crop((0, max(0, a), W, min(H, b)))
for 이름, im in (("s08_결과창.jpg", 결), ("s09_점검과설정.jpg", 합)):
    im.resize((1200, round(1200 * im.size[1] / W)), Image.LANCZOS).save(출력 / 이름, quality=90)
