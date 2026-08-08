import sys
from PIL import Image, ImageFilter, ImageEnhance

def extract_silhouette(img_path, out_path_edges, out_path_mask):
    try:
        img = Image.open(img_path).convert("RGB")
        
        # 1. Edge Detection
        gray = img.convert("L")
        edges = gray.filter(ImageFilter.FIND_EDGES)
        edges.save(out_path_edges)
        print(f"Edges saved to {out_path_edges}")
        
        # 2. Dark Threshold Mask (chair is darker than background)
        enhancer = ImageEnhance.Contrast(gray)
        high_contrast = enhancer.enhance(2.0)
        
        # Threshold: keep pixels darker than 80
        mask = high_contrast.point(lambda p: 255 if p < 80 else 0)
        mask.save(out_path_mask)
        print(f"Mask saved to {out_path_mask}")
        
    except Exception as e:
        print(f"Error processing image: {e}")
        sys.exit(1)

if __name__ == "__main__":
    if len(sys.argv) != 4:
        print("Usage: extract_silhouette.py <input> <out_edges> <out_mask>")
        sys.exit(1)
    extract_silhouette(sys.argv[1], sys.argv[2], sys.argv[3])
