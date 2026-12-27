/** Vista del cerebro de Nova: sus recuerdos como neuronas en 3D que se encienden al recordarlos. */

import { useMemo, useRef, useState } from 'react'
import { useEscapeToClose } from '@/app/useEscapeToClose'
import type { Brain, BrainMemory, Recall } from '@/connection/protocol'
import { useBrainScene } from '@/brain/useBrainScene'
import { MemoryList } from '@/brain/MemoryList'
import { describeBlend, type EmotionBlend } from '@/character/emotions'

/** Cuánto puede moverse el cursor en un clic; si se mueve más, fue un arrastre para girar. */
const CLICK_TOLERANCE_PX = 5


/** Propiedades de {@link BrainView}. */
type Props = {
  brain: Brain | null
  recall: Recall | null
  mood: EmotionBlend
  onForget: (memoryId: number) => void
  onClose: () => void
}

/**
 * Muestra la memoria de Nova a pantalla completa.
 *
 * @param props - Datos del cerebro, último recuerdo evocado, ánimo actual y acciones.
 * @returns La vista del cerebro.
 */
export function BrainView({ brain, recall, mood, onForget, onClose }: Props) {
  const pressedAt = useRef<{ x: number; y: number } | null>(null)
  const [selected, setSelected] = useState<number | null>(null)
  const [hovered, setHovered] = useState<BrainMemory | null>(null)
  const [confirming, setConfirming] = useState<number | null>(null)

  const memories = useMemo(
    () => [...(brain?.memories ?? [])].sort((a, b) => b.created_at - a.created_at),
    [brain],
  )

  // Esc cierra esta vista, en lugar de interrumpir a Nova.
  useEscapeToClose(onClose)

  const { stage, labels, scene, webglFailed } = useBrainScene({ brain, recall, selected })

  const feeling = describeBlend(mood)

  return (
    <section
      aria-label="Cerebro de Nova"
      className="fixed inset-0 z-10 flex flex-col bg-night md:flex-row"
    >
      {/* Neuronas en 3D; los textos van en un lienzo aparte, encima y sin recibir el cursor */}
      <div className="relative min-h-[45dvh] flex-1 overflow-hidden">
        <div
          ref={stage}
          role="img"
          aria-label={`Red de ${memories.length} neuronas: cada una es un recuerdo y se conectan por significado`}
          className={`absolute inset-0 ${hovered ? 'cursor-pointer' : 'cursor-grab active:cursor-grabbing'}`}
          onPointerDown={(event) => {
            pressedAt.current = { x: event.clientX, y: event.clientY }
          }}
          onPointerMove={(event) => {
            // Mientras se arrastra no se busca nada: la cámara es la que se mueve.
            if (event.buttons !== 0) return
            const memory = scene.current?.pick(event.clientX, event.clientY)
            scene.current?.setHovered(memory?.id ?? null)
            setHovered(memory ?? null)
          }}
          onPointerLeave={() => {
            scene.current?.setHovered(null)
            setHovered(null)
          }}
          onClick={(event) => {
            // Un arrastre para girar termina también en clic: ese no selecciona.
            const pressed = pressedAt.current
            if (pressed && Math.hypot(event.clientX - pressed.x, event.clientY - pressed.y) > CLICK_TOLERANCE_PX) return
            setSelected(scene.current?.pick(event.clientX, event.clientY)?.id ?? null)
            setConfirming(null)
          }}
        />
        <canvas ref={labels} aria-hidden className="pointer-events-none absolute inset-0 h-full w-full" />

        <header className="pointer-events-none absolute top-4 left-4">
          <h1 className="font-pixel text-2xl">Cerebro de Nova</h1>
          <p className="text-sm text-muted">
            {memories.length} recuerdos · Siente: {feeling ? feeling.toLowerCase() : 'calma'}
          </p>
          <p className="text-xs text-muted">Arrastra para girar · Rueda para acercar</p>
        </header>

        {/* El recuerdo bajo el cursor */}
        {hovered && (
          <p className="pointer-events-none absolute right-4 bottom-4 left-4 rounded-lg border border-line bg-panel px-3 py-2 text-sm">
            {hovered.content}
          </p>
        )}

        {memories.length === 0 && brain && !webglFailed && (
          <p className="pointer-events-none absolute inset-x-0 bottom-8 px-8 text-center text-muted">
            Todavía no tiene recuerdos. Cuéntale algo de ti y aparecerán aquí.
          </p>
        )}

        {webglFailed && (
          <p className="absolute inset-0 flex items-center justify-center px-8 text-center text-muted">
            Tu navegador no pudo iniciar la vista 3D. La lista de recuerdos sigue funcionando.
          </p>
        )}
      </div>

      {/* Lista de recuerdos, del más reciente al más antiguo */}
      <MemoryList
        memories={memories}
        recall={recall}
        selected={selected}
        confirming={confirming}
        onSelect={(memoryId) => {
          setSelected(memoryId)
          setConfirming(null)
        }}
        onConfirm={setConfirming}
        onForget={(memoryId) => {
          onForget(memoryId)
          setConfirming(null)
        }}
        onClose={onClose}
      />
    </section>
  )
}
