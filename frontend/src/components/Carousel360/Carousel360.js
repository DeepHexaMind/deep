// frontend/src/components/Carousel360/Carousel360.js
import React, { Component } from 'react'
import { API_BASE } from '../../api'

class Carousel360 extends Component {
  constructor(props) {
    super(props)
    this.state = {
      current: 0,
      autoRotate: false,
    }
    this.intervalRef = null
  }

  componentDidUpdate(prevProps, prevState) {
    const { imageUrls = [] } = this.props
    const { autoRotate } = this.state

    if (prevState.autoRotate !== autoRotate) {
      clearInterval(this.intervalRef)
      if (autoRotate && imageUrls.length > 1) {
        this.intervalRef = setInterval(() => {
          this.setState((s) => ({ current: (s.current + 1) % imageUrls.length }))
        }, 800)
      }
    }
  }

  componentWillUnmount() {
    clearInterval(this.intervalRef)
  }

  prev = () => {
    const { imageUrls = [] } = this.props
    this.setState((s) => ({ current: (s.current - 1 + imageUrls.length) % imageUrls.length }))
  }

  next = () => {
    const { imageUrls = [] } = this.props
    this.setState((s) => ({ current: (s.current + 1) % imageUrls.length }))
  }

  toggleAutoRotate = () => {
    this.setState((s) => ({ autoRotate: !s.autoRotate }))
  }

  render() {
    const { imageUrls = [] } = this.props
    const { current, autoRotate } = this.state

    if (!imageUrls.length) return null

    return (
      <div style={{ position: 'relative', userSelect: 'none' }}>
        <img
          src={`${API_BASE}${imageUrls[current]}`}
          alt={`Product view ${current + 1}`}
          style={{ width: '100%', maxHeight: 500, objectFit: 'contain', borderRadius: 8, background: '#f8f8f8' }}
        />
        {imageUrls.length > 1 && (
          <>
            <button onClick={this.prev} style={arrowStyle('left')}>‹</button>
            <button onClick={this.next} style={arrowStyle('right')}>›</button>
            <div style={{ textAlign: 'center', marginTop: 10, display: 'flex', gap: 8, justifyContent: 'center', alignItems: 'center' }}>
              {imageUrls.map((_, i) => (
                <span
                  key={i}
                  onClick={() => this.setState({ current: i })}
                  style={{
                    width: 8, height: 8, borderRadius: '50%', cursor: 'pointer', display: 'inline-block',
                    background: i === current ? '#333' : '#ccc',
                  }}
                />
              ))}
              <button
                onClick={this.toggleAutoRotate}
                style={{
                  marginLeft: 8, fontSize: 12, padding: '2px 10px', borderRadius: 20,
                  border: '1px solid #ccc', cursor: 'pointer',
                  background: autoRotate ? '#333' : '#fff',
                  color: autoRotate ? '#fff' : '#333',
                }}
              >
                {autoRotate ? '⏹ Stop' : '▶ 360°'}
              </button>
            </div>
          </>
        )}
      </div>
    )
  }
}

function arrowStyle(side) {
  return {
    position: 'absolute', top: '50%', [side]: 10, transform: 'translateY(-50%)',
    background: 'rgba(0,0,0,0.4)', color: '#fff', border: 'none', borderRadius: '50%',
    width: 38, height: 38, fontSize: 22, cursor: 'pointer',
    display: 'flex', alignItems: 'center', justifyContent: 'center', zIndex: 1,
  }
}

export default Carousel360
