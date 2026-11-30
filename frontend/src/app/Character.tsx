/** Nova en la pantalla, con lo que siente, lo que hace y sus reacciones a la cámara. */

import type { Activity } from '../character/emotions'
import { NovaSprite } from '../character/NovaSprite'
import type { useCamera } from '../camera/useCamera'
import type { useNova } from '../connection/useNova'
import { combineBlends } from './display'

/** Propiedades de {@link Character}. */
type Props = {
  nova: ReturnType<typeof useNova>
  camera: ReturnType<typeof useCamera>
  activity: Activity
  lookAtInput: boolean
}

/**
 * Muestra a Nova con lo que siente y sus reacciones a lo que ve la cámara.
 *
 * @param props - La conversación, la cámara, lo que hace y si mira al cuadro de texto.
 * @returns El personaje.
 */
export function Character({ nova, camera, activity, lookAtInput }: Props) {
  return (
    <NovaSprite
      blend={combineBlends(nova.blend, camera.reflex)}
      activity={activity}
      lookAtInput={lookAtInput}
      calmCount={nova.calmCount}
      greetCount={nova.greetCount}
      photoCount={nova.photoCount}
      interruptCount={nova.interruptCount}
      getFace={camera.getFace}
      getLevel={nova.getLevel}
    />
  )
}
