// frontend/src/components/AudioPlayer/AudioPlayer.js
import React, { Component, createRef } from 'react'
import { API_BASE } from '../../api'

class AudioPlayer extends Component {
  constructor(props) {
    super(props)
    this.state = { playing: false }
    this.audioRef = createRef()
  }

  toggle = () => {
    const audio = this.audioRef.current
    if (this.state.playing) {
      audio.pause()
      this.setState({ playing: false })
    } else {
      audio.play()
      this.setState({ playing: true })
    }
  }

  onEnded = () => {
    this.setState({ playing: false })
  }

  render() {
    const { audioUrl } = this.props
    if (!audioUrl) return null

    const { playing } = this.state

    return (
      <div style={{ display: 'flex', alignItems: 'center', gap: 12, padding: '10px 0' }}>
        <audio ref={this.audioRef} src={`${API_BASE}${audioUrl}`} onEnded={this.onEnded} />
        <button
          onClick={this.toggle}
          aria-label={playing ? 'Mettre en pause' : 'Lire la description'}
          style={{
            background: '#222', color: '#fff', border: 'none', borderRadius: '50%',
            width: 44, height: 44, fontSize: 18, cursor: 'pointer', display: 'flex',
            alignItems: 'center', justifyContent: 'center',
          }}
        >
          {playing ? '⏸' : '▶'}
        </button>
        <span style={{ fontSize: 13, color: '#666' }}>
          {playing ? 'Lecture en cours...' : 'Écouter la description du produit'}
        </span>
      </div>
    )
  }
}

export default AudioPlayer
