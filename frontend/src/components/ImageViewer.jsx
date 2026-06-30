import { useRef, useState, useEffect, useCallback } from 'react'

import SvgHighlightOverlay from './SvgHighlightOverlay'

const BOX_COORD_MAX = 1000

function clamp(value, min, max) {
  return Math.min(max, Math.max(min, value))
}

function getOverlayRect(box, naturalSize) {
  if (!Array.isArray(box) || box.length !== 4) return null
  if (!naturalSize?.w || !naturalSize?.h) return null

  const values = box.map(Number)
  if (values.some(value => !Number.isFinite(value))) return null

  const scaled = Math.max(...values) <= 1
    ? values.map(value => value * BOX_COORD_MAX)
    : values

  const [y1, x1, y2, x2] = scaled.map(value => clamp(value, 0, BOX_COORD_MAX))
  if (y2 <= y1 || x2 <= x1) return null

  const width = naturalSize.w
  const height = naturalSize.h
  const left = (x1 / BOX_COORD_MAX) * width
  const top = (y1 / BOX_COORD_MAX) * height
  const right = (x2 / BOX_COORD_MAX) * width
  const bottom = (y2 / BOX_COORD_MAX) * height

  return {
    left,
    top,
    width: Math.max(1, right - left),
    height: Math.max(1, bottom - top),
    right,
    bottom,
  }
}

