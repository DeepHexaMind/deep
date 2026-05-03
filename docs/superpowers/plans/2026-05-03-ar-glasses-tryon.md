# AR Glasses Try-On Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a "Try it on" button to the glasses product detail page that opens a live webcam modal and overlays the real product glasses PNG on the user's face using MediaPipe Face Mesh.

**Architecture:** Entirely client-side — MediaPipe Face Mesh WASM runs in the browser, detecting 468 facial landmarks per frame. A canvas element overlays the glasses PNG scaled and positioned between the user's eye corners and nose bridge. No frames leave the device.

**Tech Stack:** React (class component pattern matching existing code), `@mediapipe/face_mesh`, `@mediapipe/camera_utils`, HTML5 Canvas API, getUserMedia

---

## File Map

| Action | File | Purpose |
|---|---|---|
| Create | `frontend/src/components/GlassesTryOn/GlassesTryOn.js` | Core modal: camera, MediaPipe, canvas overlay |
| Create | `frontend/src/components/GlassesTryOn/index.js` | Re-export |
| Modify | `frontend/src/views/ProductDetail/ProductDetail.js` | Add "Try it on" button + render modal |

---

## Task 1: Install dependencies

**Files:**
- Modify: `frontend/package.json` (via npm install)

- [ ] **Step 1: Install MediaPipe packages**

```bash
cd frontend
npm install @mediapipe/face_mesh @mediapipe/camera_utils
```

Expected output: packages added to `node_modules` and listed in `package.json` dependencies.

- [ ] **Step 2: Verify install**

```bash
ls node_modules/@mediapipe/face_mesh
```

Expected: directory exists containing `face_mesh.js` and WASM files.

- [ ] **Step 3: Commit**

```bash
cd ..
git add frontend/package.json frontend/package-lock.json
git commit -m "chore: install mediapipe face_mesh and camera_utils"
```

---

## Task 2: Create `GlassesTryOn` component

**Files:**
- Create: `frontend/src/components/GlassesTryOn/GlassesTryOn.js`
- Create: `frontend/src/components/GlassesTryOn/index.js`

- [ ] **Step 1: Create the component file**

Create `frontend/src/components/GlassesTryOn/GlassesTryOn.js` with this full content:

