"""Render every tab of the GUI to PNG files, connected to the real printer, without showing a window.

    QT_QPA_PLATFORM=offscreen .venv/bin/python tools/screenshot.py OUTPUT_DIR [--wait SECONDS]

Use it to check layout/text changes (agents: look at the PNGs after editing the GUI).
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from PySide6.QtCore import QLocale, Qt, QTimer  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from kobra3.gui.main_window import MainWindow  # noqa: E402
from kobra3.gui.theme import STYLE, load_fonts  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("out")
ap.add_argument("--wait", type=float, default=8)
args = ap.parse_args()
out = Path(args.out)
out.mkdir(parents=True, exist_ok=True)

app = QApplication(sys.argv)
QLocale.setDefault(QLocale(QLocale.Persian, QLocale.Iran))
app.setLayoutDirection(Qt.RightToLeft)
app.setFont(load_fonts())
app.setStyleSheet(STYLE)
win = MainWindow()
win.resize(900, 680)
win.show()


def shoot(i=0):
    if i >= win.tabs.count():
        app.quit()
        return
    win.tabs.setCurrentIndex(i)
    QTimer.singleShot(1500, lambda: (win.grab().save(str(out / f"{i + 1}.png")), shoot(i + 1)))


QTimer.singleShot(int(args.wait * 1000), shoot)
app.exec()
print("saved to", out)
