import sys
import os
from PyQt6.QtWidgets import QApplication
from PyQt6.QtGui import QPixmap, QPainter, QImage, QPen, QColor, QIcon, QByteArray, QBuffer
from PyQt6.QtCore import Qt
import struct

app = QApplication(sys.argv)

def create_icon_file():
    size = 256
    pixmap = QPixmap(size, size)
    pixmap.fill(QColor(0, 0, 0, 0))

    image = QImage(size, size, QImage.Format.Format_ARGB32)
    image.fill(QColor(0, 0, 0, 0))

    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)

    gray = QColor(138, 138, 138, 255)

    padding = 30
    painter.fillRect(padding, padding, size - 2 * padding, size - 2 * padding, gray)

    pen = QPen(gray, 20)

    points = [
        (140, 200),
        (200, 260),
        (380, 100)
    ]
    scaled = [(int(x * size / 512), int(y * size / 512)) for x, y in points]

    painter.setPen(pen)
    painter.drawLine(scaled[0][0], scaled[0][1], scaled[1][0], scaled[1][1])
    painter.drawLine(scaled[1][0], scaled[1][1], scaled[2][0], scaled[2][1])

    painter.end()

    painter2 = QPainter(pixmap)
    painter2.drawImage(0, 0, image)
    painter2.end()

    pixmap.save("app.png", "PNG")
    print("Saved app.png")

    sizes = [(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]
    images = []
    for w, h in sizes:
        img_copy = QImage(size, size, QImage.Format.Format_ARGB32)
        img_copy.fill(QColor(0, 0, 0, 0))
        p = QPainter(img_copy)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(padding, padding, size - 2 * padding, size - 2 * padding, gray)
        p.setPen(QPen(gray, 20))
        p.drawLine(scaled[0][0], scaled[0][1], scaled[1][0], scaled[1][1])
        p.drawLine(scaled[1][0], scaled[1][1], scaled[2][0], scaled[2][1])
        p.end()

        scaled_img = img_copy.scaled(w, h, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
        images.append(scaled_img)

    with open("app.ico", 'wb') as f:
        f.write(struct.pack('<HHH', 0, 1, len(sizes)))

        offset = 6 + 16 * len(sizes)
        png_datas = []
        for i, (w, h) in enumerate(sizes):
            img_data = images[i]
            ba = QByteArray()
            buf = QBuffer(ba)
            img_data.save(buf, "PNG")
            png_data = ba.data()
            png_datas.append(png_data)
            f.write(struct.pack('<BBBBHHII', w if w != 256 else 0, h if h != 256 else 0, 0, 0, 1, 32, len(png_data), offset))
            offset += len(png_data)

        for png_data in png_datas:
            f.write(png_data)

    print("Saved app.ico")

create_icon_file()