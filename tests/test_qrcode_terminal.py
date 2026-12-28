import base64
from io import BytesIO

from PIL import Image

import tools.utils as crawler_util


def _sample_qrcode_base64() -> str:
    image = Image.new("RGB", (12, 12), "white")
    for x in range(2, 10):
        image.putpixel((x, 2), (0, 0, 0))
        image.putpixel((x, 9), (0, 0, 0))
    for y in range(2, 10):
        image.putpixel((2, y), (0, 0, 0))
        image.putpixel((9, y), (0, 0, 0))

    buffer = BytesIO()
    image.save(buffer, format="PNG")
    return base64.b64encode(buffer.getvalue()).decode("utf-8")


def test_show_qrcode_in_terminal_does_not_open_image_viewer(monkeypatch, capsys):
    def fail_show(_image):
        raise AssertionError("image viewer should not be opened in terminal mode")

    monkeypatch.setattr(Image.Image, "show", fail_show)

    crawler_util.show_qrcode(_sample_qrcode_base64(), terminal=True, terminal_width=48)

    output = capsys.readouterr().out
    assert "Scan the QR code below" in output
    assert "Waiting for scan confirmation" in output
    assert "██" in output
