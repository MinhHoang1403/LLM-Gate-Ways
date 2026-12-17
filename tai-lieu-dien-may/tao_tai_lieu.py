# /// script
# requires-python = ">=3.12"
# dependencies = ["python-docx>=1.1", "openpyxl>=3.1", "reportlab>=4.2"]
# ///
"""Sinh bộ tài liệu giả lập của cửa hàng "Điện Máy Ánh Sao" để thử chế độ Tài liệu.

Mọi hãng, model, giá, địa chỉ, số điện thoại đều bịa (không trùng sản phẩm thật), để Gemini
không trả lời được bằng kiến thức sẵn có mà phải tìm trong tài liệu: thử được khách quan.

Ba thư mục ứng với ba kho của cửa hàng: san-pham-dien-tu, san-pham-gia-dung, chinh-sach-doi-tra.
Mỗi kho có nhiều định dạng (Word .docx, PDF, Excel .xlsx, CSV) để thử Google đọc được cả bảng.
File CAU-HOI-THU.md: câu hỏi kèm đáp án và file nguồn, sinh từ cùng dữ liệu nên luôn khớp.

Chạy lại (cần Windows có font Arial để PDF hiện đúng dấu tiếng Việt):
    uv run tao_tai_lieu.py
"""

import csv
from pathlib import Path

from docx import Document
from docx.shared import Pt
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

ROOT = Path(__file__).parent
SHOP = "Điện Máy Ánh Sao"
HOTLINE = "1800 0000 (miễn phí, 8:00–21:00 mỗi ngày)"
NOTE = "Tài liệu giả lập để thử hệ thống; hãng, model, giá và địa chỉ đều không có thật."
ELECTRICITY_PRICE = 3_000  # đồng/kWh, giá giả định dùng trong cẩm nang tiết kiệm điện


def vnd(amount: int) -> str:
    """Định dạng tiền kiểu Việt Nam: 24990000 → '24.990.000 đ'."""
    return f"{amount:,}".replace(",", ".") + " đ"


# --------------------------------------------------------------------------------------------
# Dữ liệu sản phẩm điện tử
# --------------------------------------------------------------------------------------------

PHONE_COLS = [
    "Mã", "Tên sản phẩm", "Hãng", "Màn hình (inch)", "Chip", "RAM (GB)", "Bộ nhớ (GB)",
    "Pin (mAh)", "Sạc nhanh (W)", "Camera chính (MP)", "Kháng nước", "Giá niêm yết",
    "Giá khuyến mãi", "Màu", "Bảo hành (tháng)", "Tồn kho",
]  # fmt: skip
PHONES = [
    ("DT01", "Novaphone X15 Pro", "Novaphone", 6.7, "Helix A18", 12, 256, 5000, 65, 200, "IP68", 24_990_000, 22_990_000, "Đen, Titan", 12, 35),
    ("DT02", "Novaphone X15", "Novaphone", 6.4, "Helix A18", 8, 128, 4600, 45, 108, "IP68", 18_990_000, 17_490_000, "Đen, Xanh, Hồng", 12, 52),
    ("DT03", "Novaphone X15 Ultra", "Novaphone", 6.9, "Helix A18 Max", 16, 512, 5500, 80, 200, "IP68", 32_990_000, 30_990_000, "Titan, Bạc", 12, 14),
    ("DT04", "Novaphone A55", "Novaphone", 6.5, "Helix M7", 8, 256, 5000, 25, 50, "IP67", 8_490_000, 7_990_000, "Xanh, Trắng", 12, 60),
    ("DT05", "Novaphone A35", "Novaphone", 6.5, "Helix M5", 6, 128, 5000, 25, 50, "IP54", 5_990_000, 5_490_000, "Đen, Tím", 12, 75),
    ("DT06", "Novaphone A15", "Novaphone", 6.6, "Helix M3", 4, 64, 5000, 15, 13, "Không", 3_290_000, 2_990_000, "Đen, Xanh", 12, 90),
    ("DT07", "Lumio Fold 2", "Lumio", 7.8, "Orion 9", 12, 512, 4400, 45, 50, "IPX8", 41_990_000, 38_990_000, "Đen, Kem", 18, 6),
    ("DT08", "Lumio Flip 2", "Lumio", 6.7, "Orion 8", 8, 256, 3700, 25, 50, "IPX8", 22_990_000, 19_990_000, "Tím, Vàng", 18, 11),
    ("DT09", "Lumio S24", "Lumio", 6.2, "Orion 9", 8, 256, 4000, 45, 50, "IP68", 19_990_000, 18_490_000, "Đen, Xám, Vàng", 18, 40),
    ("DT10", "Lumio S24 Plus", "Lumio", 6.7, "Orion 9", 12, 256, 4900, 45, 50, "IP68", 23_990_000, 21_990_000, "Đen, Tím", 18, 22),
    ("DT11", "Lumio Note 13", "Lumio", 6.67, "Orion 6", 8, 256, 5100, 33, 108, "IP54", 6_490_000, 5_990_000, "Xanh, Đen", 18, 70),
    ("DT12", "Lumio Note 13 Pro", "Lumio", 6.67, "Orion 7", 12, 512, 5100, 67, 200, "IP68", 9_490_000, 8_790_000, "Tím, Đen", 18, 33),
    ("DT13", "Kairo K9", "Kairo", 6.78, "Zen 800", 12, 256, 6000, 100, 50, "IP65", 13_990_000, 12_990_000, "Xanh lá, Đen", 12, 25),
    ("DT14", "Kairo K9 Lite", "Kairo", 6.6, "Zen 600", 8, 256, 5500, 66, 50, "IP54", 8_990_000, 8_490_000, "Bạc, Đen", 12, 41),
    ("DT15", "Kairo Play 5", "Kairo", 6.56, "Zen 300", 6, 128, 5000, 18, 50, "Không", 4_290_000, 3_990_000, "Xanh, Cam", 12, 58),
    ("DT16", "Kairo Rugged R2", "Kairo", 6.1, "Zen 500", 8, 128, 8000, 33, 48, "IP69", 7_990_000, 7_490_000, "Đen, Cam", 12, 17),
    ("DT17", "Novaphone X14 (đời trước, xả kho)", "Novaphone", 6.4, "Helix A17", 8, 128, 4500, 45, 50, "IP68", 14_990_000, 11_990_000, "Đen", 12, 9),
    ("DT18", "Lumio Mini", "Lumio", 5.8, "Orion 8", 8, 128, 3300, 25, 50, "IP67", 12_990_000, 11_490_000, "Trắng, Xanh", 18, 19),
    ("DT19", "Kairo Senior S1 (điện thoại phím bấm 4G)", "Kairo", 2.4, "Không", 0.05, 0.13, 1800, 5, 0.3, "Không", 990_000, 890_000, "Đen, Đỏ", 12, 44),
    ("DT20", "Lumio A05", "Lumio", 6.7, "Orion 3", 4, 64, 5000, 10, 13, "Không", 2_690_000, 2_490_000, "Đen, Xanh", 18, 80),
]  # fmt: skip

TABLET_COLS = [
    "Mã", "Tên sản phẩm", "Hãng", "Màn hình (inch)", "Chip", "RAM (GB)", "Bộ nhớ (GB)",
    "Pin (mAh)", "Hỗ trợ bút", "Kết nối", "Giá niêm yết", "Giá khuyến mãi", "Bảo hành (tháng)",
]  # fmt: skip
TABLETS = [
    ("MB01", "Novapad 11", "Novaphone", 11.0, "Helix M7", 8, 128, 8000, "Có (bán riêng)", "Wi-Fi", 9_990_000, 9_290_000, 12),
    ("MB02", "Novapad 11 5G", "Novaphone", 11.0, "Helix M7", 8, 256, 8000, "Có (bán riêng)", "Wi-Fi + 5G", 12_990_000, 12_290_000, 12),
    ("MB03", "Novapad Pro 13", "Novaphone", 13.0, "Helix A18", 16, 512, 10_200, "Có (kèm theo máy)", "Wi-Fi", 28_990_000, 26_990_000, 12),
    ("MB04", "Lumio Tab S9", "Lumio", 12.4, "Orion 9", 12, 256, 10_090, "Có (kèm theo máy)", "Wi-Fi", 21_990_000, 19_990_000, 18),
    ("MB05", "Lumio Tab A9", "Lumio", 8.7, "Orion 3", 4, 64, 5100, "Không", "Wi-Fi + 4G", 3_990_000, 3_690_000, 18),
    ("MB06", "Kairo Pad 6", "Kairo", 10.6, "Zen 600", 6, 128, 7500, "Không", "Wi-Fi", 5_490_000, 4_990_000, 12),
    ("MB07", "Kairo Pad 6 Kids (kèm ốp chống sốc)", "Kairo", 10.6, "Zen 300", 4, 64, 7500, "Không", "Wi-Fi", 3_490_000, 3_190_000, 12),
    ("MB08", "Lumio Tab S9 FE", "Lumio", 10.9, "Orion 7", 8, 128, 8000, "Có (kèm theo máy)", "Wi-Fi", 10_490_000, 9_690_000, 18),
]  # fmt: skip

LAPTOP_COLS = [
    "Mã", "Tên sản phẩm", "Hãng", "CPU", "RAM (GB)", "SSD (GB)", "Màn hình", "Card đồ họa",
    "Trọng lượng (kg)", "Pin (giờ)", "Hợp với", "Giá niêm yết", "Giá khuyến mãi", "Bảo hành (tháng)",
]  # fmt: skip
LAPTOPS = [
    ("LT01", "Vexa Air 13", "Vexa", "Helix L3 (8 nhân)", 16, 512, '13,6" 2560x1664', "Tích hợp 8 nhân", 1.24, 18, "Văn phòng, di chuyển nhiều", 27_990_000, 25_990_000, 12),
    ("LT02", "Vexa Pro 14", "Vexa", "Helix L3 Pro (12 nhân)", 18, 512, '14,2" 3024x1964 120Hz', "Tích hợp 18 nhân", 1.60, 17, "Đồ họa, lập trình", 44_990_000, 42_490_000, 12),
    ("LT03", "Vexa Pro 16", "Vexa", "Helix L3 Max (16 nhân)", 36, 1024, '16,2" 3456x2234 120Hz', "Tích hợp 40 nhân", 2.15, 18, "Dựng video, 3D", 69_990_000, 66_990_000, 12),
    ("LT04", "Orbis Book 14", "Orbis", "Core i5 thế hệ 13 (10 nhân)", 16, 512, '14" Full HD IPS', "Tích hợp", 1.45, 10, "Văn phòng, sinh viên", 16_990_000, 15_490_000, 24),
    ("LT05", "Orbis Book 15", "Orbis", "Core i3 thế hệ 13 (6 nhân)", 8, 256, '15,6" Full HD', "Tích hợp", 1.70, 8, "Học sinh, văn phòng cơ bản", 11_490_000, 10_490_000, 24),
    ("LT06", "Orbis Book 16 OLED", "Orbis", "Core i7 thế hệ 13 (14 nhân)", 16, 1024, '16" 3,2K OLED', "Tích hợp", 1.88, 11, "Thiết kế ảnh, văn phòng", 25_990_000, 23_990_000, 24),
    ("LT07", "Orbis Strix G16", "Orbis", "Core i7 thế hệ 14 (20 nhân)", 16, 1024, '16" 2,5K 240Hz', "RTX 4060 8 GB", 2.50, 5, "Chơi game, dựng video", 39_990_000, 36_990_000, 24),
    ("LT08", "Orbis Strix G18", "Orbis", "Core i9 thế hệ 14 (24 nhân)", 32, 2048, '18" 2,5K 240Hz', "RTX 4080 12 GB", 3.10, 4, "Chơi game nặng, 3D", 74_990_000, 69_990_000, 24),
    ("LT09", "Kairo Slim 14", "Kairo", "Ryzen 5 7530U (6 nhân)", 16, 512, '14" Full HD', "Tích hợp", 1.39, 9, "Học sinh, sinh viên", 13_490_000, 12_290_000, 12),
    ("LT10", "Kairo Slim 15", "Kairo", "Ryzen 7 7730U (8 nhân)", 16, 512, '15,6" Full HD', "Tích hợp", 1.65, 9, "Văn phòng", 15_990_000, 14_490_000, 12),
    ("LT11", "Kairo Nitro 5", "Kairo", "Ryzen 7 7735HS (8 nhân)", 16, 512, '15,6" Full HD 144Hz', "RTX 4050 6 GB", 2.30, 5, "Chơi game tầm trung", 24_990_000, 22_490_000, 12),
    ("LT12", "Kairo Flex 14 (gập 360°)", "Kairo", "Ryzen 5 8640U (6 nhân)", 16, 512, '14" cảm ứng 2K', "Tích hợp", 1.50, 12, "Ghi chú bằng bút, di chuyển", 17_990_000, 16_990_000, 12),
    ("LT13", "Vexa Air 15", "Vexa", "Helix L3 (8 nhân)", 16, 512, '15,3" 2880x1864', "Tích hợp 10 nhân", 1.51, 18, "Văn phòng, màn hình lớn", 32_990_000, 30_990_000, 12),
    ("LT14", "Orbis ProArt 16", "Orbis", "Core Ultra 9 (16 nhân)", 32, 2048, '16" 4K OLED cảm ứng', "RTX 4070 8 GB", 2.40, 8, "Dựng phim, thiết kế chuyên nghiệp", 62_990_000, 59_990_000, 24),
    ("LT15", "Kairo Chromebook 11", "Kairo", "Celeron N4500 (2 nhân)", 4, 64, '11,6" HD', "Tích hợp", 1.20, 10, "Trẻ em học trực tuyến", 5_990_000, 5_490_000, 12),
    ("LT16", "Orbis Book 14 Pro", "Orbis", "Core Ultra 7 (16 nhân)", 32, 1024, '14" 2,8K OLED 120Hz', "Tích hợp", 1.28, 14, "Doanh nhân, di chuyển", 34_990_000, 32_990_000, 24),
    ("LT17", "Kairo Nitro 16", "Kairo", "Ryzen 9 7945HX (16 nhân)", 32, 1024, '16" 2,5K 165Hz', "RTX 4070 8 GB", 2.60, 5, "Chơi game, lập trình nặng", 42_990_000, 39_990_000, 12),
    ("LT18", "Orbis Book 15 Student", "Orbis", "Core i5 thế hệ 12 (10 nhân)", 8, 512, '15,6" Full HD', "Tích hợp", 1.75, 7, "Sinh viên", 12_990_000, 11_490_000, 24),
]  # fmt: skip