```jsx
import React, { Component, createRef } from 'react'
import { FaceMesh } from '@mediapipe/face_mesh'
import { Camera } from '@mediapipe/camera_utils'

// Landmark indices (MediaPipe Face Mesh 468-point model)
const LEFT_EYE_OUTER = 33
const RIGHT_EYE_OUTER = 263
const NOSE_BRIDGE = 168

class GlassesTryOn extends Component {
  constructor(props) {
    super(props)
    this.state = {
      phase: 'instructions', // 'instructions' | 'loading' | 'live' | 'error'
      errorMsg: '',
    }
    this.videoRef = createRef()
    this.canvasRef = createRef()
    this.glassesImg = null
    this.faceMesh = null
    this.camera = null
    this.animFrame = null
  }

  componentWillUnmount() {
    this.stopCamera()
  }

  stopCamera() {
    if (this.camera) {
      this.camera.stop()
      this.camera = null
    }
    if (this.animFrame) {
      cancelAnimationFrame(this.animFrame)
      this.animFrame = null
    }
    // Stop all webcam tracks so browser indicator light turns off
    if (this.videoRef.current && this.videoRef.current.srcObject) {
      this.videoRef.current.srcObject.getTracks().forEach((t) => t.stop())
    }
  }

  preloadGlasses() {
    return new Promise((resolve, reject) => {
      const img = new Image()
      img.crossOrigin = 'anonymous'
      img.onload = () => { this.glassesImg = img; resolve() }
      img.onerror = () => reject(new Error('Failed to load glasses image'))
      img.src = this.props.glassesImageUrl
    })
  }

  async startCamera() {
    this.setState({ phase: 'loading' })

    try {
      await this.preloadGlasses()
    } catch (e) {
      this.setState({ phase: 'error', errorMsg: 'Could not load glasses image.' })
      return
    }

    // Check camera permission
    let stream
    try {
      stream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: 'user' } })
    } catch (e) {
      this.setState({ phase: 'error', errorMsg: 'Camera access is required for try-on. Please allow camera permissions and try again.' })
      return
    }

    // Hook stream to hidden video element
    const video = this.videoRef.current
    video.srcObject = stream
    await video.play()

    // Init MediaPipe Face Mesh
    this.faceMesh = new FaceMesh({
      locateFile: (file) => `https://cdn.jsdelivr.net/npm/@mediapipe/face_mesh/${file}`,
    })
    this.faceMesh.setOptions({
      maxNumFaces: 1,
      refineLandmarks: true,
      minDetectionConfidence: 0.5,
      minTrackingConfidence: 0.5,
    })
    this.faceMesh.onResults((results) => this.drawOverlay(results))

    // Start processing frames
    this.camera = new Camera(video, {
      onFrame: async () => {
        await this.faceMesh.send({ image: video })
      },
      width: 640,
      height: 480,
    })
    await this.camera.start()

    this.setState({ phase: 'live' })
  }

  drawOverlay(results) {
    const canvas = this.canvasRef.current
    if (!canvas) return
    const ctx = canvas.getContext('2d')
    const video = this.videoRef.current

    canvas.width = video.videoWidth || 640
    canvas.height = video.videoHeight || 480

    // Mirror horizontally — feels natural like a selfie camera
    ctx.save()
    ctx.translate(canvas.width, 0)
    ctx.scale(-1, 1)
    ctx.drawImage(video, 0, 0, canvas.width, canvas.height)
    ctx.restore()

    if (!results.multiFaceLandmarks || results.multiFaceLandmarks.length === 0) return
    if (!this.glassesImg) return

    const landmarks = results.multiFaceLandmarks[0]
    const w = canvas.width
    const h = canvas.height

    const leftEye = landmarks[LEFT_EYE_OUTER]
    const rightEye = landmarks[RIGHT_EYE_OUTER]
    const noseBridge = landmarks[NOSE_BRIDGE]

    // Convert normalized coords to pixel coords
    // Note: mirror the x-axis since we flipped the canvas
    const lx = (1 - leftEye.x) * w
    const rx = (1 - rightEye.x) * w
    const ny = noseBridge.y * h

    const glassesWidth = Math.abs(rx - lx) * 1.15
    const glassesHeight = glassesWidth * (this.glassesImg.naturalHeight / this.glassesImg.naturalWidth)

    // Center horizontally between eyes, anchor top at nose bridge minus offset
    const drawX = Math.min(lx, rx) - (glassesWidth - Math.abs(rx - lx)) / 2
    const drawY = ny - glassesHeight * 0.35

    ctx.drawImage(this.glassesImg, drawX, drawY, glassesWidth, glassesHeight)
  }

  handleScreenshot() {
    const canvas = this.canvasRef.current
    if (!canvas) return
    const link = document.createElement('a')
    link.download = `${this.props.productName || 'glasses'}-tryon.png`
    link.href = canvas.toDataURL('image/png')
    link.click()
  }

  handleClose() {
    this.stopCamera()
    this.props.onClose()
  }

  render() {
    const { productName } = this.props
    const { phase, errorMsg } = this.state

    const overlayStyle = {
      position: 'fixed', inset: 0, background: 'rgba(0,0,0,0.75)',
      display: 'flex', alignItems: 'center', justifyContent: 'center', zIndex: 9999,
    }
    const modalStyle = {
      background: '#fff', borderRadius: 12, padding: 32, maxWidth: 720, width: '90vw',
      display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 20,
    }
    const btnStyle = (primary) => ({
      padding: '10px 28px', borderRadius: 8, border: 'none', cursor: 'pointer', fontSize: 15, fontWeight: 600,
      background: primary ? '#222' : '#f0f0f0', color: primary ? '#fff' : '#222',
    })

    return (
      <div style={overlayStyle} onClick={(e) => { if (e.target === e.currentTarget) this.handleClose() }}>
        <div style={modalStyle}>
          <h2 style={{ margin: 0, fontSize: 20, fontWeight: 700 }}>Try on — {productName}</h2>

          {phase === 'instructions' && (
            <>
              <p style={{ color: '#555', textAlign: 'center', lineHeight: 1.7, margin: 0 }}>
                Remove your glasses and center your face in the frame.<br />
                Your camera feed stays on your device — nothing is stored or sent.
              </p>
              <button style={btnStyle(true)} onClick={() => this.startCamera()}>Start Camera</button>
              <button style={btnStyle(false)} onClick={() => this.handleClose()}>Cancel</button>
            </>
          )}

          {phase === 'loading' && (
            <p style={{ color: '#888' }}>Loading face detection...</p>
          )}

          {phase === 'error' && (
            <>
              <p style={{ color: 'red', textAlign: 'center' }}>{errorMsg}</p>
              <button style={btnStyle(false)} onClick={() => this.handleClose()}>Close</button>
            </>
          )}

          {/* Video element always in DOM once camera starts so ref stays valid */}
          <video ref={this.videoRef} style={{ display: 'none' }} playsInline muted />

          {phase === 'live' && (
            <>
              <canvas
                ref={this.canvasRef}
                style={{ width: '100%', borderRadius: 8, background: '#000' }}
              />
              <div style={{ display: 'flex', gap: 12 }}>
                <button style={btnStyle(true)} onClick={() => this.handleScreenshot()}>Take Screenshot</button>
                <button style={btnStyle(false)} onClick={() => this.handleClose()}>Close</button>
              </div>
            </>
          )}

          {/* Canvas must also exist during loading so ref is available */}
          {phase === 'loading' && (
            <canvas ref={this.canvasRef} style={{ display: 'none' }} />
          )}
        </div>
      </div>
    )
  }
}

