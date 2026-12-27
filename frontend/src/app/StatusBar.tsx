/** La línea de estado bajo Nova: qué hace, qué siente, y los botones de cámara, micrófono y vistas. */

import type { ReactNode } from 'react'
import type { Activity, EmotionBlend } from '@/character/emotions'
import { describeBlend } from '@/character/emotions'
import type { ListenState } from '@/connection/protocol'
import { LISTEN_LABELS, STATUS } from '@/app/display'

// Estilo de los botones redondos de la barra.
const PILL = 'rounded-full border border-line px-3 py-1 font-pixel text-sm text-cream outline-none hover:bg-panel focus-visible:border-glow disabled:opacity-40'

/** La cámara, tal como la ve la barra. */
type CameraControl = { active: boolean; waitingForPermission: boolean; toggle: () => Promise<void> }

/** Propiedades de {@link ListenButton}. */
type ListenProps = { listenEnabled: boolean; listenState: ListenState; onToggle: () => void }

/**
 * Enciende o apaga el micrófono del servidor y dice en qué va la escucha.
 *
 * @param props - Si está encendido, en qué va y cómo cambiarlo.
 * @returns El botón.
 */
export function ListenButton({ listenEnabled, listenState, onToggle }: ListenProps) {
  return (
    <button
      type="button"
      onClick={onToggle}
      aria-pressed={listenEnabled}
      className={`flex items-center gap-2 rounded-full border px-3 py-1 font-pixel text-sm outline-none focus-visible:border-glow ${
        listenEnabled ? 'border-glow text-cream' : 'border-line text-muted hover:bg-panel'
      }`}
    >
      {/* El punto indica que el micrófono está abierto */}
      {listenEnabled && <span className="size-2 rounded-full bg-glow" aria-hidden />}
      {LISTEN_LABELS[listenState]}
    </button>
  )
}

/**
 * La cámara empieza apagada y siempre se ve cuando está encendida.
 *
 * @param props - La cámara.
 * @returns El botón.
 */
function CameraButton({ camera }: { camera: CameraControl }) {
  return (
    <button
      type="button"
      onClick={() => void camera.toggle()}
      disabled={camera.waitingForPermission}
      aria-pressed={camera.active}
      className={`flex items-center gap-2 rounded-full border px-3 py-1 font-pixel text-sm outline-none focus-visible:border-glow disabled:opacity-60 ${
        camera.active ? 'border-alert text-alert' : 'border-line text-cream hover:bg-panel'
      }`}
    >
      {camera.active && <span className="size-2 rounded-full bg-alert" aria-hidden />}
      {camera.active ? 'Apagar cámara' : camera.waitingForPermission ? 'Esperando permiso…' : 'Cámara'}
    </button>
  )
}

/** Propiedades de {@link StatusBar}. */
type Props = {
  connected: boolean
  busy: boolean
  activity: Activity
  blend: EmotionBlend
  camera: CameraControl
  // El botón del micrófono, solo si el servidor tiene micrófono propio.
  listenButton: ReactNode
  onOpenBrain: () => void
  onOpenVisual: () => void
  onOpenUsage: () => void
  onCalm: () => void
}

/**
 * Muestra qué hace y qué siente Nova, con los botones de la cámara, el micrófono y las vistas.
 *
 * @param props - Conexión, actividad, emociones, cámara, micrófono y qué hacer con cada botón.
 * @returns La barra.
 */
export function StatusBar({ connected, busy, activity, blend, camera, listenButton, onOpenBrain, onOpenVisual, onOpenUsage, onCalm }: Props) {
  return (
    <div className="mt-1 flex flex-wrap items-center justify-center gap-x-3 gap-y-1">
      <p role="status" className="flex items-center gap-2 font-pixel text-base text-muted">
        <span className={`size-2 rounded-full ${connected ? 'bg-glow' : 'bg-line'}`} aria-hidden />
        {connected ? [STATUS[activity], describeBlend(blend)].filter(Boolean).join(' · ') : 'Conectando con el servidor…'}
      </p>
      <CameraButton camera={camera} />
      {/* Enciende o apaga el micrófono del servidor; en la web se dicta con el navegador */}
      {listenButton}
      {/* Abre la vista de su memoria */}
      <button type="button" onClick={onOpenBrain} disabled={!connected} className={PILL}>
        Cerebro
      </button>
      {/* Abre lo que Nova ha notado de cómo te ves */}
      <button type="button" onClick={onOpenVisual} disabled={!connected} className={PILL}>
        Cómo te ve
      </button>
      {/* Abre la vista de gastos de las APIs */}
      <button type="button" onClick={onOpenUsage} disabled={!connected} className={PILL}>
        Gastos
      </button>
      {/* Solo aparece si siente algo; durante una respuesta queda desactivado */}
      {connected && blend.length > 0 && (
        <button type="button" onClick={onCalm} disabled={busy} className={PILL}>
          Calmar
        </button>
      )}
    </div>
  )
}