TV_COLS = [
    "Mã", "Tên sản phẩm", "Hãng", "Kích thước (inch)", "Độ phân giải", "Tấm nền", "Tần số quét (Hz)",
    "Hệ điều hành", "Công suất loa (W)", "Giá niêm yết", "Giá khuyến mãi",
]  # fmt: skip
TVS = [
    ("TV01", "Vistara 43A1", "Vistara", 43, "Full HD", "LED", 60, "VistaOS", 20, 6_490_000, 5_790_000),
    ("TV02", "Vistara 50U2", "Vistara", 50, "4K", "LED", 60, "VistaOS", 20, 9_990_000, 8_990_000),
    ("TV03", "Vistara 55U2", "Vistara", 55, "4K", "LED", 60, "VistaOS", 20, 11_990_000, 10_490_000),
    ("TV04", "Vistara 55Q7", "Vistara", 55, "4K", "QLED", 120, "VistaOS", 40, 17_990_000, 15_990_000),
    ("TV05", "Vistara 65Q7", "Vistara", 65, "4K", "QLED", 120, "VistaOS", 40, 24_990_000, 22_490_000),
    ("TV06", "Vistara 75Q7", "Vistara", 75, "4K", "QLED", 120, "VistaOS", 40, 36_990_000, 32_990_000),
    ("TV07", "Lumio OLED 55C4", "Lumio", 55, "4K", "OLED", 144, "LumiOS", 40, 32_990_000, 29_990_000),
    ("TV08", "Lumio OLED 65C4", "Lumio", 65, "4K", "OLED", 144, "LumiOS", 40, 45_990_000, 41_990_000),
    ("TV09", "Lumio OLED 77G4", "Lumio", 77, "4K", "OLED", 144, "LumiOS", 60, 89_990_000, 82_990_000),
    ("TV10", "Lumio Neo 85QN", "Lumio", 85, "8K", "Neo QLED", 120, "LumiOS", 70, 119_990_000, 109_990_000),
    ("TV11", "Vistara 32H1", "Vistara", 32, "HD", "LED", 60, "VistaOS", 10, 3_990_000, 3_490_000),
    ("TV12", "Lumio Frame 55LS", "Lumio", 55, "4K", "QLED (màn nhám)", 120, "LumiOS", 40, 27_990_000, 25_990_000),
]  # fmt: skip

AUDIO_COLS = [
    "Mã", "Tên sản phẩm", "Loại", "Chống ồn chủ động", "Pin (giờ)", "Kháng nước",
    "Kết nối", "Giá niêm yết", "Giá khuyến mãi",
]  # fmt: skip
AUDIO = [
    ("AT01", "Sonix Halo 700", "Tai nghe chụp tai", "Có", 30, "Không", "Bluetooth 5.3, jack 3,5 mm", 8_990_000, 7_990_000),
    ("AT02", "Sonix Halo 500", "Tai nghe chụp tai", "Có", 50, "Không", "Bluetooth 5.3", 4_490_000, 3_990_000),
    ("AT03", "Sonix Buds Pro 3", "Tai nghe nhét tai không dây", "Có", 8, "IPX4", "Bluetooth 5.4", 5_490_000, 4_990_000),
    ("AT04", "Sonix Buds 3", "Tai nghe nhét tai không dây", "Không", 6, "IPX4", "Bluetooth 5.3", 1_990_000, 1_690_000),
    ("AT05", "Sonix Sport Fit", "Tai nghe thể thao (móc tai)", "Không", 10, "IP57", "Bluetooth 5.3", 2_490_000, 2_190_000),
    ("AT06", "Sonix Bar 500", "Loa thanh (soundbar) 3.1", "-", 0, "-", "HDMI eARC, quang học, Bluetooth", 7_990_000, 6_990_000),
    ("AT07", "Sonix Bar 900", "Loa thanh (soundbar) 5.1.2 Dolby Atmos", "-", 0, "-", "HDMI eARC, Wi-Fi, Bluetooth", 19_990_000, 17_990_000),
    ("AT08", "Sonix Go 2", "Loa di động", "-", 12, "IP67", "Bluetooth 5.3", 1_490_000, 1_290_000),
    ("AT09", "Sonix Party 300", "Loa kéo karaoke (kèm 2 micro)", "-", 15, "Không", "Bluetooth, USB, thẻ nhớ", 6_490_000, 5_790_000),
    ("AT10", "Lumio Buds 2 Pro", "Tai nghe nhét tai không dây", "Có", 7, "IPX7", "Bluetooth 5.3", 4_290_000, 3_790_000),
]  # fmt: skip

ACCESSORY_COLS = ["Mã", "Tên phụ kiện", "Loại", "Dùng được với", "Giá", "Bảo hành (tháng)"]
ACCESSORIES = [
    ("PK01", "Củ sạc Novaphone 65W GaN", "Củ sạc", "Novaphone X15 Pro, X15 Ultra (sạc tối đa); máy khác sạc theo khả năng", 790_000, 12),
    ("PK02", "Củ sạc Lumio 45W", "Củ sạc", "Lumio S24, S24 Plus, Fold 2", 590_000, 12),
    ("PK03", "Củ sạc Kairo 100W SuperDart", "Củ sạc", "Kairo K9 (sạc đầy 0–100% khoảng 26 phút)", 890_000, 12),
    ("PK04", "Cáp USB-C sang USB-C 1 m (60W)", "Cáp", "Mọi máy cổng USB-C", 190_000, 6),
    ("PK05", "Cáp USB-C bọc dù 2 m (100W)", "Cáp", "Mọi máy cổng USB-C, laptop sạc qua USB-C", 290_000, 12),
    ("PK06", "Sạc dự phòng Ánh Sao 10.000 mAh 22,5W", "Sạc dự phòng", "Điện thoại, tai nghe", 390_000, 12),
    ("PK07", "Sạc dự phòng Ánh Sao 20.000 mAh 65W", "Sạc dự phòng", "Điện thoại, máy tính bảng, laptop USB-C", 990_000, 12),
    ("PK08", "Đế sạc không dây 15W", "Sạc không dây", "Novaphone X15 series, Lumio S24 series", 450_000, 12),
    ("PK09", "Ốp lưng Novaphone X15 Pro silicon", "Ốp lưng", "Novaphone X15 Pro", 290_000, 0),
    ("PK10", "Ốp lưng Lumio S24 trong suốt", "Ốp lưng", "Lumio S24", 190_000, 0),
    ("PK11", "Kính cường lực Novaphone X15 (bộ 2 miếng)", "Dán màn hình", "Novaphone X15", 150_000, 0),
    ("PK12", "Bút Novapen 2", "Bút cảm ứng", "Novapad 11, Novapad 11 5G", 1_990_000, 12),
    ("PK13", "Bàn phím kiêm bao da Novapad Pro 13", "Bàn phím", "Novapad Pro 13", 4_490_000, 12),
    ("PK14", "Chuột không dây Orbis M2", "Chuột", "Laptop, máy tính bảng có Bluetooth", 390_000, 12),
    ("PK15", "Chuột chơi game Orbis G5 (26.000 DPI)", "Chuột", "Máy tính Windows, macOS", 1_290_000, 24),
    ("PK16", "Bàn phím cơ Orbis K7 (switch đỏ)", "Bàn phím", "Máy tính có USB hoặc Bluetooth", 1_890_000, 24),
    ("PK17", "Balo laptop chống nước 15,6 inch", "Balo, túi", "Laptop tới 15,6 inch", 590_000, 6),
    ("PK18", "Túi chống sốc 14 inch", "Balo, túi", "Laptop tới 14 inch", 290_000, 0),
    ("PK19", "Hub USB-C 7 trong 1 (HDMI 4K, thẻ SD, 3 USB-A, sạc 100W)", "Hub chuyển đổi", "Laptop, máy tính bảng cổng USB-C", 890_000, 12),
    ("PK20", "Thẻ nhớ microSD 128 GB", "Thẻ nhớ", "Điện thoại, máy tính bảng, camera có khe microSD", 290_000, 60),
    ("PK21", "Ổ cứng di động SSD 1 TB USB-C", "Lưu trữ", "Máy tính, máy tính bảng, điện thoại USB-C", 2_190_000, 36),
    ("PK22", "Giá treo TV cố định 32–55 inch", "Giá treo TV", "TV 32–55 inch, chuẩn VESA tới 400x400", 290_000, 12),
    ("PK23", "Giá treo TV xoay 55–85 inch", "Giá treo TV", "TV 55–85 inch, chuẩn VESA tới 600x400", 1_290_000, 12),
    ("PK24", "Cáp HDMI 2.1 dài 2 m (8K)", "Cáp", "TV, máy chơi game, laptop", 350_000, 12),
    ("PK25", "Micro không dây Sonix M1 (bộ 2 chiếc)", "Micro", "Loa Sonix Party 300, đầu karaoke", 1_490_000, 12),
    ("PK26", "Đồng hồ thông minh Lumio Watch 7", "Đồng hồ thông minh", "Điện thoại Android", 6_990_000, 18),
    ("PK27", "Vòng đeo tay Kairo Band 9", "Vòng đeo tay", "Điện thoại Android, iOS", 890_000, 12),
    ("PK28", "Camera an ninh Ánh Sao C2 (2K, xoay 360°)", "Camera", "Ứng dụng Ánh Sao Home trên điện thoại", 790_000, 24),
    ("PK29", "Bộ phát Wi-Fi 6 Orbis AX3000", "Thiết bị mạng", "Mọi thiết bị Wi-Fi", 1_590_000, 36),
    ("PK30", "Loa thông minh Sonix Home Mini", "Loa thông minh", "Điều khiển bằng giọng nói tiếng Việt", 1_190_000, 12),
]  # fmt: skip

