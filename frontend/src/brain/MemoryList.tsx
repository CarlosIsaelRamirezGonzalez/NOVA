/** La lista de recuerdos junto al cerebro, con su tipo, lo que sintió y el botón de olvidar. */

import { describeBlend } from '@/character/emotions'
import type { BrainMemory, Recall } from '@/connection/protocol'
import { dominantEmotion, EMOTION_COLORS } from '@/brain/brainScene'

/** Nombre en español de cada tipo de recuerdo. */
const KIND_LABELS: Record<BrainMemory['kind'], string> = {
  fact: 'Hecho',
  preference: 'Gusto',
  person: 'Persona',
  event: 'Suceso',
  plan: 'Plan',
  moment: 'Momento',
}

/** Propiedades de {@link MemoryList}. */
type Props = {
  memories: BrainMemory[]
  recall: Recall | null
  selected: number | null
  // El recuerdo que espera confirmación para borrarse.
  confirming: number | null
  onSelect: (memoryId: number) => void
  onConfirm: (memoryId: number) => void
  onForget: (memoryId: number) => void
  onClose: () => void
}

/** Propiedades de {@link MemoryItem}. */
type ItemProps = Omit<Props, 'memories' | 'onClose' | 'recall'> & { memory: BrainMemory; lit: boolean }

/**
 * Un recuerdo: su texto, su tipo, lo que sintió y el botón para olvidarlo.
 *
 * @param props - El recuerdo, si está encendido o seleccionado y qué hacer con cada botón.
 * @returns El elemento de la lista.
 */
function MemoryItem({ memory, lit, selected, confirming, onSelect, onConfirm, onForget }: ItemProps) {
  return (
    <li
      className={`rounded-lg border p-3 ${
        memory.id === selected ? 'border-cream' : lit ? 'border-glow' : 'border-line'
      }`}
    >
      <button
        type="button"
        onClick={() => onSelect(memory.id)}
        className="block w-full text-left text-sm outline-none focus-visible:underline"
      >
        {memory.content}
      </button>

      <div className="mt-2 flex items-center justify-between gap-2 text-xs text-muted">
        <span className="flex items-center gap-2">
          <span
            className="size-2 rounded-full"
            style={{ background: EMOTION_COLORS[dominantEmotion(memory)] }}
            aria-hidden
          />
          {KIND_LABELS[memory.kind]}
          {memory.emotions.components.length > 0 && ` · ${describeBlend(memory.emotions.components)}`}
        </span>

        {/* Borrar pide confirmación porque no se puede deshacer */}
        {confirming === memory.id ? (
          <button
            type="button"
            onClick={() => onForget(memory.id)}
            className="shrink-0 rounded-full bg-alert px-2 py-0.5 font-semibold text-night outline-none focus-visible:ring-2 focus-visible:ring-cream"
          >
            ¿Borrar para siempre?
          </button>
        ) : (
          <button
            type="button"
            onClick={() => onConfirm(memory.id)}
            className="shrink-0 rounded-full border border-line px-2 py-0.5 outline-none hover:bg-panel focus-visible:border-glow"
          >
            Olvidar
          </button>
        )}
      </div>
    </li>
  )
}

/**
 * Muestra los recuerdos, del más reciente al más antiguo; borrar pide confirmación.
 *
 * @param props - Los recuerdos, cuáles se evocaron, el seleccionado y qué hacer con cada botón.
 * @returns La columna de recuerdos.
 */
export function MemoryList({ memories, recall, onClose, ...item }: Props) {
  return (
    <aside className="flex max-h-[55dvh] w-full flex-col border-t border-line md:max-h-none md:w-96 md:border-t-0 md:border-l">
      <div className="flex items-center justify-between gap-3 p-4">
        <h2 className="font-pixel text-lg">Recuerdos</h2>
        <button
          type="button"
          onClick={onClose}
          className="rounded-full border border-line px-3 py-1 font-pixel text-sm outline-none hover:bg-panel focus-visible:border-glow"
        >
          Cerrar
        </button>
      </div>

      <ul className="min-h-0 flex-1 space-y-2 overflow-y-auto px-4 pb-4">
        {memories.map((memory) => (
          <MemoryItem key={memory.id} memory={memory} lit={Boolean(recall?.ids.includes(memory.id))} {...item} />
        ))}
      </ul>
    </aside>
  )
}
