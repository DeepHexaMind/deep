# AR Glasses Try-On — Design Spec
**Date:** 2026-05-03

## Overview

Add a "Try it on" button to the glasses product detail page. When clicked, it opens a modal with a live webcam feed where MediaPipe Face Mesh detects the user's facial landmarks in real-time and overlays the actual product glasses PNG (transparent background) precisely on the user's eyes and nose bridge — mimicking the experience on sites like Visiofactory.

Everything runs client-side only. No video data is sent to any server. No frames are stored.

---

## User Flow

1. User opens a glasses product detail page
2. A **"Try it on"** button appears below the product image
3. User clicks it → modal opens with:
   - Brief instruction: "Remove your glasses and center your face in the frame"
   - A "Start Camera" button
4. User grants camera permission → live feed appears
5. MediaPipe detects face landmarks each frame
6. Real glasses PNG is drawn over the eyes in real-time (~30fps)
7. User clicks **"Take a screenshot"** to save, or **"Close"** to stop camera and dismiss modal

---

## Architecture

### Client-side only
No backend changes. No new API endpoints. Camera processing happens entirely in the browser via WebAssembly.

### Dependencies (npm)
```
@mediapipe/face_mesh
@mediapipe/camera_utils
```

---

## Components

### New: `GlassesTryOn.js` (`frontend/src/components/GlassesTryOn/`)

Responsibilities:
- Manage camera lifecycle (`getUserMedia` on open, `stream.stop()` on close)
- Load MediaPipe Face Mesh WASM (loaded once, ~2MB)
- On each frame: detect 468 landmarks → draw video → draw glasses PNG
- Expose a screenshot button that calls `canvas.toDataURL()` and triggers download
- Show instruction state before camera starts, then live overlay state

Props:
- `glassesImageUrl` — URL of the product's transparent PNG
- `productName` — for the modal title
- `onClose` — callback to dismiss modal

### Modified: `ProductDetail.js`

- Add a **"Try it on"** button below the product images
- Conditionally render `GlassesTryOn` modal when button is clicked
- Pass `product.image` (or a dedicated `try_on_image` field if available) as `glassesImageUrl`

---

## Glasses Positioning Logic

MediaPipe Face Mesh returns 468 normalized (x, y) landmarks. We use:

| Landmark | Index | Purpose |
|---|---|---|
| Left eye outer corner | 33 | Left edge of glasses |
| Right eye outer corner | 263 | Right edge of glasses |
| Nose bridge top | 168 | Vertical anchor point |

**Scaling:** glasses image width = distance between landmarks 33 and 263 × 1.1 (slight padding)

**Vertical position:** top of glasses image placed at landmark 168 y-coordinate minus a small offset so the frames sit naturally over the eyes

**Horizontal flip:** the canvas mirrors the video feed so the experience feels like a selfie/mirror — natural for the user

---

## UI States

| State | What user sees |
|---|---|
| Modal closed | Product page with "Try it on" button |
| Modal open, camera not started | Instructions + "Start Camera" button |
| Loading face model | Spinner: "Loading face detection..." |
| Live overlay active | Camera feed + glasses overlay + "Take Screenshot" + "Close" |
| Camera permission denied | Error message: "Camera access is required for try-on" |

---

## Privacy
- No frames sent to any server
- No images stored
- Camera stream is stopped immediately on modal close
- Screenshot stays on user's device only

---

## What Each Product Needs

The glasses product must have a PNG image with a **transparent background**. During development this can be a static asset per product. In production it should be a dedicated `try_on_image` field on the product object.

Good sources for transparent glasses PNGs:
- flaticon.com (search "glasses", filter PNG)
- pngwing.com

---

## Out of Scope
- Photo upload try-on (live camera only)
- Multiple glasses switching within the modal
- Backend processing or storing of any camera data
- Support for non-glasses products