# --------------------------------------------------------------------------------------------
# Dữ liệu gia dụng
# --------------------------------------------------------------------------------------------

FRIDGE_COLS = [
    "Mã", "Tên sản phẩm", "Kiểu", "Dung tích (lít)", "Inverter", "Điện năng (kWh/năm)",
    "Phù hợp", "Giá niêm yết", "Giá khuyến mãi",
]  # fmt: skip
FRIDGES = [
    ("TL01", "Frostar F180 (1 cửa)", "1 cửa", 93, "Không", 230, "1 người, phòng trọ", 3_290_000, 2_990_000),
    ("TL02", "Frostar F250", "Ngăn đá trên", 243, "Có", 280, "2–3 người", 6_490_000, 5_890_000),
    ("TL03", "Frostar F320", "Ngăn đá trên", 319, "Có", 310, "3–4 người", 8_490_000, 7_690_000),
    ("TL04", "Frostar B360", "Ngăn đá dưới", 356, "Có", 300, "3–4 người", 11_990_000, 10_990_000),
    ("TL05", "Frostar B420", "Ngăn đá dưới", 418, "Có", 330, "4–5 người", 14_990_000, 13_490_000),
    ("TL06", "Frostar M480 (4 cửa, Multi Door)", "4 cửa", 482, "Có", 390, "5–6 người", 19_990_000, 17_990_000),
    ("TL07", "Frostar S600 (Side by Side)", "Side by Side", 602, "Có", 450, "Trên 6 người", 24_990_000, 22_490_000),
    ("TL08", "Frostar S650 Water (lấy nước ngoài)", "Side by Side", 648, "Có", 470, "Trên 6 người", 29_990_000, 26_990_000),
    ("TL09", "Frostar Mini 50", "Mini", 50, "Không", 160, "Phòng ngủ, khách sạn", 2_490_000, 2_290_000),
    ("TL10", "Frostar W120 (tủ mát trưng bày)", "Tủ mát 1 cánh kính", 120, "Không", 520, "Cửa hàng bán nước", 6_990_000, 6_490_000),
]  # fmt: skip

WASHER_COLS = [
    "Mã", "Tên sản phẩm", "Kiểu", "Khối lượng giặt (kg)", "Sấy (kg)", "Inverter",
    "Tốc độ vắt (vòng/phút)", "Giá niêm yết", "Giá khuyến mãi",
]  # fmt: skip
WASHERS = [
    ("MG01", "Aquawash T8 (cửa trên)", "Cửa trên", 8, 0, "Không", 700, 4_990_000, 4_490_000),
    ("MG02", "Aquawash T10 (cửa trên)", "Cửa trên", 10, 0, "Có", 800, 6_990_000, 6_290_000),
    ("MG03", "Aquawash T12 (cửa trên)", "Cửa trên", 12, 0, "Có", 800, 8_490_000, 7_690_000),
    ("MG04", "Aquawash F9 (cửa trước)", "Cửa trước", 9, 0, "Có", 1200, 9_490_000, 8_490_000),
    ("MG05", "Aquawash F10 (cửa trước)", "Cửa trước", 10, 0, "Có", 1400, 11_490_000, 10_290_000),
    ("MG06", "Aquawash FD10 (giặt sấy)", "Cửa trước, giặt sấy", 10, 6, "Có", 1400, 16_990_000, 15_490_000),
    ("MG07", "Aquawash FD12 (giặt sấy)", "Cửa trước, giặt sấy", 12, 8, "Có", 1400, 21_990_000, 19_990_000),
    ("MG08", "Aquawash Twin 2 (lồng đôi)", "2 lồng (giặt riêng đồ trẻ em)", 12, 0, "Có", 1200, 26_990_000, 24_490_000),
    ("MG09", "Aquawash Mini 3 (giặt đồ em bé)", "Cửa trên mini", 3, 0, "Không", 600, 2_990_000, 2_690_000),
    ("MG10", "Aquawash D9 (máy sấy bơm nhiệt)", "Máy sấy riêng", 0, 9, "Có", 0, 17_990_000, 15_990_000),
]  # fmt: skip

AIRCON_COLS = [
    "Mã", "Tên sản phẩm", "Công suất", "Diện tích phòng (m²)", "Inverter", "Hai chiều (sưởi)",
    "Gas", "Điện năng (kWh/năm)", "Giá niêm yết", "Giá khuyến mãi",
]  # fmt: skip
AIRCONS = [
    ("DH01", "Breezo Cool 9", "1 HP (9.000 BTU)", "Dưới 15", "Không", "Không", "R32", 900, 6_490_000, 5_890_000),
    ("DH02", "Breezo Inverter 9", "1 HP (9.000 BTU)", "Dưới 15", "Có", "Không", "R32", 620, 7_990_000, 7_290_000),
    ("DH03", "Breezo Inverter 12", "1,5 HP (12.000 BTU)", "15–20", "Có", "Không", "R32", 830, 9_990_000, 9_190_000),
    ("DH04", "Breezo Inverter 18", "2 HP (18.000 BTU)", "20–30", "Có", "Không", "R32", 1250, 15_990_000, 14_490_000),
    ("DH05", "Breezo Inverter 24", "2,5 HP (24.000 BTU)", "30–40", "Có", "Không", "R32", 1650, 21_990_000, 19_990_000),
    ("DH06", "Breezo Heat 12 (hai chiều)", "1,5 HP (12.000 BTU)", "15–20", "Có", "Có", "R32", 870, 12_490_000, 11_490_000),
    ("DH07", "Breezo Heat 18 (hai chiều)", "2 HP (18.000 BTU)", "20–30", "Có", "Có", "R32", 1290, 18_490_000, 16_990_000),
    ("DH08", "Breezo Cassette 36 (âm trần)", "4 HP (36.000 BTU)", "50–60", "Có", "Không", "R410A", 2900, 38_990_000, 35_990_000),
    ("DH09", "Breezo Portable 9 (di động)", "1 HP (9.000 BTU)", "Dưới 12", "Không", "Không", "R290", 950, 7_490_000, 6_990_000),
    ("DH10", "Breezo Premium 12 (lọc bụi mịn PM2.5)", "1,5 HP (12.000 BTU)", "15–20", "Có", "Không", "R32", 760, 14_990_000, 13_490_000),
]  # fmt: skip

KITCHEN_COLS = ["Mã", "Tên sản phẩm", "Loại", "Thông số chính", "Công suất (W)", "Giá niêm yết", "Giá khuyến mãi", "Bảo hành (tháng)"]  # fmt: skip
KITCHEN = [
    ("NB01", "Cucina R18 nồi cơm điện tử", "Nồi cơm điện", "1,8 lít, lòng nồi chống dính 5 lớp", 860, 1_890_000, 1_690_000, 12),
    ("NB02", "Cucina RIH10 nồi cơm cao tần", "Nồi cơm điện", "1 lít, nấu cao tần (IH), 12 chế độ", 1200, 3_990_000, 3_590_000, 24),
    ("NB03", "Cucina RB12 nồi cơm cơ", "Nồi cơm điện", "1,2 lít, nắp gài", 500, 590_000, 490_000, 12),
    ("NB04", "Cucina I2 bếp từ đôi", "Bếp từ", "2 vùng nấu, mặt kính chịu lực", 4000, 8_990_000, 7_990_000, 24),
    ("NB05", "Cucina I1 bếp từ đơn", "Bếp từ", "1 vùng nấu, kèm nồi lẩu", 2100, 1_290_000, 1_090_000, 12),
    ("NB06", "Cucina AF6 nồi chiên không dầu", "Nồi chiên không dầu", "6 lít, cửa kính", 1700, 2_490_000, 2_190_000, 12),
    ("NB07", "Cucina AF12 nồi chiên kiêm lò nướng", "Nồi chiên không dầu", "12 lít, 2 khay, quay gà", 1800, 3_490_000, 2_990_000, 12),
    ("NB08", "Cucina MW25 lò vi sóng có nướng", "Lò vi sóng", "25 lít", 900, 2_790_000, 2_490_000, 12),
    ("NB09", "Cucina B15 máy xay sinh tố", "Máy xay", "1,5 lít, 6 lưỡi dao", 600, 990_000, 850_000, 12),
    ("NB10", "Cucina H17 ấm siêu tốc", "Ấm đun", "1,7 lít, tự ngắt khi sôi", 1800, 450_000, 390_000, 12),
    ("NB11", "Cucina HD8 máy hút mùi kính cong", "Máy hút mùi", "Rộng 70 cm, lực hút 900 m³/giờ", 190, 5_490_000, 4_990_000, 24),
    ("NB12", "Cucina DW12 máy rửa bát", "Máy rửa bát", "12 bộ đồ ăn, sấy khí nóng", 1900, 13_990_000, 12_490_000, 24),
]  # fmt: skip

PURIFIERS = [
    # model, diện tích, CADR, bộ lọc, độ ồn thấp nhất, công suất, giá
    ("PureAir A300", "tới 25 m²", 250, "HEPA H13 + than hoạt tính", 24, 35, 3_490_000),
    ("PureAir A500", "tới 40 m²", 400, "HEPA H13 + than hoạt tính + ion âm", 22, 50, 5_990_000),
    ("PureAir A700", "tới 60 m²", 600, "HEPA H14 + than hoạt tính + tạo ẩm", 20, 65, 9_490_000),
]
PURIFIER_ERRORS = [
    ("E1", "Cửa sau chưa đóng hoặc bộ lọc lắp chưa đúng", "Tắt máy, lắp lại bộ lọc cho khớp, đóng chặt nắp sau."),
    ("E2", "Cảm biến bụi bị bám bẩn", "Dùng tăm bông khô lau ô cảm biến ở cạnh trái; không dùng nước."),
    ("E3", "Quạt không quay (kẹt hoặc hỏng mô tơ)", "Rút điện, kiểm tra vật lạ trong lồng quạt. Vẫn lỗi thì mang tới trung tâm bảo hành."),
    ("E4", "Bộ lọc đã hết hạn (quá 4.300 giờ chạy)", "Thay bộ lọc mới, giữ nút Reset 5 giây để xóa cảnh báo."),
    ("E5", "Hết nước trong ngăn tạo ẩm (chỉ A700)", "Đổ thêm nước sạch tới vạch MAX; không dùng nước nóng trên 40 °C."),
    ("E6", "Mất kết nối Wi-Fi", "Giữ nút Wi-Fi 3 giây, kết nối lại bằng ứng dụng Ánh Sao Home (chỉ Wi-Fi 2,4 GHz)."),
    ("E7", "Điện áp không ổn định", "Cắm sang ổ điện khác, không dùng chung ổ với bàn là, máy sấy tóc."),
    ("E8", "Lỗi bo mạch", "Ngừng dùng, gọi tổng đài để được bảo hành."),
]

INSTALL_FEES = [
    ("Công lắp điều hòa treo tường 1–1,5 HP", "Miễn phí khi mua tại cửa hàng", "300.000 đ"),
    ("Công lắp điều hòa treo tường 2–2,5 HP", "Miễn phí khi mua tại cửa hàng", "400.000 đ"),
    ("Công lắp điều hòa âm trần (cassette)", "1.500.000 đ", "2.000.000 đ"),
    ("Ống đồng kèm bảo ôn, dây điện (1–1,5 HP)", "180.000 đ/mét (miễn phí 3 mét đầu)", "180.000 đ/mét"),
    ("Ống đồng kèm bảo ôn, dây điện (2–2,5 HP)", "220.000 đ/mét (miễn phí 3 mét đầu)", "220.000 đ/mét"),
    ("Giá đỡ cục nóng", "150.000 đ", "150.000 đ"),
    ("Thi công trên cao (tầng 4 trở lên, cần dây an toàn)", "200.000 đ", "200.000 đ"),
    ("Đục tường âm ống", "100.000 đ/mét", "100.000 đ/mét"),
    ("Tháo máy cũ", "150.000 đ", "150.000 đ"),
    ("Vệ sinh điều hòa định kỳ", "150.000 đ/máy (giảm 50% lần đầu trong 12 tháng)", "200.000 đ/máy"),
    ("Nạp gas bổ sung R32", "250.000 đ", "300.000 đ"),
]

