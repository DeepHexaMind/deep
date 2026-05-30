import React, { Component } from 'react'
import Carousel360 from '../../components/Carousel360'
import AudioPlayer from '../../components/AudioPlayer'
import SimilarProducts from '../../components/SimilarProducts'
import RecoPack from '../../components/RecoPack/RecoPack'
import { recordProductView } from '../../services/recoPackApi'
import MorphoQuiz from '../../components/MorphoQuiz/MorphoQuiz'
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
      selectedColor: '',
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
      .then(([product, similar]) => {
        recordProductView(id)
        const colors = this.getProductColors(product)
        this.setState({
          product,
          similar,
          loading: false,
          selectedColor: colors[0] || '',
        })
      })
      .catch((e) => this.setState({ error: e.message, loading: false }))
  }

  getProductColors(product) {
    if (!product?.tags?.length) return []
    const colors = product.tags
      .filter((t) => String(t).startsWith('color:'))
      .map((t) => String(t).replace('color:', '').trim())
      .filter(Boolean)
    return [...new Set(colors)]
  }

  getVisibleTags(product) {
    if (!product?.tags?.length) return []
    return product.tags.filter((t) => !String(t).startsWith('color:'))
  }

  getColorChipStyle(color) {
    const palette = {
      red: '#dc3545', blue: '#0d6efd', green: '#198754',
      black: '#111111', white: '#ffffff', gray: '#6c757d',
      grey: '#6c757d', yellow: '#ffc107', orange: '#fd7e14',
      purple: '#6f42c1', pink: '#d63384', brown: '#8b5e3c',
      beige: '#d2b48c', navy: '#1f3a8a',
    }
    return palette[(color || '').toLowerCase()] || '#adb5bd'
  }

  render() {
    const { product, similar, loading, error, selectedColor, tryOnOpen } = this.state

    if (loading) return <div style={{ padding: 60, textAlign: 'center', color: '#999' }}>Chargement...</div>
    if (error)   return <div style={{ padding: 60, textAlign: 'center', color: 'red' }}>{error}</div>
    if (!product) return null

    const colorOptions = this.getProductColors(product)
    const visibleTags = this.getVisibleTags(product)

    return (
      <div style={{ maxWidth: 960, margin: '0 auto', padding: '40px 20px' }}>
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 48 }}>
          <Carousel360 imageUrls={product.image_urls} />
          <div>
            <p style={{ color: '#999', textTransform: 'uppercase', fontSize: 11, letterSpacing: 1, marginBottom: 6 }}>{product.category}</p>
            <h1 style={{ fontSize: 26, fontWeight: 700, marginBottom: 10 }}>{product.name}</h1>
            <p style={{ fontSize: 24, fontWeight: 600, marginBottom: 16 }}>{Number(product.price).toFixed(2)} TND</p>
            {colorOptions.length > 0 && (
              <div style={{ marginBottom: 16 }}>
                <p style={{ marginBottom: 8, fontSize: 13, color: '#555' }}>
                  Couleurs : <strong>{selectedColor || colorOptions[0]}</strong>
                </p>
                <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
                  {colorOptions.map((color) => {
                    const isActive = selectedColor === color
                    return (
                      <button
                        key={color}
                        onClick={() => this.setState({ selectedColor: color })}
                        title={color}
                        style={{
                          width: 28, height: 28, borderRadius: '50%',
                          border: isActive ? '3px solid #111' : '1px solid #ced4da',
                          background: this.getColorChipStyle(color),
                          cursor: 'pointer',
                        }}
                      />
                    )
                  })}
                </div>
              </div>
            )}
            {visibleTags.length > 0 && (
              <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap', marginBottom: 16 }}>
                {visibleTags.map((tag) => (
                  <span key={tag} style={{ background: '#f0f0f0', borderRadius: 20, padding: '3px 12px', fontSize: 12 }}>{tag}</span>
                ))}
              </div>
            )}
            <AudioPlayer audioUrl={product.audio_url} />
            {product.description && (
              <p style={{ lineHeight: 1.8, color: '#444', marginTop: 16, fontSize: 15 }}>{product.description}</p>
            )}
            {product.try_on_image && (
              <button
                onClick={() => this.setState({ tryOnOpen: true })}
                style={{
                  marginTop: 24, padding: '12px 32px',
                  background: '#111', color: '#fff',
                  border: 'none', borderRadius: 8,
                  fontSize: 15, fontWeight: 600, cursor: 'pointer',
                  display: 'flex', alignItems: 'center', gap: 8,
                }}
              >
                👓 Essayer
              </button>
            )}
          </div>
        </div>
        <section
          aria-labelledby="morpho-fit-heading"
          style={{ marginTop: 48, paddingTop: 40, borderTop: '1px solid #e7e5e4' }}
        >
          <h2
            id="morpho-fit-heading"
            style={{
              position: 'absolute', width: 1, height: 1, padding: 0,
              margin: -1, overflow: 'hidden', clip: 'rect(0,0,0,0)',
              whiteSpace: 'nowrap', border: 0,
            }}
          >
            Fit finder — photo or quiz
          </h2>
          <MorphoQuiz />
        </section>

        <section
          aria-label="Complete this look"
          style={{ marginTop: 40, paddingTop: 36, borderTop: '1px solid #e7e5e4' }}
        >
          <RecoPack
            currentProductId={product.id}
            requireMorphoFirst
            subtitle="Pieces our AI stylist hand-picked to complete this look — matched on visual coherence, occasion, color harmony and your morphology (after Step 1)."
          />
        </section>

        {similar && similar.length > 0 && (
          <section
            aria-label="Similar products"
            style={{ marginTop: 40, paddingTop: 36, borderTop: '1px solid #e7e5e4' }}
          >
            <SimilarProducts products={similar} />
          </section>
        )}
        {tryOnOpen && (
          <GlassesTryOn
            glassesImageUrl={product.try_on_image}
            productName={product.name}
            onClose={() => this.setState({ tryOnOpen: false })}
          />
        )}
      </div>
    )
  }
}

export default ProductDetail
