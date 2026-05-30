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
  }

  componentWillUnmount() {
    this.stopCamera()
  }

  stopCamera() {
    if (this.camera) {
      this.camera.stop()
      this.camera = null
    }
    if (this.faceMesh) {
      this.faceMesh.close()
      this.faceMesh = null
    }
    // Stop all webcam tracks so browser indicator light turns off
    if (this.videoRef.current && this.videoRef.current.srcObject) {
      this.videoRef.current.srcObject.getTracks().forEach((t) => t.stop())
    }
  }

  async preloadGlasses() {
    // Fetch as blob to get a same-origin object URL — avoids canvas CORS taint
    // when the image is served from a different port (e.g. backend on :8000)
    // Use the URL as-is; CRA proxy forwards /static/* to the backend on :8000
    const url = this.props.glassesImageUrl
    const res = await fetch(url)
    if (!res.ok) throw new Error('Failed to load glasses image')
    const blob = await res.blob()
    const objectUrl = URL.createObjectURL(blob)
    return new Promise((resolve, reject) => {
      const img = new Image()
      img.onload = () => { this.glassesImg = img; URL.revokeObjectURL(objectUrl); resolve() }
      img.onerror = () => { URL.revokeObjectURL(objectUrl); reject(new Error('Failed to decode glasses image')) }
      img.src = objectUrl
    })
  }

  async startCamera() {
    if (this.state.phase !== 'instructions') return
    this.setState({ phase: 'loading' })

    try {
      await this.preloadGlasses()
    } catch (e) {
      this.setState({ phase: 'error', errorMsg: "Impossible de charger l'image des lunettes." })
      return
    }

    // Check camera permission
    let stream
    try {
      stream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: 'user' } })
    } catch (e) {
      this.setState({ phase: 'error', errorMsg: "L'accès à la caméra est requis. Veuillez autoriser la caméra et réessayer." })
      return
    }

    // Hook stream to hidden video element; if anything below throws, clean up the stream
    const video = this.videoRef.current
    try {
      video.srcObject = stream

      try {
        await video.play()
      } catch (e) {
        this.stopCamera()
        this.setState({ phase: 'error', errorMsg: 'Impossible de démarrer la lecture vidéo.' })
        return
      }

      // Init MediaPipe Face Mesh
      this.faceMesh = new FaceMesh({
        locateFile: (file) => `${process.env.PUBLIC_URL}/mediapipe/face_mesh/${file}`,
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
          if (this.faceMesh) await this.faceMesh.send({ image: video })
        },
        width: 640,
        height: 480,
      })
      await this.camera.start()
    } catch (e) {
      this.stopCamera()
      this.setState({ phase: 'error', errorMsg: 'Échec du démarrage de la session caméra.' })
      return
    }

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

    // Iris centers (indices 468/473) require refineLandmarks:true — accurate pupil position
    const leftIris   = landmarks[468]
    const rightIris  = landmarks[473]
    const noseTip    = landmarks[4]
    const leftCheek  = landmarks[234]
    const rightCheek = landmarks[454]

    // Mirror x to match the horizontally flipped canvas
    const lx = (1 - leftIris.x) * w
    const ly = leftIris.y * h
    const rx = (1 - rightIris.x) * w
    const ry = rightIris.y * h

    // Center of glasses = midpoint between pupils
    const centerX = (lx + rx) / 2
    const centerY = (ly + ry) / 2

    // Face yaw: nose tip offset from face midpoint, normalised to [-1, 1]
    // 0 = straight on, ±1 = fully turned sideways
    const lcx = (1 - leftCheek.x) * w
    const rcx = (1 - rightCheek.x) * w
    const ntx = (1 - noseTip.x) * w
    const halfFace = Math.abs(lcx - rcx) / 2
    const yaw = halfFace > 0 ? (ntx - (lcx + rcx) / 2) / halfFace : 0

    // Compress glasses width as face turns — simulates 3D perspective
    const perspectiveFactor = Math.max(0.3, 1 - Math.abs(yaw) * 0.5)

    const irisSpan      = Math.hypot(rx - lx, ry - ly)
    const glassesWidth  = irisSpan * 2.8 * perspectiveFactor
    const glassesHeight = glassesWidth * (this.glassesImg.naturalHeight / this.glassesImg.naturalWidth)

    // In mirrored space lx > rx for a forward-facing person, so compute
    // angle from rx→lx to get 0° for a level face (not 180° which flips the image)
    const angle = Math.atan2(ly - ry, lx - rx)

    ctx.save()
    ctx.translate(centerX, centerY)
    ctx.rotate(angle)
    ctx.drawImage(this.glassesImg, -glassesWidth / 2, -glassesHeight / 2, glassesWidth, glassesHeight)
    ctx.restore()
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
          <h2 style={{ margin: 0, fontSize: 20, fontWeight: 700 }}>Essayer — {productName}</h2>

          {phase === 'instructions' && (
            <>
              <p style={{ color: '#555', textAlign: 'center', lineHeight: 1.7, margin: 0 }}>
                Retirez vos lunettes et centrez votre visage dans le cadre.<br />
                Le flux de votre caméra reste sur votre appareil — rien n'est enregistré ni envoyé.
              </p>
              <button style={btnStyle(true)} onClick={() => this.startCamera()}>Démarrer la caméra</button>
              <button style={btnStyle(false)} onClick={() => this.handleClose()}>Annuler</button>
            </>
          )}

          {phase === 'loading' && (
            <p style={{ color: '#888' }}>Chargement de la détection faciale...</p>
          )}

          {phase === 'error' && (
            <>
              <p style={{ color: 'red', textAlign: 'center' }}>{errorMsg}</p>
              <button style={btnStyle(false)} onClick={() => this.handleClose()}>Fermer</button>
            </>
          )}

          {/* Video element always in DOM once camera starts so ref stays valid */}
          <video ref={this.videoRef} style={{ display: 'none' }} playsInline muted />

          {(phase === 'loading' || phase === 'live') && (
            <canvas
              ref={this.canvasRef}
              style={phase === 'live'
                ? { width: '100%', borderRadius: 8, background: '#000' }
                : { display: 'none' }}
            />
          )}
          {phase === 'live' && (
            <div style={{ display: 'flex', gap: 12 }}>
              <button style={btnStyle(true)} onClick={() => this.handleScreenshot()}>Prendre une capture</button>
              <button style={btnStyle(false)} onClick={() => this.handleClose()}>Fermer</button>
            </div>
          )}

        </div>
      </div>
    )
  }
}

export default GlassesTryOn