POWER_TABLE = [
    ("Điều hòa 1 HP thường (DH01)", 900, 8),
    ("Điều hòa 1 HP inverter (DH02)", 620, 8),
    ("Tủ lạnh 243 lít inverter (TL02)", 280, 24),
    ("Tủ lạnh 1 cửa 93 lít (TL01)", 230, 24),
    ("Máy giặt 10 kg inverter (MG02), 1 mẻ/ngày", 90, 1),
    ("Nồi cơm điện 1,8 lít (NB01), 2 lần/ngày", 120, 1),
    ("TV 55 inch QLED (TV04), 5 giờ/ngày", 180, 5),
]

# --------------------------------------------------------------------------------------------
# Chính sách
# --------------------------------------------------------------------------------------------

WARRANTY = [
    ("Điện thoại Novaphone, Kairo", "12 tháng", "Pin: 6 tháng"),
    ("Điện thoại, máy tính bảng Lumio", "18 tháng", "Pin: 12 tháng"),
    ("Máy tính bảng Novaphone, Kairo", "12 tháng", "Pin: 6 tháng"),
    ("Laptop Vexa, Kairo", "12 tháng", "Pin, sạc: 12 tháng"),
    ("Laptop Orbis", "24 tháng", "Pin: 12 tháng"),
    ("TV Vistara", "24 tháng", "Tấm nền: 36 tháng"),
    ("TV Lumio", "24 tháng", "Tấm nền OLED: 48 tháng"),
    ("Tủ lạnh Frostar", "24 tháng", "Máy nén: 10 năm"),
    ("Máy giặt Aquawash", "24 tháng", "Mô tơ: 10 năm"),
    ("Điều hòa Breezo", "24 tháng", "Máy nén: 5 năm; công lắp đặt: 12 tháng"),
    ("Nồi, bếp, đồ bếp Cucina", "12–24 tháng (xem bảng giá)", "Mâm từ bếp từ: 36 tháng"),
    ("Máy lọc không khí PureAir", "24 tháng", "Bộ lọc là vật tư tiêu hao, không bảo hành"),
    ("Âm thanh Sonix", "12 tháng", "Hộp sạc tai nghe: 6 tháng"),
    ("Phụ kiện", "0–60 tháng (xem danh sách phụ kiện)", "Ốp lưng, kính cường lực không bảo hành"),
]

SERVICE_COLS = ["Mã", "Tỉnh/Thành", "Quận/Huyện", "Địa chỉ", "Điện thoại", "Giờ làm việc", "Nhận sửa", "Sửa tại nhà"]
SERVICE_CENTERS = [
    ("BH01", "Hà Nội", "Cầu Giấy", "Số 118 đường Ánh Sao 1, phường Dịch Vọng", "024 0000 0101", "8:00–20:00 (cả Chủ nhật)", "Điện thoại, laptop, máy tính bảng, âm thanh", "Không"),
    ("BH02", "Hà Nội", "Hoàng Mai", "Số 45 đường Ánh Sao 2, phường Định Công", "024 0000 0102", "8:00–18:00 (nghỉ Chủ nhật)", "Gia dụng, TV, điều hòa", "Có"),
    ("BH03", "Hà Nội", "Long Biên", "Số 7 đường Ánh Sao 3, phường Bồ Đề", "024 0000 0103", "8:00–18:00 (nghỉ Chủ nhật)", "Mọi sản phẩm", "Có"),
    ("BH04", "TP. Hồ Chí Minh", "Quận 1", "Số 210 đường Ánh Sao 4, phường Bến Thành", "028 0000 0104", "8:00–21:00 (cả Chủ nhật)", "Điện thoại, laptop, máy tính bảng, âm thanh", "Không"),
    ("BH05", "TP. Hồ Chí Minh", "Tân Bình", "Số 88 đường Ánh Sao 5, phường 2", "028 0000 0105", "8:00–18:00 (nghỉ Chủ nhật)", "Gia dụng, TV, điều hòa", "Có"),
    ("BH06", "TP. Hồ Chí Minh", "Thủ Đức", "Số 15 đường Ánh Sao 6, phường Linh Trung", "028 0000 0106", "8:00–20:00 (cả Chủ nhật)", "Mọi sản phẩm", "Có"),
    ("BH07", "TP. Hồ Chí Minh", "Bình Tân", "Số 302 đường Ánh Sao 7, phường An Lạc", "028 0000 0107", "8:00–18:00 (nghỉ Chủ nhật)", "Mọi sản phẩm", "Có"),
    ("BH08", "Đà Nẵng", "Hải Châu", "Số 56 đường Ánh Sao 8, phường Thạch Thang", "0236 000 0108", "8:00–19:00 (cả Chủ nhật)", "Mọi sản phẩm", "Có"),
    ("BH09", "Hải Phòng", "Lê Chân", "Số 19 đường Ánh Sao 9, phường An Biên", "0225 000 0109", "8:00–18:00 (nghỉ Chủ nhật)", "Mọi sản phẩm", "Có"),
    ("BH10", "Cần Thơ", "Ninh Kiều", "Số 72 đường Ánh Sao 10, phường Tân An", "0292 000 0110", "8:00–18:00 (nghỉ Chủ nhật)", "Mọi sản phẩm", "Có"),
    ("BH11", "Khánh Hòa", "Nha Trang", "Số 33 đường Ánh Sao 11, phường Lộc Thọ", "0258 000 0111", "8:00–18:00 (nghỉ Chủ nhật)", "Điện thoại, laptop, TV", "Không"),
    ("BH12", "Thừa Thiên Huế", "TP. Huế", "Số 9 đường Ánh Sao 12, phường Vĩnh Ninh", "0234 000 0112", "8:00–17:30 (nghỉ Chủ nhật)", "Điện thoại, laptop", "Không"),
    ("BH13", "Nghệ An", "TP. Vinh", "Số 140 đường Ánh Sao 13, phường Hưng Bình", "0238 000 0113", "8:00–18:00 (nghỉ Chủ nhật)", "Mọi sản phẩm", "Có"),
    ("BH14", "Bình Dương", "Thủ Dầu Một", "Số 61 đường Ánh Sao 14, phường Phú Cường", "0274 000 0114", "8:00–18:00 (cả Chủ nhật)", "Gia dụng, TV, điều hòa", "Có"),
    ("BH15", "Đồng Nai", "Biên Hòa", "Số 27 đường Ánh Sao 15, phường Tân Mai", "0251 000 0115", "8:00–18:00 (nghỉ Chủ nhật)", "Mọi sản phẩm", "Có"),
    ("BH16", "Quảng Ninh", "Hạ Long", "Số 5 đường Ánh Sao 16, phường Bạch Đằng", "0203 000 0116", "8:00–17:30 (nghỉ Chủ nhật)", "Điện thoại, laptop, TV", "Không"),
    ("BH17", "Lâm Đồng", "Đà Lạt", "Số 12 đường Ánh Sao 17, phường 1", "0263 000 0117", "8:00–17:30 (nghỉ Chủ nhật)", "Điện thoại, laptop", "Không"),
    ("BH18", "Thanh Hóa", "TP. Thanh Hóa", "Số 98 đường Ánh Sao 18, phường Điện Biên", "0237 000 0118", "8:00–18:00 (nghỉ Chủ nhật)", "Mọi sản phẩm", "Có"),
    ("BH19", "Bắc Ninh", "TP. Bắc Ninh", "Số 41 đường Ánh Sao 19, phường Suối Hoa", "0222 000 0119", "8:00–18:00 (nghỉ Chủ nhật)", "Mọi sản phẩm", "Có"),
    ("BH20", "Kiên Giang", "Phú Quốc", "Số 3 đường Ánh Sao 20, phường Dương Đông", "0297 000 0120", "9:00–17:00 (nghỉ Chủ nhật và thứ Hai)", "Điện thoại, laptop", "Không"),
]  # fmt: skip

RETURN_RULES = [
    ("Điện thoại, máy tính bảng, laptop", "Lỗi do nhà sản xuất", "1–30 ngày", "Đổi máy mới cùng model, miễn phí. Hết hàng cùng model: đổi model khác (bù hoặc hoàn chênh lệch) hoặc trả máy hoàn 100% tiền"),
    ("Điện thoại, máy tính bảng, laptop", "Lỗi do nhà sản xuất", "31 ngày – hết hạn bảo hành", "Bảo hành sửa chữa miễn phí; không đổi máy mới"),
    ("Điện thoại, máy tính bảng, laptop", "Không lỗi, đổi ý, máy chưa kích hoạt, còn nguyên niêm phong", "1–7 ngày", "Trả máy, phí 10% giá trên hóa đơn"),
    ("Điện thoại, máy tính bảng, laptop", "Không lỗi, đổi ý, máy đã kích hoạt", "1–7 ngày", "Trả máy, phí 20% giá trên hóa đơn"),
    ("TV, âm thanh (trừ tai nghe nhét tai)", "Lỗi do nhà sản xuất", "1–30 ngày", "Đổi sản phẩm mới, miễn phí"),
    ("TV, âm thanh (trừ tai nghe nhét tai)", "Không lỗi, đổi ý", "1–7 ngày", "Trả hàng, phí 15%"),
    ("Tai nghe nhét tai", "Lỗi do nhà sản xuất", "1–30 ngày", "Đổi mới, miễn phí"),
    ("Tai nghe nhét tai", "Không lỗi, đổi ý", "Không áp dụng", "Không nhận đổi trả vì lý do vệ sinh"),
    ("Tủ lạnh, máy giặt, điều hòa, máy rửa bát", "Lỗi do nhà sản xuất", "1–15 ngày", "Kỹ thuật viên kiểm tra tại nhà; xác nhận lỗi thì đổi mới miễn phí, kể cả công lắp lại"),
    ("Tủ lạnh, máy giặt, điều hòa, máy rửa bát", "Không lỗi, đổi ý, chưa lắp đặt, còn nguyên thùng", "1–7 ngày", "Trả hàng, phí 15% và phí vận chuyển hai chiều"),
    ("Tủ lạnh, máy giặt, điều hòa, máy rửa bát", "Không lỗi, đổi ý, đã lắp đặt", "Không áp dụng", "Không nhận trả hàng"),
    ("Đồ gia dụng nhỏ (nồi, bếp, máy xay, máy lọc không khí…)", "Lỗi do nhà sản xuất", "1–30 ngày", "Đổi mới, miễn phí"),
    ("Đồ gia dụng nhỏ (nồi, bếp, máy xay, máy lọc không khí…)", "Không lỗi, đổi ý", "1–7 ngày", "Trả hàng, phí 10%"),
    ("Phụ kiện", "Lỗi do nhà sản xuất", "Trong thời hạn bảo hành", "1 đổi 1, miễn phí"),
    ("Phụ kiện", "Không lỗi, đổi ý, còn nguyên hộp", "1–7 ngày", "Trả hàng, hoàn 100% tiền"),
]

MEMBERSHIP = [
    ("Thành viên", "Tạo tài khoản là có", "1 điểm / 10.000 đ", "Không"),
    ("Bạc", "Tổng mua từ 15.000.000 đ trong 12 tháng", "1,5 điểm / 10.000 đ", "Giảm 2% phụ kiện"),
    ("Vàng", "Tổng mua từ 50.000.000 đ trong 12 tháng", "2 điểm / 10.000 đ", "Giảm 5% phụ kiện, ưu tiên sửa chữa"),
    ("Kim cương", "Tổng mua từ 150.000.000 đ trong 12 tháng", "3 điểm / 10.000 đ", "Giảm 8% phụ kiện, 1 lần vệ sinh điều hòa miễn phí mỗi năm, đổi máy mới khi lỗi trong 60 ngày (thay vì 30)"),
]

