"""공통 설정: 한글 폰트, 색상, 경로."""
from pathlib import Path
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager

ROOT = Path(__file__).resolve().parents[1]
FIG = ROOT / "docs" / "figures"
DATA = ROOT / "data"
FIG.mkdir(parents=True, exist_ok=True)
DATA.mkdir(parents=True, exist_ok=True)

# 한글 폰트 (Noto Sans CJK KR > NanumGothic > Malgun Gothic 순으로 탐색)
for name in ["Noto Sans CJK KR", "NanumGothic", "Malgun Gothic", "AppleGothic"]:
    if any(name == f.name for f in font_manager.fontManager.ttflist):
        plt.rcParams["font.family"] = name
        break
plt.rcParams["axes.unicode_minus"] = False
plt.rcParams["figure.dpi"] = 110
plt.rcParams["savefig.dpi"] = 160
plt.rcParams["axes.grid"] = True
plt.rcParams["grid.alpha"] = 0.3

# 색상: v1(중간 설계) = 회색/주황, v2(기말 고도화) = 파랑
C_V1 = "#E07B39"
C_V2 = "#1F5FAD"
C_REF = "#6B7280"
C_OK = "#16A34A"
C_ERR = "#DC2626"

SIGMA = 5.670374419e-8  # Stefan-Boltzmann
T_AMB = 25.0