export default function ImageViewer({
  src,
  isPdf,
  isTab = false,
  highlights = [],
  focusBox = null,
  imageNaturalSize = null,
  overlay = null,
  activeId = null,
  onSelect = null,
  debugMode = false,
}) {
  const vpRef = useRef(null)
  const imgRef = useRef(null)
  const drag = useRef(null)
  const [zoom, setZoom] = useState(1)
  const [pan, setPan] = useState({ x: 0, y: 0 })
  const [ready, setReady] = useState(false)
  const [hovered, setHovered] = useState(false)
  const [naturalSize, setNaturalSize] = useState(null)

  const zoomPct = Math.round(zoom * 100)
  const overlaySize = imageNaturalSize || naturalSize

  const clampPan = useCallback((z, px, py) => {
    const vp = vpRef.current
    const img = imgRef.current
    if (!vp || !img) return { x: px, y: py }

    const vw = vp.clientWidth
    const vh = vp.clientHeight
    const iw = img.naturalWidth * z
    const ih = img.naturalHeight * z
    const maxX = Math.max(0, (iw - vw) / 2)
    const maxY = Math.max(0, (ih - vh) / 2)

    return {
      x: Math.min(maxX, Math.max(-maxX, px)),
      y: Math.min(maxY, Math.max(-maxY, py)),
    }
  }, [])

  const handleWheel = useCallback(event => {
    event.preventDefault()
    const factor = event.deltaY < 0 ? 1.12 : 0.9

    setZoom(currentZoom => {
      const nextZoom = Math.min(8, Math.max(0.2, currentZoom * factor))
      setPan(currentPan => clampPan(nextZoom, currentPan.x, currentPan.y))
      return nextZoom
    })
  }, [clampPan])

  const handleMouseDown = useCallback(event => {
    drag.current = { startX: event.clientX - pan.x, startY: event.clientY - pan.y }
  }, [pan])

  const handleMouseMove = useCallback(event => {
    if (!drag.current) return

    setPan(clampPan(
      zoom,
      event.clientX - drag.current.startX,
      event.clientY - drag.current.startY,
    ))
  }, [zoom, clampPan])

  const handleMouseUp = useCallback(() => {
    drag.current = null
  }, [])

  const fitToScreen = useCallback(() => {
    setReady(true)

    const vp = vpRef.current
    const img = imgRef.current
    if (!vp || !img) return

    const vw = vp.clientWidth
    const vh = vp.clientHeight
    const iw = img.naturalWidth
    const ih = img.naturalHeight

    setNaturalSize({ w: iw, h: ih })

    const nextZoom = Math.min((vw - 40) / iw, (vh - 40) / ih)
    setZoom(nextZoom)
    setPan({ x: 0, y: 0 })
  }, [])

  const focusOnBox = useCallback((box, maxZoom = 2.55) => {
    const vp = vpRef.current
    const img = imgRef.current
    if (!vp || !img || !box || box.length !== 4) return

    const vw = vp.clientWidth
    const vh = vp.clientHeight
    const iw = img.naturalWidth
    const ih = img.naturalHeight
    const rect = getOverlayRect(box, { w: iw, h: ih })
    if (!rect) return

    const centerX = rect.left + (rect.width / 2)
    const centerY = rect.top + (rect.height / 2)
    const fitZoom = Math.min((vw - 40) / iw, (vh - 40) / ih)
    const contextWidth = Math.max(rect.width * 1.9, 160)
    const contextHeight = Math.max(rect.height * 1.9, 130)
    const focusZoom = Math.min(
      maxZoom,
      Math.max(
        fitZoom * 1.18,
        Math.min((vw * 0.74) / contextWidth, (vh * 0.74) / contextHeight),
      ),
    )
    const panX = -((centerX - (iw / 2)) * focusZoom)
    const panY = -((centerY - (ih / 2)) * focusZoom)

    setZoom(focusZoom)
    setPan(clampPan(focusZoom, panX, panY))
  }, [clampPan])

  const resetView = () => {
    setZoom(1)
    setPan({ x: 0, y: 0 })
  }

  useEffect(() => {
    const vp = vpRef.current
    if (!vp) return undefined

    vp.addEventListener('wheel', handleWheel, { passive: false })
    return () => vp.removeEventListener('wheel', handleWheel)
  }, [handleWheel])

  useEffect(() => {
    setReady(false)
  }, [src])

  useEffect(() => {
    if (!ready || !focusBox) return
    focusOnBox(focusBox)
  }, [ready, focusBox, focusOnBox])

  const panelStyle = {
    display: 'flex',
    flexDirection: 'column',
    background: 'var(--panel-hi)',
    borderRight: '1px solid var(--border)',
    width: isTab ? '100%' : '380px',
    flexShrink: isTab ? 1 : 0,
    minHeight: 0,
    flex: isTab ? 1 : undefined,
  }

  const headerStyle = {
    display: 'flex',
    alignItems: 'center',
    justifyContent: 'space-between',
    padding: '8px 12px',
    borderBottom: '1px solid var(--border)',
    background: 'var(--panel-hi)',
    flexShrink: 0,
  }

  const titleStyle = {
    fontFamily: 'var(--mono)',
    fontSize: '13px',
    letterSpacing: '0.12em',
    textTransform: 'uppercase',
    color: 'var(--text-dim)',
  }

  if (isPdf && !src) {
    return (
      <div style={panelStyle}>
        <div style={headerStyle}>
          <span style={titleStyle}>Drawing Preview</span>
        </div>
        <div style={{ flex: 1, display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', gap: '10px' }}>
          <svg width="36" height="44" viewBox="0 0 36 44" fill="none" stroke="var(--border-hi)" strokeWidth="1.2">
            <rect x="2" y="2" width="26" height="34" rx="1" />
            <line x1="7" y1="12" x2="21" y2="12" />
            <line x1="7" y1="18" x2="21" y2="18" />
            <line x1="7" y1="24" x2="15" y2="24" />
            <line x1="26" y1="22" x2="34" y2="22" />
            <line x1="30" y1="18" x2="30" y2="26" />
          </svg>
          <p style={{ fontFamily: 'var(--mono)', fontSize: '14px', color: 'var(--text-dim)', letterSpacing: '0.06em', lineHeight: 1.8, textAlign: 'center' }}>
            PDF - preview not available
            <br />
            Analysis results shown in tabs to the right
          </p>
        </div>
      </div>
    )
  }

  if (!src) return null

  return (
    <div style={panelStyle}>
      <div style={headerStyle}>
        <span style={titleStyle}>Drawing Preview</span>
        <div style={{ display: 'flex', gap: '6px' }}>
          {[
            ['-', () => setZoom(currentZoom => Math.max(0.1, currentZoom * 0.8))],
            ['Reset', resetView],
            ['FIT', fitToScreen],
            ['+', () => setZoom(currentZoom => Math.min(10, currentZoom * 1.25))],
          ].map(([label, fn]) => (
            <button
              key={label}
              onClick={fn}
              style={{ background: 'none', border: '1px solid var(--border)', borderRadius: '3px', color: 'var(--text-dim)', fontFamily: 'var(--mono)', fontSize: '11px', fontWeight: 600, padding: '2px 8px', cursor: 'pointer', transition: 'all 0.1s' }}
              onMouseEnter={event => { event.currentTarget.style.borderColor = 'var(--text-mid)' }}
              onMouseLeave={event => { event.currentTarget.style.borderColor = 'var(--border)' }}
            >
              {label}
            </button>
          ))}
        </div>
      </div>

      <div
        ref={vpRef}
        onMouseDown={handleMouseDown}
        onMouseMove={handleMouseMove}
        onMouseUp={handleMouseUp}
        onMouseLeave={() => { handleMouseUp(); setHovered(false) }}
        onMouseEnter={() => setHovered(true)}
        style={{ flex: 1, overflow: 'hidden', cursor: drag.current ? 'grabbing' : 'grab', position: 'relative', background: 'var(--panel-hi)', userSelect: 'none' }}
      >
        <div
          style={{
            position: 'absolute',
            top: '50%',
            left: '50%',
            transform: `translate(calc(-50% + ${pan.x}px), calc(-50% + ${pan.y}px)) scale(${zoom})`,
            transformOrigin: 'center',
            transition: drag.current ? 'none' : 'transform 0.05s',
          }}
        >
          <div
            style={{
              position: 'relative',
              width: overlaySize?.w ? `${overlaySize.w}px` : undefined,
              height: overlaySize?.h ? `${overlaySize.h}px` : undefined,
            }}
          >
            <img
              ref={imgRef}
              src={src}
              alt="CAD Drawing"
              onLoad={fitToScreen}
              draggable={false}
              style={{
                maxWidth: 'none',
                display: 'block',
                width: overlaySize?.w ? `${overlaySize.w}px` : 'auto',
                height: overlaySize?.h ? `${overlaySize.h}px` : 'auto',
              }}
            />

            {ready && overlaySize && (
              <SvgHighlightOverlay
                highlights={highlights}
                naturalSize={overlaySize}
                activeId={activeId}
                onSelect={onSelect}
                debugMode={debugMode}
              />
            )}

            {ready && overlaySize && overlay}
          </div>
        </div>

        {!ready && (
          <div style={{ position: 'absolute', inset: 0, display: 'flex', alignItems: 'center', justifyContent: 'center', background: 'var(--panel-hi)' }}>
            <span style={{ fontFamily: 'var(--mono)', fontSize: '14px', color: 'var(--text-dim)', letterSpacing: '0.1em' }}>LOADING...</span>
          </div>
        )}

        {ready && (
          <div style={{ position: 'absolute', top: '8px', right: '8px', fontFamily: 'var(--mono)', fontSize: '13px', color: '#fff', background: 'rgba(0,0,0,0.55)', padding: '2px 7px', borderRadius: '3px', pointerEvents: 'none' }}>
            {zoomPct}%
          </div>
        )}

        {ready && hovered && (
          <div style={{ position: 'absolute', bottom: '8px', left: '50%', transform: 'translateX(-50%)', fontFamily: 'var(--mono)', fontSize: '13px', color: '#fff', background: 'rgba(0,0,0,0.55)', padding: '3px 10px', borderRadius: '12px', pointerEvents: 'none', whiteSpace: 'nowrap', letterSpacing: '0.04em' }}>
            Scroll to zoom | Drag to pan
          </div>
        )}
      </div>
    </div>
  )
}
