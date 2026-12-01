import sys
import math
import cv2
import numpy as np
import argparse


def get_min_area_crop(image_path, padding_ratio=0.02):
    img = cv2.imread(image_path)
    if img is None:
        raise RuntimeError(f"Could not read image: {image_path}")

    img_h, img_w = img.shape[:2]

    # 1. Preprocess & threshold (use THRESH_BINARY_INV if subject is darker than background)
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    # Scale blur and close kernels to ~0.3% of image width (always an odd integer >= 3)
    k_size = max(3, int(round(img_w * 0.003)) | 1)
    blurred = cv2.GaussianBlur(gray, (k_size, k_size), 0)
    _, thresh = cv2.threshold(
        blurred, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)

    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (k_size, k_size))
    closed = cv2.morphologyEx(thresh, cv2.MORPH_CLOSE, kernel)

    # 2. Find largest external contour and compute minimum-area rotated rectangle
    contours, _ = cv2.findContours(
        closed, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not contours:
        raise RuntimeError("No contours detected")

    largest = max(contours, key=cv2.contourArea)
    rect = cv2.minAreaRect(largest)
    (cx, cy), (w, h), angle = rect

    # 3. Normalize OpenCV's minAreaRect angle to [-45, 45] degrees
    if angle > 45.0:
        angle -= 90.0
        w, h = h, w
    elif angle < -45.0:
        angle += 90.0
        w, h = h, w

    # Rotate (cx, cy) around image center to match Capture One's rotated canvas
    rad = math.radians(-angle)
    dx = cx - (img_w / 2.0)
    dy = cy - (img_h / 2.0)
    crop_cx = (img_w / 2.0) + (dx * math.cos(rad) - dy * math.sin(rad))
    crop_cy = (img_h / 2.0) + (dx * math.sin(rad) + dy * math.cos(rad))
    out_angle = -angle

    # 4. Apply optional padding and clamp inside image boundaries
    pad_px = min(w, h) * padding_ratio
    w = min(float(img_w), w + (pad_px * 2))
    h = min(float(img_h), h + (pad_px * 2))
    crop_cx = max(w / 2.0, min(img_w - w / 2.0, crop_cx))
    crop_cy = max(h / 2.0, min(img_h - h / 2.0, crop_cy))

    x1 = int(crop_cx - w / 2)
    y1 = int(crop_cy - h / 2)
    x2 = int(crop_cx + w / 2)
    y2 = int(crop_cy + h / 2)

    # Print comma-separated: norm_cx, norm_cy, norm_w, norm_h, rotation_degrees
    print(f"{crop_cx / img_w:.6f},{crop_cy / img_h:.6f},{w / img_w:.6f},{h / img_h:.6f},{out_angle:.4f}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--image-path", required=True)
    ap.add_argument("--margin", type=float, default=0.0)
    args = ap.parse_args()
    get_min_area_crop(args.image_path, args.margin)
