"""web/src/simulator.html + web/vendor/three.min.js -> web/index.html (단일 파일, 오프라인 실행 가능)"""
from pathlib import Path
W = Path(__file__).resolve().parent.parent / "web"
src = (W / "src/simulator.html").read_text(encoding="utf-8")
three = (W / "vendor/three.min.js").read_text(encoding="utf-8")
out = src.replace("<!--THREE-->", "<script>/* three.js r128, MIT License (web/vendor/LICENSE) */\n" + three + "\n</script>")
(W / "index.html").write_text(out, encoding="utf-8")
print("wrote", W / "index.html", len(out) // 1024, "KB")
