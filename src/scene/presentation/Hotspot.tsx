import React, { useState } from 'react'
import { Html } from '@react-three/drei'
import { useExperienceStore } from '../../state/useExperienceStore'

interface HotspotProps {
  position: [number, number, number]
  title: string
  description: string
}

export default function Hotspot({ position, title, description }: HotspotProps) {
  const [hovered, setHovered] = useState(false)
  const stage = useExperienceStore((state) => state.stage)
  const isTransitioning = useExperienceStore((state) => state.transition !== null)

  if (stage !== 'floor16' || isTransitioning) return null

  return (
    <group position={position}>
      <Html center zIndexRange={[100, 0]} occlude="blending">
        <div
          className={`hotspot ${hovered ? 'hotspot--hovered' : ''}`}
          onPointerEnter={() => setHovered(true)}
          onPointerLeave={() => setHovered(false)}
          style={{
            background: hovered ? 'rgba(255, 255, 255, 0.95)' : 'rgba(10, 15, 25, 0.85)',
            backdropFilter: 'blur(8px)',
            WebkitBackdropFilter: 'blur(8px)',
            border: `1px solid ${hovered ? 'rgba(0, 0, 0, 0.1)' : 'rgba(255, 255, 255, 0.2)'}`,
            borderRadius: '8px',
            padding: '12px 16px',
            color: hovered ? '#000' : '#fff',
            fontFamily: 'Inter, system-ui, sans-serif',
            cursor: 'pointer',
            transition: 'all 0.3s cubic-bezier(0.25, 1, 0.5, 1)',
            transform: hovered ? 'scale(1.05) translateY(-5px)' : 'scale(1) translateY(0)',
            boxShadow: hovered ? '0 10px 20px rgba(0,0,0,0.15)' : '0 4px 12px rgba(0,0,0,0.2)',
            minWidth: '140px',
            pointerEvents: 'auto',
          }}
        >
          <div style={{
            width: '8px',
            height: '8px',
            borderRadius: '50%',
            background: hovered ? '#000' : '#fff',
            position: 'absolute',
            bottom: '-4px',
            left: '50%',
            transform: 'translateX(-50%)',
            transition: 'background 0.3s'
          }} />
          <h3 style={{ margin: '0 0 4px', fontSize: '13px', fontWeight: 600, letterSpacing: '-0.2px' }}>{title}</h3>
          <p style={{ margin: 0, fontSize: '11px', opacity: 0.8, lineHeight: 1.4 }}>{description}</p>
        </div>
      </Html>
    </group>
  )
}
