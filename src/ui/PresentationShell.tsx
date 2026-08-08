import React from 'react'
import { useExperienceStore } from '../state/useExperienceStore'

interface PresentationShellProps {
  onEnterEditor: () => void
}

export default function PresentationShell({ onEnterEditor }: PresentationShellProps) {
  const stage = useExperienceStore((state) => state.stage)
  const navigate = useExperienceStore((state) => state.navigate)
  const transition = useExperienceStore((state) => state.transition)

  const isTransitioning = transition !== null

  return (
    <div className="presentation-shell" style={{
      position: 'absolute',
      inset: 0,
      pointerEvents: 'none',
      zIndex: 100,
      display: 'flex',
      flexDirection: 'column',
      justifyContent: 'space-between',
      padding: '40px'
    }}>
      <header style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start' }}>
        <div className="ps-brand" style={{
          color: '#fff',
          fontFamily: 'Inter, system-ui, sans-serif',
          pointerEvents: 'auto'
        }}>
          <h1 style={{ margin: 0, fontSize: '24px', fontWeight: 600, letterSpacing: '-0.5px' }}>VMC Spatial</h1>
          <p style={{ margin: '4px 0 0', fontSize: '14px', opacity: 0.6 }}>Digital Twin Architecture</p>
        </div>
        
        <nav style={{ pointerEvents: 'auto', display: 'flex', gap: '16px' }}>
          <button 
            onClick={() => navigate('exterior')}
            disabled={isTransitioning || stage === 'exterior'}
            style={{ background: 'none', border: 'none', color: '#fff', opacity: stage === 'exterior' ? 1 : 0.5, cursor: 'pointer', fontFamily: 'Inter, sans-serif', fontSize: '14px' }}
          >
            Torre
          </button>
          <button 
            onClick={() => navigate('floor16')}
            disabled={isTransitioning || stage === 'floor16'}
            style={{ background: 'none', border: 'none', color: '#fff', opacity: stage === 'floor16' ? 1 : 0.5, cursor: 'pointer', fontFamily: 'Inter, sans-serif', fontSize: '14px' }}
          >
            Piso 16
          </button>
          <button 
            onClick={() => navigate('interior')}
            disabled={isTransitioning || stage === 'interior'}
            style={{ background: 'none', border: 'none', color: '#fff', opacity: stage === 'interior' ? 1 : 0.5, cursor: 'pointer', fontFamily: 'Inter, sans-serif', fontSize: '14px' }}
          >
            Interior
          </button>
          <div style={{ width: '1px', background: 'rgba(255,255,255,0.2)', margin: '0 8px' }} />
          <button 
            onClick={onEnterEditor}
            style={{ background: 'rgba(255,255,255,0.1)', border: '1px solid rgba(255,255,255,0.2)', color: '#fff', borderRadius: '4px', padding: '4px 12px', cursor: 'pointer', fontFamily: 'Inter, sans-serif', fontSize: '14px' }}
          >
            Editor
          </button>
        </nav>
      </header>

      {stage === 'floor16' && !isTransitioning && (
        <footer style={{
          alignSelf: 'center',
          pointerEvents: 'auto',
          background: 'rgba(0,0,0,0.4)',
          backdropFilter: 'blur(12px)',
          WebkitBackdropFilter: 'blur(12px)',
          border: '1px solid rgba(255,255,255,0.1)',
          padding: '12px 24px',
          borderRadius: '100px',
          display: 'flex',
          gap: '24px',
          fontFamily: 'Inter, sans-serif',
          color: '#fff',
          fontSize: '13px'
        }}>
          <button style={{ background: 'none', border: 'none', color: '#fff', cursor: 'pointer', opacity: 0.8 }}>Rotar</button>
          <button style={{ background: 'none', border: 'none', color: '#fff', cursor: 'pointer', opacity: 0.8 }}>Zoom</button>
          <button style={{ background: 'none', border: 'none', color: '#fff', cursor: 'pointer', opacity: 0.8 }}>Layers</button>
        </footer>
      )}
    </div>
  )
}
