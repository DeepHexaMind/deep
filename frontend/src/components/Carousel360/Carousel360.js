// frontend/src/components/Carousel360/Carousel360.js
import React, { Component } from 'react'
import { API_BASE } from '../../api'

class Carousel360 extends Component {
  constructor(props) {
    super(props)
    this.state = { current: 0, autoRotate: false, dragging: false }
    this.intervalRef = null
    this.dragStartX = 0
    this.dragStartIndex = 0
  }

  componentDidUpdate(prevProps, prevState) {
    const { imageUrls = [] } = this.props
    const { autoRotate } = this.state

    // Reset to first image when the variant (first URL) changes
    if (prevProps.imageUrls && prevProps.imageUrls[0] !== imageUrls[0]) {
      this.setState({ current: 0 })
    }

    if (prevState.autoRotate !== autoRotate) {
      clearInterval(this.intervalRef)
      if (autoRotate && imageUrls.length > 1) {
        this.intervalRef = setInterval(() => {
          this.setState(s => ({ current: (s.current + 1) % imageUrls.length }))
        }, 700)
      }
    }
  }

  componentWillUnmount() { clearInterval(this.intervalRef) }

  prev = () => {
    const len = (this.props.imageUrls || []).length
    this.setState(s => ({ current: (s.current - 1 + len) % len }))
  }

  next = () => {
    const len = (this.props.imageUrls || []).length
    this.setState(s => ({ current: (s.current + 1) % len }))
  }

  toggleAutoRotate = () => {
    this.setState(s => ({ autoRotate: !s.autoRotate }))
  }

  onDragStart = (e) => {
    this.dragStartX = e.type === 'touchstart' ? e.touches[0].clientX : e.clientX
    this.dragStartIndex = this.state.current
    this.setState({ dragging: true })
  }

  onDragMove = (e) => {
    if (!this.state.dragging) return
    const x = e.type === 'touchmove' ? e.touches[0].clientX : e.clientX
    const diff = this.dragStartX - x
    const len = (this.props.imageUrls || []).length
    const step = Math.round(diff / 60)
    const next = ((this.dragStartIndex + step) % len + len) % len
    if (next !== this.state.current) this.setState({ current: next })
  }

  onDragEnd = () => { this.setState({ dragging: false }) }

  render() {
    const { imageUrls = [], imageStyle = {} } = this.props
    const { current, autoRotate, dragging } = this.state

    if (!imageUrls.length) return (
      <div style={{ background: '#f5f5f5', borderRadius: 8, height: 420, display: 'flex', alignItems: 'center', justifyContent: 'center', color: '#aaa' }}>
        No images
      </div>
    )

    return (
      <div style={{ userSelect: 'none' }}>
        {/* Main image */}
        <div
          style={{ position: 'relative', background: '#f8f8f8', borderRadius: 10, overflow: 'hidden', cursor: dragging ? 'grabbing' : 'grab' }}
          onMouseDown={this.onDragStart}
          onMouseMove={this.onDragMove}
          onMouseUp={this.onDragEnd}
          onMouseLeave={this.onDragEnd}
          onTouchStart={this.onDragStart}
          onTouchMove={this.onDragMove}
          onTouchEnd={this.onDragEnd}
        >
          <img
            src={`${API_BASE}${imageUrls[current]}`}
            alt={`View ${current + 1}`}
            draggable={false}
            style={{ width: '100%', maxHeight: 460, objectFit: 'contain', display: 'block', ...imageStyle }}
          />

          {/* Arrows */}
          {imageUrls.length > 1 && <>
            <button onClick={this.prev} style={arrowBtn('left')}>&#8249;</button>
            <button onClick={this.next} style={arrowBtn('right')}>&#8250;</button>
          </>}

          {/* 360 badge */}
          {imageUrls.length > 1 && (
            <div style={{ position: 'absolute', top: 10, right: 10, background: 'rgba(0,0,0,0.55)', color: '#fff', fontSize: 11, padding: '3px 9px', borderRadius: 20, pointerEvents: 'none' }}>
              {current + 1} / {imageUrls.length}
            </div>
          )}

          {/* Drag hint */}
          {imageUrls.length > 1 && (
            <div style={{ position: 'absolute', bottom: 10, left: '50%', transform: 'translateX(-50%)', background: 'rgba(0,0,0,0.4)', color: '#fff', fontSize: 11, padding: '3px 10px', borderRadius: 20, pointerEvents: 'none' }}>
              &#8596; drag to rotate
            </div>
          )}
        </div>

        {/* Thumbnails */}
        {imageUrls.length > 1 && (
          <div style={{ display: 'flex', gap: 8, marginTop: 12, overflowX: 'auto', paddingBottom: 4 }}>
            {imageUrls.map((url, i) => (
              <img
                key={i}
                src={`${API_BASE}${url}`}
                alt={`View ${i + 1}`}
                onClick={() => this.setState({ current: i, autoRotate: false })}
                style={{
                  width: 70, height: 70, objectFit: 'cover', borderRadius: 6,
                  cursor: 'pointer', flexShrink: 0,
                  border: i === current ? '2px solid #222' : '2px solid transparent',
                  opacity: i === current ? 1 : 0.6,
                  transition: 'opacity 0.2s, border 0.2s',
                }}
              />
            ))}
          </div>
        )}

        {/* Auto-rotate button */}
        {imageUrls.length > 1 && (
          <div style={{ marginTop: 10, textAlign: 'center' }}>
            <button
              onClick={this.toggleAutoRotate}
              style={{
                padding: '6px 20px', borderRadius: 20, fontSize: 13, cursor: 'pointer',
                border: '1px solid #ccc',
                background: autoRotate ? '#222' : '#fff',
                color: autoRotate ? '#fff' : '#333',
                transition: 'all 0.2s',
              }}
            >
              {autoRotate ? '⏹ Stop rotation' : '▶ Auto 360°'}
            </button>
          </div>
        )}
      </div>
    )
  }
}

function arrowBtn(side) {
  return {
    position: 'absolute', top: '50%', [side]: 10,
    transform: 'translateY(-50%)',
    background: 'rgba(0,0,0,0.45)', color: '#fff',
    border: 'none', borderRadius: '50%',
    width: 40, height: 40, fontSize: 24,
    cursor: 'pointer', zIndex: 1,
    display: 'flex', alignItems: 'center', justifyContent: 'center',
    lineHeight: 1,
  }
}

export default Carousel360
