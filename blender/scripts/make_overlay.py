import sys
from PIL import Image

def make_overlay(photo_path, render_path, out_path):
    try:
        photo = Image.open(photo_path).convert("RGBA")
        render = Image.open(render_path).convert("RGBA")
        
        # Resize render to match photo dimensions if needed
        if photo.size != render.size:
            render = render.resize(photo.size, Image.Resampling.LANCZOS)
            
        overlay = Image.blend(photo, render, alpha=0.5)
        overlay.save(out_path)
        print(f"Overlay saved to {out_path}")
    except Exception as e:
        print(f"Error creating overlay: {e}")
        sys.exit(1)

if __name__ == "__main__":
    if len(sys.argv) != 4:
        print("Usage: make_overlay.py <photo> <render> <out>")
        sys.exit(1)
    make_overlay(sys.argv[1], sys.argv[2], sys.argv[3])