export default GlassesTryOn
```

- [ ] **Step 2: Create the index re-export**

Create `frontend/src/components/GlassesTryOn/index.js`:

```js
export { default } from './GlassesTryOn'
```

- [ ] **Step 3: Commit**

```bash
git add frontend/src/components/GlassesTryOn/
git commit -m "feat: add GlassesTryOn modal component with MediaPipe face overlay"
```

---

## Task 3: Add "Try it on" button to ProductDetail

**Files:**
- Modify: `frontend/src/views/ProductDetail/ProductDetail.js`

The existing file is a class component. We add `tryOnOpen: false` to state, import `GlassesTryOn`, render the button and conditionally render the modal.

- [ ] **Step 1: Update ProductDetail.js**

Replace the full file content with:

```jsx
import React, { Component } from 'react'
import Carousel360 from '../../components/Carousel360'
import AudioPlayer from '../../components/AudioPlayer'
import SimilarProducts from '../../components/SimilarProducts'
import GlassesTryOn from '../../components/GlassesTryOn'
import { apiFetch } from '../../api'

class ProductDetail extends Component {
  constructor(props) {
    super(props)
    this.state = {
      product: null,
      similar: [],
      loading: true,
      error: '',
      tryOnOpen: false,
    }
  }

  componentDidMount() {
    this.loadProduct()
  }

  componentDidUpdate(prevProps) {
    const prevId = prevProps.match && prevProps.match.params && prevProps.match.params.id
    const nextId = this.props.match && this.props.match.params && this.props.match.params.id
    if (prevId !== nextId) {
      this.loadProduct()
    }
  }

  loadProduct() {
    const id = this.props.match && this.props.match.params && this.props.match.params.id
    if (!id) return
    this.setState({ loading: true, error: '', tryOnOpen: false })
    Promise.all([
      apiFetch(`/api/products/${id}`),
      apiFetch(`/api/products/${id}/similar`),
    ])
      .then(([product, similar]) => this.setState({ product, similar, loading: false }))
      .catch((e) => this.setState({ error: e.message, loading: false }))
  }