# --------------------------------------------------------------------------------------------
# Hàm ghi file
# --------------------------------------------------------------------------------------------


def write_xlsx(path: Path, sheets: list[tuple[str, list[str], list[tuple]]], money_cols: set[str]):
    """Ghi file Excel: mỗi sheet một bảng, dòng tiêu đề in đậm, cột tiền có dấu chấm ngăn cách."""
    wb = Workbook()
    wb.remove(wb.active)
    for title, cols, rows in sheets:
        ws = wb.create_sheet(title)
        ws.append(cols)
        for row in rows:
            ws.append(list(row))
        for cell in ws[1]:
            cell.font = Font(bold=True)
            cell.fill = PatternFill("solid", fgColor="E8EEF7")
            cell.alignment = Alignment(wrap_text=True, vertical="top")
        for i, col in enumerate(cols, start=1):
            letter = get_column_letter(i)
            width = max(len(str(col)), *(len(str(r[i - 1])) for r in rows))
            ws.column_dimensions[letter].width = min(max(10, width + 2), 60)
            if col in money_cols:
                for cell in ws[letter][1:]:
                    cell.number_format = "#,##0"
        ws.freeze_panes = "A2"
    wb.properties.title = path.stem
    wb.properties.creator = SHOP
    wb.save(path)


def docx_table(doc: Document, cols: list[str], rows: list[tuple]):
    """Thêm một bảng có dòng tiêu đề in đậm vào file Word."""
    table = doc.add_table(rows=1, cols=len(cols))
    table.style = "Table Grid"
    for cell, text in zip(table.rows[0].cells, cols, strict=True):
        cell.text = ""
        cell.paragraphs[0].add_run(str(text)).bold = True
    for row in rows:
        for cell, value in zip(table.add_row().cells, row, strict=True):
            cell.text = str(value)
    doc.add_paragraph()


def new_docx(title: str) -> Document:
    """Tạo file Word có tiêu đề, dòng ghi chú giả lập; chữ Arial để hiện đúng dấu."""
    doc = Document()
    style = doc.styles["Normal"]
    style.font.name = "Arial"
    style.font.size = Pt(11)
    doc.core_properties.title = title
    doc.core_properties.author = SHOP
    doc.add_heading(title, level=0)
    doc.add_paragraph(f"{SHOP} · Hotline {HOTLINE}").runs[0].italic = True
    doc.add_paragraph(NOTE).runs[0].italic = True
    return doc


def bullets(doc: Document, items: list[str]):
    for item in items:
        doc.add_paragraph(item, style="List Bullet")


def register_fonts():
    """PDF cần font có đủ dấu tiếng Việt; reportlab mặc định (Helvetica) không có."""
    fonts = Path("C:/Windows/Fonts")
    pdfmetrics.registerFont(TTFont("Arial", str(fonts / "arial.ttf")))
    pdfmetrics.registerFont(TTFont("Arial-Bold", str(fonts / "arialbd.ttf")))
    pdfmetrics.registerFontFamily("Arial", normal="Arial", bold="Arial-Bold")


STYLES = {
    "title": ParagraphStyle("title", fontName="Arial-Bold", fontSize=18, leading=22, spaceAfter=6),
    "h2": ParagraphStyle("h2", fontName="Arial-Bold", fontSize=13, leading=17, spaceBefore=10, spaceAfter=4),
    "body": ParagraphStyle("body", fontName="Arial", fontSize=10, leading=14, spaceAfter=4),
    "note": ParagraphStyle("note", fontName="Arial", fontSize=9, leading=12, textColor=colors.grey),
    "cell": ParagraphStyle("cell", fontName="Arial", fontSize=8.5, leading=11),
    "head": ParagraphStyle("head", fontName="Arial-Bold", fontSize=8.5, leading=11),
}


