from PIL import Image, ImageDraw, ImageFont
import os, random
from datetime import datetime, timedelta

OUTPUT_DIR = "/home/claude/fraud-detection/sample_screenshots"

def make_font(size):
    for path in [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ]:
        try: return ImageFont.truetype(path, size)
        except: pass
    return ImageFont.load_default()

def create_receipt(filename, app_name, txn_id, amount, sender, receiver, timestamp, status="Successful"):
    # High-contrast, OCR-friendly design
    W, H = 500, 700
    img = Image.new("RGB", (W, H), "#FFFFFF")
    draw = ImageDraw.Draw(img)

    # Header - solid color block
    draw.rectangle([0, 0, W, 80], fill="#1a1a2e")
    draw.text((W//2, 40), app_name, font=make_font(28), fill="#FFFFFF", anchor="mm")

    # Status line - high contrast
    sc = "#008000" if status == "Successful" else "#CC0000"
    draw.rectangle([0, 80, W, 115], fill=sc)
    draw.text((W//2, 97), f"{'SUCCESS' if status == 'Successful' else 'FAILED'} - {status}",
              font=make_font(16), fill="#FFFFFF", anchor="mm")

    y = 130
    # Amount block
    draw.text((20, y), "AMOUNT:", font=make_font(13), fill="#555555")
    y += 22
    draw.text((20, y), f"PKR {amount:,.2f}", font=make_font(36), fill="#1a1a2e")
    y += 48
    draw.line([20, y, W-20, y], fill="#DDDDDD", width=2)
    y += 16

    def field(label, value):
        nonlocal y
        draw.text((20, y), label + ":", font=make_font(12), fill="#888888")
        y += 20
        draw.text((20, y), str(value), font=make_font(15), fill="#111111")
        y += 24
        draw.line([20, y, W-20, y], fill="#EEEEEE", width=1)
        y += 12

    field("Transaction ID", txn_id)
    field("From", sender)
    field("To", receiver)
    field("Date and Time", timestamp)
    field("Reference", f"REF-{random.randint(100000,999999)}")
    field("Status", status)

    # Footer
    draw.rectangle([0, H-50, W, H], fill="#F0F0F0")
    draw.text((W//2, H-25), "Please keep this receipt", font=make_font(12), fill="#AAAAAA", anchor="mm")

    path = os.path.join(OUTPUT_DIR, filename)
    img.save(path, "PNG", dpi=(150, 150))
    print(f"  Created: {filename}")

now = datetime.now()
fmt = "%Y-%m-%d %H:%M:%S"

create_receipt("01_jazzcash_genuine_fresh.png", "JazzCash",
    "JC-2024-789012", 1500.00, "Ayesha Malik", "Al-Noor Pharmacy",
    now.strftime(fmt), "Successful")

create_receipt("02_easypaisa_genuine.png", "Easypaisa",
    "EP-2024-001234", 500.00, "Hamid Khan", "Hassan General Store",
    now.strftime(fmt), "Successful")

create_receipt("03_jazzcash_delayed.png", "JazzCash",
    "JC-2024-556677", 750.00, "Omar Farooq", "City Pharmacy",
    (now - timedelta(minutes=10)).strftime(fmt), "Successful")

create_receipt("04_easypaisa_failed.png", "Easypaisa",
    "EP-2024-FAIL99", 2000.00, "Test User", "Merchant Store",
    now.strftime(fmt), "Failed")

create_receipt("05_hbl_bank_transfer.png", "HBL Mobile",
    "HBL-TXN-998877", 5000.00, "Tariq Mehmood", "Super Mart",
    (now - timedelta(minutes=3)).strftime(fmt), "Successful")

create_receipt("06_old_screenshot_high_risk.png", "JazzCash",
    "JC-2023-000001", 300.00, "Unknown User", "Target Merchant",
    (now - timedelta(hours=1)).strftime(fmt), "Successful")

# 07: no transaction ID
img = Image.new("RGB", (500, 700), "#FFFFFF")
d = ImageDraw.Draw(img)
d.rectangle([0,0,500,80], fill="#1a1a2e")
d.text((250,40), "Payment App", font=make_font(26), fill="#FFFFFF", anchor="mm")
d.rectangle([0,80,500,115], fill="#008000")
d.text((250,97), "SUCCESS - Successful", font=make_font(16), fill="#FFFFFF", anchor="mm")
d.text((20,140), "AMOUNT:", font=make_font(13), fill="#555555")
d.text((20,162), "PKR 800.00", font=make_font(36), fill="#1a1a2e")
d.text((20,220), "To:", font=make_font(12), fill="#888888")
d.text((20,240), "Some Merchant", font=make_font(15), fill="#111111")
d.text((20,274), "Date and Time:", font=make_font(12), fill="#888888")
d.text((20,294), now.strftime(fmt), font=make_font(15), fill="#111111")
d.text((20,330), "Note: No Transaction ID Available", font=make_font(13), fill="#CC6600")
img.save(os.path.join(OUTPUT_DIR, "07_no_txn_id.png"), "PNG")
print("  Created: 07_no_txn_id.png")
print("Done!")