  render() {
    const { product, similar, loading, error, tryOnOpen } = this.state

    if (loading) return <div style={{ padding: 60, textAlign: 'center', color: '#999' }}>Loading...</div>
    if (error)   return <div style={{ padding: 60, textAlign: 'center', color: 'red' }}>{error}</div>
    if (!product) return null

    // Glasses try-on is available when the product has a transparent PNG image
    const tryOnImageUrl = product.try_on_image || (product.image_urls && product.image_urls[0]) || null

    return (
      <div style={{ maxWidth: 960, margin: '0 auto', padding: '40px 20px' }}>
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 48 }}>
          <Carousel360 imageUrls={product.image_urls} />
          <div>
            <p style={{ color: '#999', textTransform: 'uppercase', fontSize: 11, letterSpacing: 1, marginBottom: 6 }}>{product.category}</p>
            <h1 style={{ fontSize: 26, fontWeight: 700, marginBottom: 10 }}>{product.name}</h1>
            <p style={{ fontSize: 24, fontWeight: 600, marginBottom: 16 }}>${Number(product.price).toFixed(2)}</p>
            {product.tags && product.tags.length > 0 && (
              <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap', marginBottom: 16 }}>
                {product.tags.map((tag) => (
                  <span key={tag} style={{ background: '#f0f0f0', borderRadius: 20, padding: '3px 12px', fontSize: 12 }}>{tag}</span>
                ))}
              </div>
            )}
            <AudioPlayer audioUrl={product.audio_url} />
            {product.description && (
              <p style={{ lineHeight: 1.8, color: '#444', marginTop: 16, fontSize: 15 }}>{product.description}</p>
            )}
            {tryOnImageUrl && (
              <button
                onClick={() => this.setState({ tryOnOpen: true })}
                style={{
                  marginTop: 24,
                  padding: '12px 32px',
                  background: '#111',
                  color: '#fff',
                  border: 'none',
                  borderRadius: 8,
                  fontSize: 15,
                  fontWeight: 600,
                  cursor: 'pointer',
                  display: 'flex',
                  alignItems: 'center',
                  gap: 8,
                }}
              >
                👓 Try it on
              </button>
            )}
          </div>
        </div>
        <SimilarProducts products={similar} />

        {tryOnOpen && (
          <GlassesTryOn
            glassesImageUrl={tryOnImageUrl}
            productName={product.name}
            onClose={() => this.setState({ tryOnOpen: false })}
          />
        )}
      </div>
    )
  }
}

export default ProductDetail
```

- [ ] **Step 2: Start the dev server and verify visually**

```bash
cd frontend
npm start
```

Navigate to a glasses product detail page. The "Try it on" button should appear below the product info. Click it — the modal opens with instruction text and "Start Camera" button. Click "Start Camera" — browser asks for camera permission. After granting, the live camera feed should appear with the glasses overlay on your face.

Check these scenarios:
- Face centered → glasses overlay tracks eyes correctly
- Move face left/right/forward → overlay follows
- Click "Take Screenshot" → PNG file downloads to your device
- Click "Close" → modal dismisses, camera indicator light turns off

- [ ] **Step 3: Commit**

```bash
git add frontend/src/views/ProductDetail/ProductDetail.js
git commit -m "feat: add Try it on button to product detail page"
```

---

## Task 4: Add a sample try-on glasses PNG for testing

**Files:**
- Create: `frontend/public/glasses-sample.png` (manually — download from pngwing.com or flaticon.com)

- [ ] **Step 1: Download a real glasses PNG with transparent background**

Go to [pngwing.com](https://www.pngwing.com) and search "glasses". Download a realistic glasses image (not cartoon) as PNG. Save it to `frontend/public/glasses-sample.png`.

- [ ] **Step 2: Test with the static asset**

While developing, you can temporarily hardcode the try-on image to test the overlay. In `ProductDetail.js`, change:

```js
const tryOnImageUrl = product.try_on_image || (product.image_urls && product.image_urls[0]) || null
```

to:

```js
const tryOnImageUrl = '/glasses-sample.png'
```

Verify the overlay looks natural on your face. Adjust if needed.

- [ ] **Step 3: Revert the hardcode once confirmed working**

Change it back to:

```js
const tryOnImageUrl = product.try_on_image || (product.image_urls && product.image_urls[0]) || null
```

- [ ] **Step 4: Commit the sample asset**

```bash
git add frontend/public/glasses-sample.png
git commit -m "test: add sample glasses PNG for try-on development"
```

---

## Notes for Production

- Each glasses product should have a `try_on_image` field in the database pointing to a real, transparent-background PNG of the actual product.
- MediaPipe WASM files are loaded from the jsDelivr CDN (`cdn.jsdelivr.net/npm/@mediapipe/face_mesh/`). For offline or self-hosted scenarios, copy the WASM files to `frontend/public/mediapipe/` and update the `locateFile` path in `GlassesTryOn.js`.
- The "Try it on" button only renders when `tryOnImageUrl` is non-null — so products without a try-on image automatically hide the button.
