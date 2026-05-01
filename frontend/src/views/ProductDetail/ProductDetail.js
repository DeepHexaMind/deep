// frontend/src/views/ProductDetail/ProductDetail.js
import React, { Component } from 'react'
import Carousel360 from '../../components/Carousel360'
import AudioPlayer from '../../components/AudioPlayer'
import SimilarProducts from '../../components/SimilarProducts'
import { apiFetch } from '../../api'

class ProductDetail extends Component {
  constructor(props) {
    super(props)
    this.state = {
      product: null,
      similar: [],
      loading: true,
      error: '',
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
    this.setState({ loading: true, error: '' })
    Promise.all([
      apiFetch(`/api/products/${id}`),
      apiFetch(`/api/products/${id}/similar`),
    ])
      .then(([product, similar]) => this.setState({ product, similar, loading: false }))
      .catch((e) => this.setState({ error: e.message, loading: false }))
  }

  render() {
    const { product, similar, loading, error } = this.state

    if (loading) return <div style={{ padding: 60, textAlign: 'center', color: '#999' }}>Loading...</div>
    if (error)   return <div style={{ padding: 60, textAlign: 'center', color: 'red' }}>{error}</div>
    if (!product) return null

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
          </div>
        </div>
        <SimilarProducts products={similar} />
      </div>
    )
  }
}

export default ProductDetail
