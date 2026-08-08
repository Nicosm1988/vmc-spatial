import sys
from PIL import Image, ImageDraw, ImageFont

def draw_landmarks(img_path, out_overlay, out_white):
    img = Image.open(img_path).convert("RGBA")
    W, H = img.size
    
    # Create empty transparent layer for drawing
    overlay = Image.new("RGBA", (W, H), (0,0,0,0))
    white_bg = Image.new("RGBA", (W, H), (255,255,255,255))
    draw = ImageDraw.Draw(overlay)
    
    # Try to get a font, fallback to default
    try:
        font = ImageFont.truetype("arial.ttf", int(H*0.02))
    except IOError:
        font = ImageFont.load_default()
        
    def to_px(points):
        return [(int(x*W), int(y*H)) for x,y in points]
        
    # Approximate relative coordinates based on the reference photo
    
    # 1. Backrest contour (Cyan)
    backrest = to_px([
        (0.35, 0.55), (0.35, 0.25), (0.38, 0.12), (0.45, 0.08), 
        (0.58, 0.08), (0.68, 0.12), (0.68, 0.25), (0.68, 0.55)
    ])
    draw.line(backrest, fill=(0, 255, 255, 255), width=4, joint="curve")
    draw.text(backrest[3], "1. Respaldo", fill=(0, 255, 255, 255), font=font)
    
    # 2. Seat contour (Magenta)
    seat = to_px([
        (0.20, 0.58), (0.35, 0.55), (0.65, 0.55), (0.80, 0.58),
        (0.75, 0.68), (0.50, 0.72), (0.25, 0.68), (0.20, 0.58)
    ])
    draw.line(seat, fill=(255, 0, 255, 255), width=4, joint="curve")
    draw.text((int(0.25*W), int(0.6*H)), "2. Asiento", fill=(255, 0, 255, 255), font=font)
    
    # 3. Y-Spine (Yellow)
    spine_stem = to_px([(0.50, 0.55), (0.50, 0.35)])
    spine_l = to_px([(0.50, 0.35), (0.38, 0.20)])
    spine_r = to_px([(0.50, 0.35), (0.62, 0.20)])
    draw.line(spine_stem, fill=(255, 255, 0, 255), width=6)
    draw.line(spine_l, fill=(255, 255, 0, 255), width=6)
    draw.line(spine_r, fill=(255, 255, 0, 255), width=6)
    draw.text(spine_stem[1], "3. Y-Spine", fill=(255, 255, 0, 255), font=font)
    
    # 4. Armrests (Green)
    arm_l = to_px([(0.40, 0.52), (0.25, 0.48), (0.15, 0.45)])
    arm_r = to_px([(0.60, 0.52), (0.75, 0.48), (0.85, 0.45)])
    draw.line(arm_l, fill=(0, 255, 0, 255), width=4)
    draw.line(arm_r, fill=(0, 255, 0, 255), width=4)
    draw.text(arm_l[1], "4. Apoyabrazos", fill=(0, 255, 0, 255), font=font)
    
    # 5. Columna / Gas Lift (Red)
    gas = to_px([(0.50, 0.65), (0.50, 0.75)])
    draw.line(gas, fill=(255, 0, 0, 255), width=10)
    draw.text(gas[0], "5. Columna", fill=(255, 0, 0, 255), font=font)
    
    # 6. Base de 5 patas (Blue)
    hub = to_px([(0.50, 0.75)])[0]
    spokes = [
        to_px([(0.50, 0.75), (0.35, 0.85)]),
        to_px([(0.50, 0.75), (0.65, 0.85)]),
        to_px([(0.50, 0.75), (0.20, 0.72)]),
        to_px([(0.50, 0.75), (0.80, 0.72)]),
        to_px([(0.50, 0.75), (0.50, 0.95)])
    ]
    for sp in spokes:
        draw.line(sp, fill=(50, 150, 255, 255), width=6)
    draw.text(hub, "6. Base", fill=(50, 150, 255, 255), font=font)
    
    # 7. Ruedas (Orange)
    wheels = [sp[1] for sp in spokes]
    r = int(W * 0.02)
    for w in wheels:
        draw.ellipse([w[0]-r, w[1]-r, w[0]+r, w[1]+r], outline=(255, 128, 0, 255), width=4)
    draw.text(wheels[0], "7. Ruedas", fill=(255, 128, 0, 255), font=font)
    
    # Composite overlay on original image
    final_overlay = Image.alpha_composite(img, overlay)
    final_overlay.convert("RGB").save(out_overlay)
    
    # Composite overlay on white background
    final_white = Image.alpha_composite(white_bg, overlay)
    final_white.convert("RGB").save(out_white)
    
    print(f"Overlay saved to {out_overlay}")
    print(f"White background saved to {out_white}")

if __name__ == "__main__":
    if len(sys.argv) != 4:
        print("Usage: draw_landmarks.py <input> <out_overlay> <out_white>")
        sys.exit(1)
    draw_landmarks(sys.argv[1], sys.argv[2], sys.argv[3])