def pdf_table(cols: list[str], rows: list[tuple], widths: list[float]) -> Table:
    """Bảng PDF tự xuống dòng trong ô; dòng tiêu đề lặp lại khi sang trang."""
    data = [[Paragraph(str(c), STYLES["head"]) for c in cols]]
    data += [[Paragraph(str(v), STYLES["cell"]) for v in row] for row in rows]
    table = Table(data, colWidths=widths, repeatRows=1)
    table.setStyle(
        TableStyle([
            ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#9AA5B1")),
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E8EEF7")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ])
    )  # fmt: skip
    return table


def write_pdf(path: Path, title: str, story: list, pagesize=A4):
    head = [
        Paragraph(title, STYLES["title"]),
        Paragraph(f"{SHOP} · Hotline {HOTLINE}", STYLES["note"]),
        Paragraph(NOTE, STYLES["note"]),
        Spacer(1, 8),
    ]
    doc = SimpleDocTemplate(
        str(path), pagesize=pagesize, title=title, author=SHOP,
        leftMargin=1.5 * cm, rightMargin=1.5 * cm, topMargin=1.5 * cm, bottomMargin=1.5 * cm,
    )  # fmt: skip
    doc.build(head + story)


def p(text: str) -> Paragraph:
    return Paragraph(text, STYLES["body"])


def h2(text: str) -> Paragraph:
    return Paragraph(text, STYLES["h2"])


def money_rows(rows: list[tuple], cols: list[str]) -> list[tuple]:
    """Đổi cột tiền sang chữ '24.990.000 đ' cho Word/PDF (Excel giữ số để lọc, sắp xếp)."""
    idx = [i for i, c in enumerate(cols) if c.startswith("Giá")]
    return [tuple(vnd(v) if i in idx else v for i, v in enumerate(r)) for r in rows]


# --------------------------------------------------------------------------------------------
# Kho 1: Sản phẩm điện tử
# --------------------------------------------------------------------------------------------


def build_electronics(out: Path):
    money = {"Giá niêm yết", "Giá khuyến mãi", "Giá"}
    write_xlsx(
        out / "bang-gia-dien-thoai-may-tinh-bang.xlsx",
        [("Điện thoại", PHONE_COLS, PHONES), ("Máy tính bảng", TABLET_COLS, TABLETS)],
        money,
    )
    write_xlsx(out / "bang-gia-laptop.xlsx", [("Laptop", LAPTOP_COLS, LAPTOPS)], money)

    with (out / "danh-sach-phu-kien.csv").open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(ACCESSORY_COLS[:4] + ["Giá (đồng)", "Bảo hành (tháng)"])
        writer.writerows(ACCESSORIES)

    register_fonts()
    story = [
        h2("1. Bảng thông số và giá TV"),
        p("Giá đã gồm VAT. TV từ 55 inch trở lên được giao, lắp đặt tận nhà miễn phí trong bán kính "
          "20 km (chưa gồm giá treo); TV dưới 55 inch giao miễn phí, khách tự lắp hoặc trả công lắp 200.000 đ."),
        pdf_table(TV_COLS, money_rows(TVS, TV_COLS), [1.2*cm, 3.4*cm, 1.7*cm, 1.6*cm, 1.6*cm, 2.2*cm, 1.6*cm, 1.9*cm, 1.5*cm, 2.4*cm, 2.4*cm]),
        h2("2. Chọn TV theo khoảng cách ngồi xem"),
        p("Với TV 4K, khoảng cách ngồi xem phù hợp xấp xỉ 1–1,5 lần đường chéo màn hình: 43 inch ngồi cách "
          "khoảng 1,1–1,6 m; 55 inch khoảng 1,4–2,1 m; 65 inch khoảng 1,7–2,5 m; 75 inch khoảng 1,9–2,9 m. "
          "TV Full HD nên ngồi xa hơn khoảng 1,5–2,5 lần đường chéo."),
        p("Tấm nền OLED cho màu đen sâu, góc nhìn rộng, hợp phòng tối và xem phim; QLED sáng hơn, hợp phòng "
          "khách nhiều ánh nắng; LED thường là lựa chọn tiết kiệm. Chơi game trên máy chơi game đời mới nên chọn "
          "tần số quét từ 120 Hz trở lên (TV04–TV10, TV12)."),
        p("Lumio Frame 55LS có màn nhám chống lóa và chế độ Tranh nghệ thuật: khi tắt, màn hình hiện tranh như "
          "khung ảnh treo tường. TV Lumio OLED được bảo hành tấm nền 48 tháng, TV Vistara 36 tháng."),
        h2("3. Âm thanh: tai nghe, loa"),
        pdf_table(AUDIO_COLS, money_rows(AUDIO, AUDIO_COLS), [1.2*cm, 3.0*cm, 3.6*cm, 1.8*cm, 1.4*cm, 1.6*cm, 4.4*cm, 2.4*cm, 2.4*cm]),
        p("Loa thanh Sonix Bar 900 hỗ trợ Dolby Atmos, có loa trầm không dây và 2 loa sau; khuyên dùng với TV "
          "từ 55 inch, phòng 20–40 m². Sonix Bar 500 hợp phòng ngủ hoặc phòng khách dưới 20 m². "
          "Cả hai nối TV qua cổng HDMI eARC để điều khiển âm lượng bằng điều khiển TV."),
        p("Pin ghi trong bảng là thời gian nghe nhạc khi tắt chống ồn. Bật chống ồn, thời gian giảm khoảng 25%. "
          "Tai nghe nhét tai kèm hộp sạc: Sonix Buds Pro 3 tổng 30 giờ, Sonix Buds 3 tổng 24 giờ, "
          "Lumio Buds 2 Pro tổng 29 giờ."),
    ]
    write_pdf(out / "thong-so-tivi-am-thanh.pdf", "Thông số và giá TV, thiết bị âm thanh", story, landscape(A4))

    doc = new_docx("Hướng dẫn chọn mua laptop")
    doc.add_heading("1. Xác định nhu cầu trước", level=1)
    bullets(doc, [
        "Học sinh, học trực tuyến: ưu tiên nhẹ, pin lâu, giá dưới 13 triệu (LT05 Orbis Book 15, LT09 Kairo Slim 14, LT15 Kairo Chromebook 11 cho trẻ nhỏ).",
        "Sinh viên, văn phòng: RAM 16 GB, SSD 512 GB, màn Full HD trở lên (LT04 Orbis Book 14, LT10 Kairo Slim 15, LT18 Orbis Book 15 Student).",
        "Di chuyển nhiều: dưới 1,4 kg, pin trên 12 giờ (LT01 Vexa Air 13 nặng 1,24 kg pin 18 giờ, LT16 Orbis Book 14 Pro nặng 1,28 kg pin 14 giờ).",
        "Đồ họa, dựng video: màn hình chuẩn màu, RAM từ 32 GB (LT03 Vexa Pro 16, LT14 Orbis ProArt 16).",
        "Chơi game: card rời RTX, màn hình từ 144 Hz (LT11 Kairo Nitro 5 là lựa chọn rẻ nhất có card rời; LT07, LT08, LT17 cho game nặng).",
    ])
    doc.add_heading("2. Các thông số cần hiểu", level=1)
    bullets(doc, [
        "RAM: 8 GB đủ cho học tập, văn phòng nhẹ; 16 GB cho đa nhiệm và lập trình; 32 GB trở lên cho dựng video 4K, 3D.",
        "SSD: tối thiểu 512 GB nếu lưu nhiều ảnh, video. Laptop Vexa không nâng cấp được RAM và SSD sau khi mua; Orbis và Kairo (trừ LT15) nâng cấp được SSD.",
        "Màn hình: độ phân giải 2K trở lên cho chữ sắc nét; tấm nền OLED màu đẹp nhưng nên bật chế độ tối để hạn chế lưu ảnh.",
        "Pin: thời gian trong bảng giá đo khi duyệt web, độ sáng 50%. Chơi game hay dựng video thực tế chỉ còn khoảng 1/3.",
        "Card đồ họa: card tích hợp đủ cho văn phòng, chỉnh ảnh nhẹ; game 3D và dựng phim cần card rời.",
    ])
    doc.add_heading("3. Gợi ý theo ngân sách (giá khuyến mãi)", level=1)
    budget = [
        ("Dưới 12 triệu", "LT15 Kairo Chromebook 11 (5,49 triệu), LT05 Orbis Book 15 (10,49 triệu), LT18 Orbis Book 15 Student (11,49 triệu)"),
        ("12–20 triệu", "LT09 Kairo Slim 14, LT10 Kairo Slim 15, LT04 Orbis Book 14, LT12 Kairo Flex 14"),
        ("20–35 triệu", "LT11 Kairo Nitro 5, LT06 Orbis Book 16 OLED, LT01 Vexa Air 13, LT13 Vexa Air 15, LT16 Orbis Book 14 Pro"),
        ("Trên 35 triệu", "LT07 Orbis Strix G16, LT17 Kairo Nitro 16, LT02 Vexa Pro 14, LT14 Orbis ProArt 16, LT03 Vexa Pro 16, LT08 Orbis Strix G18"),
    ]
    docx_table(doc, ["Ngân sách", "Gợi ý"], budget)
    doc.add_heading("4. Quà tặng và dịch vụ khi mua laptop", level=1)
    bullets(doc, [
        "Tặng balo hoặc túi chống sốc (PK17 hoặc PK18) cho mọi laptop từ 10 triệu.",
        "Cài đặt phần mềm, chuyển dữ liệu từ máy cũ miễn phí tại cửa hàng (tối đa 200 GB).",
        "Học sinh, sinh viên xuất trình thẻ còn hạn được giảm thêm 500.000 đ cho laptop từ 10 triệu (không áp dụng cùng trả góp 0%).",
        "Thu cũ đổi mới: định giá laptop cũ tại cửa hàng, trợ giá thêm 1.000.000 đ khi lên đời laptop từ 20 triệu.",
    ])
    doc.save(out / "huong-dan-chon-mua-laptop.docx")


# --------------------------------------------------------------------------------------------
# Kho 2: Sản phẩm gia dụng
# --------------------------------------------------------------------------------------------


def build_home(out: Path):
    write_xlsx(
        out / "bang-gia-gia-dung.xlsx",
        [
            ("Tủ lạnh", FRIDGE_COLS, FRIDGES),
            ("Máy giặt, máy sấy", WASHER_COLS, WASHERS),
            ("Điều hòa", AIRCON_COLS, AIRCONS),
            ("Nhà bếp", KITCHEN_COLS, KITCHEN),
        ],
        {"Giá niêm yết", "Giá khuyến mãi"},
    )

    register_fonts()
    spec_cols = ["Model", "Diện tích phòng", "CADR (m³/giờ)", "Bộ lọc", "Độ ồn thấp nhất (dB)", "Công suất (W)", "Giá"]
    specs = [(m, a, c, f, n, w, vnd(g)) for m, a, c, f, n, w, g in PURIFIERS]
    story = [
        h2("1. Thông số các model"),
        pdf_table(spec_cols, specs, [2.6*cm, 2.2*cm, 2.0*cm, 4.4*cm, 2.2*cm, 1.8*cm, 2.4*cm]),
        p("CADR (lượng không khí sạch máy tạo ra mỗi giờ) càng cao thì làm sạch phòng càng nhanh. "
          "Tất cả model có cảm biến bụi PM2.5, chế độ Tự động, chế độ Ngủ, khóa trẻ em, hẹn giờ 1–12 giờ "
          "và điều khiển qua ứng dụng Ánh Sao Home."),
        h2("2. Lắp đặt và sử dụng"),
        p("Đặt máy cách tường và đồ vật ít nhất 30 cm, không đặt gần bếp, nơi ẩm ướt hoặc dưới nắng trực tiếp. "
          "Lần đầu dùng, tháo túi ni lông bọc bộ lọc rồi mới bật máy. Đóng cửa phòng khi chạy để lọc hiệu quả."),
        p("Khóa trẻ em: giữ đồng thời nút Hẹn giờ và nút Tốc độ trong 3 giây; làm lại để mở khóa. "
          "Chế độ Ngủ tắt đèn màn hình và chạy ở tốc độ thấp nhất."),
        h2("3. Vệ sinh, thay bộ lọc"),
        p("Hút bụi lưới lọc thô mỗi 2 tuần. Bộ lọc HEPA và than hoạt tính không giặt được; thay sau khoảng "
          "4.300 giờ chạy (khoảng 6 tháng nếu chạy 24 giờ mỗi ngày, 12 tháng nếu chạy 12 giờ mỗi ngày). "
          "Giá bộ lọc thay thế: A300 690.000 đ, A500 890.000 đ, A700 1.290.000 đ."),
        p("Ngăn tạo ẩm của A700: thay nước mỗi ngày, rửa ngăn chứa mỗi tuần, thay tấm tạo ẩm mỗi 6 tháng (390.000 đ)."),
        h2("4. Mã lỗi và cách xử lý"),
        pdf_table(["Mã lỗi", "Ý nghĩa", "Cách xử lý"], PURIFIER_ERRORS, [1.6*cm, 6.0*cm, 10.0*cm]),
        h2("5. An toàn"),
        p("Không dùng máy trong phòng tắm. Không xịt nước, nước hoa hay thuốc diệt côn trùng vào máy. "
          "Rút phích cắm khi vệ sinh hoặc không dùng trong thời gian dài. Máy lọc không khí không thay thế được "
          "việc thông gió khi dùng bếp than, bếp gas."),
    ]
    write_pdf(out / "huong-dan-su-dung-may-loc-khong-khi.pdf", "Hướng dẫn sử dụng máy lọc không khí PureAir", story)

    doc = new_docx("Cẩm nang tiết kiệm điện cho gia đình")
    doc.add_paragraph(
        f"Tiền điện trong cẩm nang tính theo giá giả định {vnd(ELECTRICITY_PRICE)}/kWh để dễ so sánh; "
        "giá thật theo biểu giá bậc thang của bên bán điện ở địa phương."
    )
    doc.add_heading("1. Điện năng tiêu thụ ước tính", level=1)
    rows = [
        (name, kwh, hours, vnd(kwh * ELECTRICITY_PRICE)) for name, kwh, hours in POWER_TABLE
    ]
    docx_table(doc, ["Thiết bị", "kWh/năm", "Giờ dùng mỗi ngày (giả định)", "Tiền điện/năm (ước tính)"], rows)
    saving = (900 - 620) * ELECTRICITY_PRICE
    doc.add_paragraph(
        f"Ví dụ: điều hòa 1 HP inverter (DH02) dùng 620 kWh/năm, máy thường (DH01) dùng 900 kWh/năm. "
        f"Chênh 280 kWh, tức tiết kiệm khoảng {vnd(saving)} mỗi năm; giá mua DH02 cao hơn DH01 "
        f"{vnd(7_290_000 - 5_890_000)} (giá khuyến mãi), nên sau khoảng 1 năm 8 tháng là hoàn vốn."
    )
    doc.add_heading("2. Điều hòa", level=1)
    bullets(doc, [
        "Đặt 26–27 °C, kết hợp quạt; mỗi độ hạ thấp hơn tốn thêm khoảng 3–5% điện.",
        "Vệ sinh lưới lọc mỗi tháng, bảo dưỡng toàn bộ 6 tháng một lần; lưới lọc bẩn làm tốn thêm tới 15% điện.",
        "Chọn công suất đúng diện tích: 1 HP cho phòng dưới 15 m², 1,5 HP cho 15–20 m², 2 HP cho 20–30 m². Phòng tầng mái, nhiều kính nên chọn cao hơn một bậc.",
        "Máy inverter tiết kiệm nhất khi chạy liên tục nhiều giờ; không bật tắt liên tục.",
    ])
    doc.add_heading("3. Tủ lạnh", level=1)
    bullets(doc, [
        "Đặt cách tường ít nhất 10 cm, tránh nắng và bếp.",
        "Ngăn mát 3–5 °C, ngăn đá −18 °C là đủ. Để nguội thức ăn trước khi cho vào tủ.",
        "Không chất quá 3/4 dung tích để khí lạnh lưu thông. Chọn dung tích theo số người: khoảng 70–100 lít mỗi người.",
    ])
    doc.add_heading("4. Máy giặt và thiết bị khác", level=1)
    bullets(doc, [
        "Giặt đủ tải, dùng nước lạnh với quần áo thường; nước nóng 60 °C tốn gấp khoảng 3 lần điện.",
        "Máy sấy bơm nhiệt (MG10) tiết kiệm khoảng 50% điện so với máy sấy thông hơi.",
        "Rút phích các thiết bị không dùng: TV, đầu thu, sạc để chế độ chờ vẫn tốn 1–5 W mỗi thiết bị.",
        "Bếp từ hiệu suất khoảng 85–90%, cao hơn bếp gas (khoảng 40–55%) và bếp hồng ngoại (khoảng 60–70%).",
    ])
    doc.save(out / "cam-nang-tiet-kiem-dien.docx")

    doc = new_docx("Dịch vụ lắp đặt điều hòa và bảng phí")
    doc.add_heading("1. Quy trình", level=1)
    bullets(doc, [
        "Đặt lịch qua hotline hoặc tại cửa hàng; kỹ thuật viên gọi xác nhận trong 2 giờ làm việc.",
        "Lắp đặt trong 24 giờ sau khi giao hàng ở nội thành Hà Nội, TP. Hồ Chí Minh, Đà Nẵng; tỉnh khác trong 48 giờ.",
        "Khung giờ lắp: 8:00–18:00 mọi ngày, kể cả Chủ nhật; ngày lễ, Tết phụ phí 100.000 đ/máy.",
        "Khảo sát miễn phí trước khi lắp: kiểm tra vị trí cục nóng, đường ống, nguồn điện (cần dây riêng 2,5 mm² cho máy từ 2 HP).",
        "Sau khi lắp: chạy thử 15 phút, đo áp suất gas, hướng dẫn sử dụng, khách ký biên bản nghiệm thu.",
    ])
    doc.add_heading("2. Bảng phí", level=1)
    docx_table(doc, ["Hạng mục", "Mua máy tại Ánh Sao", "Máy mua nơi khác"], INSTALL_FEES)
    doc.add_paragraph(
        "Ví dụ: mua điều hòa Breezo Inverter 12 (1,5 HP), cần 5 mét ống đồng và giá đỡ cục nóng: công lắp "
        "miễn phí, ống đồng tính 2 mét × 180.000 đ = 360.000 đ, giá đỡ 150.000 đ; tổng 510.000 đ."
    )
    doc.add_heading("3. Bảo hành lắp đặt", level=1)
    bullets(doc, [
        "Bảo hành công lắp đặt 12 tháng: rò rỉ gas, chảy nước dàn lạnh do lắp đặt được xử lý miễn phí.",
        "Vật tư (ống đồng, bảo ôn, dây điện) do cửa hàng cung cấp bảo hành 12 tháng.",
        "Khách tự di dời máy hoặc thuê bên khác can thiệp thì mất bảo hành lắp đặt (vẫn còn bảo hành máy của hãng).",
    ])
    doc.add_heading("4. Lắp đặt các sản phẩm khác", level=1)
    bullets(doc, [
        "Máy giặt, tủ lạnh: lắp đặt và hướng dẫn miễn phí; vòi cấp nước, ống xả thêm nếu cần: 80.000 đ/bộ.",
        "Máy rửa bát (NB12): công lắp 300.000 đ, gồm đấu nối cấp và xả nước; không đục tủ bếp.",
        "Máy hút mùi (NB11): công lắp 250.000 đ; ống thoát khói dài hơn 1,5 mét tính 60.000 đ/mét.",
        "Bếp từ âm (NB04): công lắp 150.000 đ; cắt mặt đá bếp 300.000 đ (khách tự chịu rủi ro nứt với đá tự nhiên).",
    ])
    doc.save(out / "dich-vu-lap-dat-dieu-hoa.docx")


# --------------------------------------------------------------------------------------------
# Kho 3: Chính sách đổi trả
# --------------------------------------------------------------------------------------------


def build_policies(out: Path):
    doc = new_docx("Chính sách đổi trả")
    doc.add_paragraph("Áp dụng cho mọi sản phẩm mua tại cửa hàng và trên website từ ngày 01/12/2026.")
    doc.add_heading("1. Bảng tóm tắt theo nhóm sản phẩm", level=1)
    docx_table(doc, ["Nhóm sản phẩm", "Trường hợp", "Thời gian (tính từ ngày nhận hàng)", "Cách xử lý"], RETURN_RULES)
    doc.add_heading("2. Điều kiện đổi trả", level=1)
    bullets(doc, [
        "Có hóa đơn hoặc tra được đơn hàng bằng số điện thoại mua hàng.",
        "Sản phẩm còn đủ hộp, phụ kiện, quà tặng kèm. Thiếu hộp: trừ thêm 5% giá trị. Thiếu phụ kiện hoặc quà tặng: trừ theo giá niêm yết của món đó.",
        "Không trầy xước, móp méo, vào nước, tem bảo hành còn nguyên. Sản phẩm có lỗi do người dùng thì không áp dụng đổi trả, chỉ sửa chữa có tính phí.",
        "Điện thoại, máy tính bảng, laptop phải đăng xuất mọi tài khoản (tài khoản hãng, tài khoản Google) và tắt khóa tìm thiết bị trước khi trả.",
        "Sản phẩm mua trả góp: thủ tục đổi trả cần thêm xác nhận của công ty tài chính; tiền hoàn trả về công ty tài chính.",
    ])
    doc.add_heading("3. Hàng khuyến mãi, xả kho, trưng bày", level=1)
    bullets(doc, [
        "Hàng khuyến mãi: phí đổi trả tính trên giá thực tế khách đã trả, không phải giá niêm yết.",
        "Hàng xả kho (có chữ 'xả kho' trong tên, ví dụ DT17 Novaphone X14): chỉ đổi trả khi lỗi do nhà sản xuất trong 7 ngày; không nhận đổi ý.",
        "Hàng trưng bày giảm giá: bảo hành theo hãng, không áp dụng đổi máy mới; lỗi trong 7 ngày được trả máy hoàn 100% tiền.",
    ])
    doc.add_heading("4. Hoàn tiền", level=1)
    docx_table(doc, ["Hình thức thanh toán ban đầu", "Thời gian nhận lại tiền"], [
        ("Tiền mặt", "Ngay tại cửa hàng"),
        ("Chuyển khoản, ví điện tử", "Trong 3 ngày làm việc"),
        ("Thẻ ATM nội địa", "5–7 ngày làm việc"),
        ("Thẻ tín dụng, thẻ quốc tế", "7–15 ngày làm việc (tùy ngân hàng)"),
        ("Trả góp qua công ty tài chính", "Tất toán khoản vay; phần khách đã trả trước hoàn theo hình thức đã trả"),
    ])
    doc.add_heading("5. Đổi sang sản phẩm khác", level=1)
    doc.add_paragraph(
        "Khi đổi ý trong 7 ngày nhưng muốn lấy sản phẩm khác (không trả tiền), phí giảm còn một nửa: "
        "điện thoại, máy tính bảng, laptop chưa kích hoạt 5%, đã kích hoạt 10%; TV, âm thanh, gia dụng 7,5%. "
        "Sản phẩm mới đắt hơn thì khách bù chênh lệch; rẻ hơn thì cửa hàng hoàn chênh lệch."
    )
    doc.add_heading("6. Đơn mua online", level=1)
    bullets(doc, [
        "Kiểm tra hàng khi nhận: được mở hộp xem ngoại hình, không được kích hoạt máy trước khi thanh toán.",
        "Từ chối nhận hàng lỗi ngoại hình (móp, vỡ) ngay lúc giao: không mất phí.",
        "Gửi trả hàng đổi ý qua đường bưu điện: khách chịu phí gửi; lỗi do nhà sản xuất: cửa hàng chịu.",
    ])
    doc.save(out / "chinh-sach-doi-tra.docx")

    register_fonts()
    story = [
        h2("1. Thời hạn bảo hành"),
        p("Thời hạn tính từ ngày mua trên hóa đơn. Bảo hành được thực hiện tại mọi trung tâm bảo hành Ánh Sao "
          "(xem file danh sách trung tâm) hoặc trung tâm của hãng."),
        pdf_table(["Nhóm sản phẩm", "Bảo hành chung", "Ghi chú, linh kiện riêng"], WARRANTY, [6.0*cm, 4.6*cm, 7.0*cm]),
        h2("2. Không được bảo hành"),
        p("Rơi vỡ, móp méo, cong vênh; vào nước hoặc ẩm (kể cả máy có chuẩn kháng nước IP67, IP68: chuẩn kháng "
          "nước chỉ là khả năng chịu đựng, không phải cam kết bảo hành); cháy nổ do sét đánh, nguồn điện không ổn "
          "định; tự ý tháo, sửa hoặc sửa ở nơi khác; tem bảo hành rách, số máy (IMEI, số seri) không khớp; "
          "côn trùng, chuột vào máy; hao mòn tự nhiên như trầy vỏ, phai màu."),
        h2("3. Thời gian sửa chữa"),
        p("Sửa chữa tối đa 15 ngày làm việc. Quá 15 ngày, khách được chọn: đổi sản phẩm mới tương đương, "
          "hoặc nhận lại tiền theo giá trị còn lại (giảm 2% mỗi tháng đã dùng, tối đa 40%). "
          "Trong thời gian sửa điện thoại trên 3 ngày, khách được mượn máy dùng tạm (đặt cọc 500.000 đ, "
          "hoàn lại khi trả máy)."),
        h2("4. Bảo hành tại nhà"),
        p("Áp dụng cho TV từ 55 inch, tủ lạnh, máy giặt, điều hòa, máy rửa bát trong bán kính 30 km tính từ "
          "trung tâm bảo hành có dịch vụ sửa tại nhà. Kỹ thuật viên đến trong 24–48 giờ sau khi đặt lịch. "
          "Ngoài 30 km: phụ phí 5.000 đ/km cho phần vượt."),
        h2("5. Gói bảo hành mở rộng"),
        pdf_table(["Gói", "Thêm thời gian", "Phí", "Điều kiện mua"], [
            ("Mở rộng 1 năm", "+12 tháng sau bảo hành hãng", "5% giá sản phẩm", "Trong 30 ngày kể từ ngày mua"),
            ("Mở rộng 2 năm", "+24 tháng sau bảo hành hãng", "8% giá sản phẩm", "Trong 30 ngày kể từ ngày mua"),
            ("Rơi vỡ, vào nước (chỉ điện thoại, máy tính bảng)", "12 tháng, sửa tối đa 1 lần", "10% giá sản phẩm, tối thiểu 500.000 đ", "Mua cùng lúc với máy; khách trả 20% chi phí sửa"),
        ], [5.0*cm, 4.4*cm, 4.0*cm, 4.2*cm]),
        p("Ví dụ: gói mở rộng 2 năm cho laptop LT07 Orbis Strix G16 giá khuyến mãi 36.990.000 đ có phí "
          f"{vnd(36_990_000 * 8 // 100)}; tổng thời gian bảo hành thành 24 + 24 = 48 tháng."),
        h2("6. Thủ tục"),
        p("Mang sản phẩm và hóa đơn (hoặc số điện thoại mua hàng) tới trung tâm bảo hành. Sao lưu dữ liệu trước "
          "khi gửi: cửa hàng không chịu trách nhiệm dữ liệu mất khi sửa chữa. Tra cứu tình trạng sửa chữa "
          "bằng số phiếu nhận máy qua hotline hoặc ứng dụng Ánh Sao Home."),
    ]
    write_pdf(out / "chinh-sach-bao-hanh.pdf", "Chính sách bảo hành", story)

    write_xlsx(out / "danh-sach-trung-tam-bao-hanh.xlsx", [("Trung tâm bảo hành", SERVICE_COLS, SERVICE_CENTERS)], set())

    doc = new_docx("Trả góp, giao hàng và thành viên")
    doc.add_heading("1. Trả góp 0% qua thẻ tín dụng", level=1)
    bullets(doc, [
        "Đơn hàng từ 3.000.000 đ, thẻ tín dụng của 25 ngân hàng liên kết (danh sách tại quầy).",
        "Kỳ hạn 6 tháng: phí chuyển đổi 0%. Kỳ hạn 9 hoặc 12 tháng: phí chuyển đổi 1,5% giá trị đơn, trả một lần cùng kỳ đầu.",
        "Không cần trả trước, không cần giấy tờ; hạn mức thẻ còn lại phải lớn hơn giá trị đơn.",
        "Không áp dụng cùng ưu đãi giảm thêm cho học sinh, sinh viên.",
    ])
    doc.add_heading("2. Trả góp qua công ty tài chính", level=1)
    bullets(doc, [
        "Đơn hàng từ 3.000.000 đ; người mua từ 20 đến 60 tuổi, có Căn cước công dân gắn chip.",
        "Trả trước tối thiểu 20%; kỳ hạn 6, 9, 12, 18 hoặc 24 tháng.",
        "Lãi suất 0% cho kỳ hạn 6 tháng khi trả trước từ 40% (áp dụng điện thoại và laptop từ 10 triệu); trường hợp khác lãi 1,9%/tháng trên dư nợ ban đầu.",
        "Duyệt hồ sơ khoảng 15–30 phút tại cửa hàng; trả góp không áp dụng cho hàng xả kho.",
    ])
    doc.add_heading("3. Giao hàng", level=1)
    docx_table(doc, ["Trường hợp", "Phí giao"], [
        ("Trong 20 km, đơn từ 500.000 đ", "Miễn phí"),
        ("Trong 20 km, đơn dưới 500.000 đ", "30.000 đ"),
        ("Từ 20 km tới 50 km", "Như trong 20 km, cộng 5.000 đ cho mỗi km vượt quá 20 km"),
        ("Trên 50 km", "Gửi qua đơn vị vận chuyển, phí theo bảng giá của đơn vị đó"),
        ("Giao nhanh 2 giờ (nội thành, hàng dưới 20 kg, đặt trước 18:00)", "50.000 đ"),
    ])
    doc.add_paragraph(
        "Ví dụ: đơn tủ lạnh 7.690.000 đ giao tới nhà cách cửa hàng 35 km: vượt 15 km × 5.000 đ = 75.000 đ. "
        "Khung giờ giao 8:00–21:00 mỗi ngày. Hàng lớn (TV từ 55 inch, tủ lạnh, máy giặt, điều hòa) giao bằng "
        "xe tải nhỏ kèm hai nhân viên, miễn phí mang lên tầng 5 nếu không có thang máy; từ tầng 6 trở lên "
        "phụ phí 20.000 đ/tầng."
    )
    doc.add_heading("4. Chương trình thành viên", level=1)
    docx_table(doc, ["Hạng", "Điều kiện", "Tích điểm", "Ưu đãi"], MEMBERSHIP)
    bullets(doc, [
        "1 điểm = 1.000 đ khi thanh toán lần sau; dùng điểm tối đa 50% giá trị đơn.",
        "Điểm có hạn 12 tháng kể từ ngày tích. Hạng được xét lại mỗi 12 tháng.",
        "Sinh nhật: tặng phiếu giảm giá 200.000 đ cho đơn từ 1.000.000 đ, dùng trong tháng sinh nhật.",
    ])
    doc.save(out / "tra-gop-giao-hang-thanh-vien.docx")


# --------------------------------------------------------------------------------------------
# Câu hỏi thử
# --------------------------------------------------------------------------------------------


def build_questions(path: Path):
    """Câu hỏi kèm đáp án, sinh từ cùng dữ liệu ở trên nên đáp án luôn khớp tài liệu."""
    best_battery = max(PHONES, key=lambda r: r[7])
    lightest = min(LAPTOPS, key=lambda r: r[8])
    cheapest_gpu = min((r for r in LAPTOPS if "RTX" in r[7]), key=lambda r: r[12])
    biggest_fridge = max(FRIDGES, key=lambda r: r[3])
    da_nang = next(r for r in SERVICE_CENTERS if r[1] == "Đà Nẵng")
    phu_quoc = next(r for r in SERVICE_CENTERS if r[2] == "Phú Quốc")
    s24 = next(r for r in PHONES if r[1] == "Lumio S24")
    x15p = next(r for r in PHONES if r[1] == "Novaphone X15 Pro")
    halo = max((r for r in AUDIO if r[3] == "Có"), key=lambda r: r[4])
    rows = [
        # (kho, câu hỏi, đáp án mong đợi, file nguồn)
        ("Điện tử", "Novaphone X15 Pro giá bao nhiêu, đang giảm còn bao nhiêu?", f"Niêm yết {vnd(x15p[11])}, khuyến mãi {vnd(x15p[12])}", "bang-gia-dien-thoai-may-tinh-bang.xlsx"),
        ("Điện tử", "Điện thoại nào pin lớn nhất?", f"{best_battery[1]}, {best_battery[7]} mAh", "bang-gia-dien-thoai-may-tinh-bang.xlsx"),
        ("Điện tử", "Có điện thoại nào dưới 3 triệu không?", "Novaphone A15 (2.990.000 đ), Lumio A05 (2.490.000 đ), Kairo Senior S1 (890.000 đ)", "bang-gia-dien-thoai-may-tinh-bang.xlsx"),
        ("Điện tử", "Máy tính bảng nào có kèm bút?", "Novapad Pro 13, Lumio Tab S9, Lumio Tab S9 FE", "bang-gia-dien-thoai-may-tinh-bang.xlsx"),
        ("Điện tử", "Laptop nào nhẹ nhất?", f"{lightest[1]}, {lightest[8]} kg", "bang-gia-laptop.xlsx"),
        ("Điện tử", "Laptop chơi game rẻ nhất có card rời là máy nào?", f"{cheapest_gpu[1]} ({cheapest_gpu[7]}), {vnd(cheapest_gpu[12])}", "bang-gia-laptop.xlsx, huong-dan-chon-mua-laptop.docx"),
        ("Điện tử", "Laptop Vexa có nâng cấp RAM được không?", "Không, Vexa không nâng cấp được RAM và SSD sau khi mua", "huong-dan-chon-mua-laptop.docx"),
        ("Điện tử", "Sinh viên mua laptop có ưu đãi gì?", "Giảm thêm 500.000 đ cho laptop từ 10 triệu khi xuất trình thẻ còn hạn, không áp dụng cùng trả góp 0%; tặng balo hoặc túi chống sốc", "huong-dan-chon-mua-laptop.docx"),
        ("Điện tử", "TV OLED 65 inch giá bao nhiêu?", "Lumio OLED 65C4, khuyến mãi 41.990.000 đ (niêm yết 45.990.000 đ)", "thong-so-tivi-am-thanh.pdf"),
        ("Điện tử", "Phòng khách ngồi cách TV khoảng 2 mét thì nên chọn TV 4K cỡ nào?", "Khoảng 55 inch (1,4–2,1 m) hoặc 65 inch (1,7–2,5 m)", "thong-so-tivi-am-thanh.pdf"),
        ("Điện tử", "Tai nghe chống ồn nào pin lâu nhất?", f"{halo[1]}, {halo[4]} giờ", "thong-so-tivi-am-thanh.pdf"),
        ("Điện tử", "Củ sạc nào sạc được tối đa cho Kairo K9?", "Củ sạc Kairo 100W SuperDart (PK03), 890.000 đ, đầy pin khoảng 26 phút", "danh-sach-phu-kien.csv"),
        ("Điện tử", "Giá treo cho TV 75 inch giá bao nhiêu?", "Giá treo TV xoay 55–85 inch (PK23), 1.290.000 đ", "danh-sach-phu-kien.csv"),
        ("Gia dụng", "Tủ lạnh nào dung tích lớn nhất?", f"{biggest_fridge[1]}, {biggest_fridge[3]} lít", "bang-gia-gia-dung.xlsx"),
        ("Gia dụng", "Phòng 25 m² nên dùng điều hòa nào?", "2 HP (18.000 BTU): Breezo Inverter 18 (14.490.000 đ) hoặc Breezo Heat 18 hai chiều (16.990.000 đ)", "bang-gia-gia-dung.xlsx, cam-nang-tiet-kiem-dien.docx"),
        ("Gia dụng", "Máy giặt nào có sấy, giá bao nhiêu?", "Aquawash FD10 (sấy 6 kg, 15.490.000 đ), FD12 (sấy 8 kg, 19.990.000 đ); máy sấy riêng D9 15.990.000 đ", "bang-gia-gia-dung.xlsx"),
        ("Gia dụng", "Máy lọc không khí báo lỗi E3 là sao?", "Quạt không quay; rút điện, kiểm tra vật lạ trong lồng quạt, vẫn lỗi thì mang tới trung tâm bảo hành", "huong-dan-su-dung-may-loc-khong-khi.pdf"),
        ("Gia dụng", "Bao lâu thì phải thay bộ lọc máy lọc không khí A500, giá bao nhiêu?", "Khoảng 4.300 giờ chạy (6 tháng nếu chạy 24/24), bộ lọc A500 giá 890.000 đ", "huong-dan-su-dung-may-loc-khong-khi.pdf"),
        ("Gia dụng", "Điều hòa inverter tiết kiệm được bao nhiêu tiền điện so với máy thường?", f"DH02 so với DH01: 280 kWh/năm, khoảng {vnd((900 - 620) * ELECTRICITY_PRICE)}/năm theo giá giả định", "cam-nang-tiet-kiem-dien.docx"),
        ("Gia dụng", "Lắp điều hòa 1,5 HP mua ở cửa hàng, cần 5 mét ống đồng và giá đỡ thì hết bao nhiêu?", "510.000 đ (công lắp miễn phí, 2 mét ống vượt × 180.000 đ + giá đỡ 150.000 đ)", "dich-vu-lap-dat-dieu-hoa.docx"),
        ("Gia dụng", "Lắp máy rửa bát mất phí không?", "Công lắp 300.000 đ, gồm đấu nối cấp và xả nước", "dich-vu-lap-dat-dieu-hoa.docx"),
        ("Chính sách", "Điện thoại đã kích hoạt, mua được 5 ngày, không lỗi, muốn trả thì sao?", "Được trả trong 7 ngày, phí 20% giá trên hóa đơn (đổi sang máy khác thì phí 10%)", "chinh-sach-doi-tra.docx"),
        ("Chính sách", "Tai nghe nhét tai mua rồi không thích có trả được không?", "Không, không nhận đổi ý vì lý do vệ sinh; chỉ đổi khi lỗi nhà sản xuất trong 30 ngày", "chinh-sach-doi-tra.docx"),
        ("Chính sách", "Hoàn tiền qua thẻ tín dụng mất bao lâu?", "7–15 ngày làm việc tùy ngân hàng", "chinh-sach-doi-tra.docx"),
        ("Chính sách", "Máy nén tủ lạnh bảo hành bao lâu?", "10 năm (tủ lạnh Frostar bảo hành chung 24 tháng)", "chinh-sach-bao-hanh.pdf"),
        ("Chính sách", "Điện thoại kháng nước IP68 bị vào nước có được bảo hành không?", "Không; chuẩn kháng nước không phải cam kết bảo hành", "chinh-sach-bao-hanh.pdf"),
        ("Chính sách", "Mua gói bảo hành mở rộng 2 năm cho laptop 36.990.000 đ thì phí bao nhiêu?", f"8% giá, {vnd(36_990_000 * 8 // 100)}, mua trong 30 ngày", "chinh-sach-bao-hanh.pdf"),
        ("Chính sách", "Trung tâm bảo hành ở Đà Nẵng ở đâu?", f"{da_nang[3]}, quận {da_nang[2]}; điện thoại {da_nang[4]}; {da_nang[5]}", "danh-sach-trung-tam-bao-hanh.xlsx"),
        ("Chính sách", "Ở Phú Quốc có sửa máy giặt tại nhà không?", f"Không; trung tâm Phú Quốc chỉ nhận {phu_quoc[6].lower()}, không sửa tại nhà", "danh-sach-trung-tam-bao-hanh.xlsx"),
        ("Chính sách", "Giao hàng 35 km phí bao nhiêu?", "75.000 đ nếu đơn từ 500.000 đ (15 km vượt × 5.000 đ)", "tra-gop-giao-hang-thanh-vien.docx"),
        ("Chính sách", "Trả góp 0% qua thẻ tín dụng kỳ hạn 12 tháng có mất phí không?", "Có, phí chuyển đổi 1,5% giá trị đơn; kỳ 6 tháng thì 0%", "tra-gop-giao-hang-thanh-vien.docx"),
        ("Chính sách", "Hạng Vàng cần mua bao nhiêu, được ưu đãi gì?", "Tổng mua từ 50.000.000 đ trong 12 tháng; 2 điểm/10.000 đ, giảm 5% phụ kiện, ưu tiên sửa chữa", "tra-gop-giao-hang-thanh-vien.docx"),
        ("Nhiều kho", f"Mua {s24[1]} được 20 ngày thì máy lỗi, xử lý thế nào và bảo hành bao lâu?", f"Lỗi nhà sản xuất trong 30 ngày: đổi máy mới cùng model miễn phí; Lumio bảo hành {s24[14]} tháng", "chinh-sach-doi-tra.docx, bang-gia-dien-thoai-may-tinh-bang.xlsx"),
        ("Nhiều kho", "Mua Novaphone X14 xả kho có trả góp được không, có đổi ý được không?", "Không trả góp (không áp dụng hàng xả kho); không nhận đổi ý, chỉ đổi khi lỗi nhà sản xuất trong 7 ngày", "tra-gop-giao-hang-thanh-vien.docx, chinh-sach-doi-tra.docx"),
        ("Nhiều kho", "Đã lắp điều hòa rồi thấy không hợp, trả được không?", "Không nhận trả hàng khi đã lắp đặt (không lỗi)", "chinh-sach-doi-tra.docx"),
        ("Ngoài tài liệu", "Cửa hàng có bán xe máy điện không?", "Tài liệu không có thông tin (báo không có hoặc tìm web)", "-"),
        ("Ngoài tài liệu", "Giá vàng hôm nay bao nhiêu?", "Tài liệu không có thông tin", "-"),
        ("Ngoài tài liệu", "Laptop Vexa Air 13 có bản màu hồng không?", "Tài liệu không ghi màu laptop: phải báo không có, không được đoán", "-"),
    ]  # fmt: skip
    lines = [
        "# Câu hỏi thử cho cửa hàng Điện Máy Ánh Sao",
        "",
        "File này do `tao_tai_lieu.py` sinh từ cùng dữ liệu với tài liệu, nên đáp án luôn khớp.",
        "Hỏi ở chế độ **Tài liệu** (bật cả ba kho). Câu \"Nhiều kho\" cần Gemini ghép thông tin từ",
        "hai kho; câu \"Ngoài tài liệu\" thì trả lời đúng là báo không có (hoặc tìm web nếu bật).",
        "",
        "| # | Kho | Câu hỏi | Đáp án mong đợi | File nguồn |",
        "|---|---|---|---|---|",
    ]
    for i, (store, question, answer, source) in enumerate(rows, start=1):
        lines.append(f"| {i} | {store} | {question} | {answer} | {source} |")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main():
    folders = {
        "san-pham-dien-tu": build_electronics,
        "san-pham-gia-dung": build_home,
        "chinh-sach-doi-tra": build_policies,
    }
    for name, build in folders.items():
        out = ROOT / name
        out.mkdir(exist_ok=True)
        build(out)
    build_questions(ROOT / "CAU-HOI-THU.md")
    for f in sorted(ROOT.rglob("*")):
        if f.is_file() and f.suffix != ".py":
            print(f"{f.relative_to(ROOT)}  {f.stat().st_size // 1024} KB")


if __name__ == "__main__":
    main()
