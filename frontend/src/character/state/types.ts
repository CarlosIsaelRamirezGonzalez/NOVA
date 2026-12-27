/** Los tipos de la simulación: lo que entra en cada paso, lo que se conserva entre cuadros y las partículas. */

import { type Activity, type Emotion, type EmotionBlend, type Pose } from '@/character/emotions'
import { type RGB } from '@/character/pixelBuffer'

/** Tipos de partícula que puede soltar Nova. */
type ParticleKind = 'star' | 'dot' | 'drop' | 'ember' | 'question' | 'scribble' | 'steam' | 'note'

/** Una partícula en movimiento; `life` se mide en segundos. */
export type Particle = {
  kind: ParticleKind
  x: number
  y: number
  vx: number
  vy: number
  life: number
  maxLife: number
  color: RGB
}

/** Lo que necesita la simulación para avanzar un paso. */
export type NovaInput = {
  dt: number
  blend: EmotionBlend
  activity: Activity
  level: number // voz, de 0 a 1
  pointer: { x: number; y: number } | null // en coordenadas del lienzo
  lookAtInput: boolean
  reducedMotion: boolean
  // Si la están cargando, a qué velocidad va en px/s, y hacia dónde se dirige por su cuenta.
  grab: { held: boolean; vx: number; vy: number; heading: { x: number; y: number } | null }
  isDancing?: boolean // lo decide `stepNova` en cada paso
  excitement: number // lo más fuerte entre su alegría y su sorpresa de verdad, de 0 a 1
}

/** Estado completo de la animación; se conserva entre un cuadro y otro. */
export type NovaState = {
  time: number
  phase: number
  hairPhase: number
  appear: number
  pose: Pose
  emotion: Emotion
  armLeft: number
  armRight: number
  armLeftVelocity: number
  armRightVelocity: number
  x: number
  xVelocity: number
  y: number
  shakeX: number
  lookX: number
  lookY: number
  tailSway: number
  blink: number
  nextBlink: number
  wanderX: number
  wanderY: number
  sinceMoved: number
  lastPointer: { x: number; y: number } | null
  level: number
  jolt: number
  particles: Particle[]
  sparkleBudget: number
  feel: Record<Emotion, number> // peso actual de cada emoción, ya suavizado
  actX: number // desplazamiento propio de la emoción: baile, ir y venir, temblor
  actY: number // suspiros y otros movimientos verticales de la emoción
  headShake: number // la cabeza niega de lado a lado
  bodyStretch: number // estirar y encoger el cuerpo
  headSink: number // la cabeza se hunde entre los hombros
  eyeTwitch: number // multiplica la altura de los ojos; menos de 1 es un tic
  huffTimer: number // segundos para el siguiente resoplido de frustración
  typing: number // qué tanto apareció la compu, de 0 a 1
  grabbed: number // qué tan cargada va, de 0 a 1
  grabVx: number // velocidad horizontal al arrastrarla, suavizada
  grabVy: number // velocidad vertical al arrastrarla, suavizada
  wasHeld: boolean // si en el paso anterior la estaban cargando
  headYaw: number // giro de la cabeza al dibujarla, en radianes; PI es de espaldas
  bodyYaw: number // giro del cuerpo al dibujarlo, que sigue a la cabeza con retraso
  flameYaw: number // giro de las llamas, que alcanzan a la cabeza con un latigazo
  faceYaw: number // a dónde apunta la cabeza, sin contar las vueltas que esté dando
  faceYawVelocity: number // la cabeza se pasa un poco al voltear, y regresa
  torsoYaw: number // a dónde apunta el cuerpo, sin contar las vueltas
  spin: number // cuánto lleva de la vuelta completa, en radianes
  isSpinning: boolean // si está dando una vuelta completa
  backTimer: number // segundos que le quedan enseñando la espalda
  dizzy: number // segundos que le quedan de mareo
  shakeAmount: number // cuánto la han sacudido últimamente
  shakeSignX: number // última dirección horizontal al sacudirla
  shakeSignY: number // última dirección vertical al sacudirla
  waveTimer: number // segundos que le quedan saludando con la mano
  dance: number // segundos que lleva bailando; negativo si no está bailando
  lastExcitement: number // emoción del paso anterior, para notar cuando sube de golpe
  keying: number // qué tan rápido teclea, de 0 a 1; se detiene mientras cuenta lo que encontró
  reachLeft: number // cuánto sube la mano izquierda al teclear, en píxeles
  reachRight: number // cuánto sube la mano derecha al teclear, en píxeles
}
