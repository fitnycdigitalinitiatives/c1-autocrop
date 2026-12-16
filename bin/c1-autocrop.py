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

    # Calculate area of all contours to find largest. (Largest assumed to be main document)
    # Keeps smaller contours if they are at least 10% of the largest area,
    # have an aspect ratio < 4.0, and fill up > 40% of their bounding box.
    # Less than 4.0 aspect ratio is assumed to be tape for us.
    # This will probably need improvement, as it may ignore items that are not tape in certain scenarios.
    areas = [cv2.contourArea(c) for c in contours]
    max_area = max(areas)
    valid_cnts = []

    for c, a in zip(contours, areas):
        if a == max_area:
            valid_cnts.append(c)
            continue
        if a > (0.10 * max_area):
            x, y, w_box, h_box = cv2.boundingRect(c)
            aspect_ratio = max(
                w_box, h_box) / float(min(w_box, h_box)) if min(w_box, h_box) > 0 else 100
            solidity = a / \
                float(w_box * h_box) if (w_box * h_box) > 0 else 0
            if aspect_ratio < 4.0 and solidity > 0.4:
                valid_cnts.append(c)

    # Merge all valid boundary contours into an array of points.
    all_pts = np.vstack(valid_cnts)
    rect = cv2.minAreaRect(all_pts)

    # Find smallest possible rotated rectangle that encloses the array.
    # Returns the center (cx, cy), dimensions (true_w, true_h), and angle.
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

    # Pad and clamp each edge independently so clipped padding isn't pushed to the opposite side
    pad_px = min(w, h) * padding_ratio
    left = max(0.0, (crop_cx - w / 2.0) - pad_px)
    right = min(float(img_w), (crop_cx + w / 2.0) + pad_px)
    top = max(0.0, (crop_cy - h / 2.0) - pad_px)
    bottom = min(float(img_h), (crop_cy + h / 2.0) + pad_px)

    w = right - left
    h = bottom - top
    crop_cx = (left + right) / 2.0
    crop_cy = (top + bottom) / 2.0

    # Print comma-separated: norm_cx, norm_cy, norm_w, norm_h, rotation_degrees
    print(f"{crop_cx / img_w:.6f},{crop_cy / img_h:.6f},{w / img_w:.6f},{h / img_h:.6f},{out_angle:.4f}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--image-path", required=True)
    ap.add_argument("--margin", type=float, default=0.0)
    args = ap.parse_args()
    get_min_area_crop(args.image_path, args.margin)
