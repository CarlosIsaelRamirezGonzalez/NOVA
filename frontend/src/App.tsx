/**
 * Interfaz principal de Nova: arma el personaje, el chat y los controles.
 *
 * Cada pieza vive en `src/app/`; aquí se decide qué se muestra según el estado de la conversación.
 */

import { useEffect, useRef, useState, type FormEvent } from 'react'
import { MessageForm } from '@/app/MessageForm'
import { BrowserConfirmation, CameraPreview } from '@/app/Panels'
import { ListenButton, StatusBar } from '@/app/StatusBar'
import { Transcript } from '@/app/Transcript'
import { WidgetScreen } from '@/app/WidgetScreen'
import { Character } from '@/app/Character'
import { chooseActivity, IS_WIDGET } from '@/app/display'
import { useDesktopWidget } from '@/app/useDesktopWidget'
import { chooseNotice, useScreenEffects } from '@/app/useScreenEffects'
import { BrainView } from '@/brain/BrainView'
import type { Gesture } from '@/camera/gestures'
import { useCamera } from '@/camera/useCamera'
import { IS_EXTENSION } from '@/connection/server'
import { useNova } from '@/connection/useNova'
import { useWidgetPresence } from '@/desktop/useWidgetPresence'
import { useDictation } from '@/dictation/useDictation'
import { PairingForm } from '@/extension/PairingForm'
import { UsageView } from '@/usage/UsageView'
import { VisualView } from '@/visual/VisualView'

/**
 * Pantalla principal: el personaje, el chat y el cuadro de mensajes; o, flotando, solo Nova.
 *
 * @returns La interfaz completa.
 */
export default function App() {
  const video = useRef<HTMLVideoElement>(null)
  const onGesture = useRef<(gesture: Gesture) => void>(() => {})
  const camera = useCamera(video, onGesture)
  const nova = useNova(camera.capture, camera.active)
  const { connected, phase, webSearch, listenState, listenEnabled, interrupt, send, requestUsage } = nova
  const [draft, setDraft] = useState('')
  // Lo que el usuario va diciendo, antes de enviarse.
  const [interim, setInterim] = useState('')
  const [brainOpen, setBrainOpen] = useState(false)
  const [usageOpen, setUsageOpen] = useState(false)
  const [visualOpen, setVisualOpen] = useState(false)
  const transcript = useRef<HTMLDivElement>(null)
  const busy = phase !== 'idle'
  // Lo que dice se va escribiendo en el chat y se envía solo al hacer una pausa.
  const dictation = useDictation(setInterim, send, connected && !busy)
  const activity = chooseActivity({ webSearch, listenState, phase, dictating: dictation.listening, draft })

  // Nova solo reacciona a un gesto si no está ocupada respondiendo.
  useEffect(() => {
    onGesture.current = (gesture) => {
      if (connected && !busy && !interim) nova.sendGesture(gesture)
    }
  })

  const notice = chooseNotice({
    error: nova.error,
    listenState,
    micError: dictation.micError,
    cameraError: camera.cameraError,
    connected,
    listenEnabled,
  })

  // Flotando, solo se ve si la llamaste: oculta sigue oyendo, y un aviso solo se asoma unos segundos.
  const presence = useWidgetPresence(
    IS_WIDGET,
    busy || webSearch !== 'none' || listenState === 'hearing' || listenState === 'transcribing',
    Boolean(notice) || listenState === 'conversing',
  )
  useDesktopWidget({
    isAttending: busy || listenState === 'hearing' || listenState === 'transcribing',
    isUsingLaptop: webSearch !== 'none',
    listenEnabled,
    toggleListening: nova.toggleListening,
    unlockAudio: nova.unlockAudio,
  })

  useScreenEffects({ usageOpen, busy, requestUsage, transcript, messages: nova.messages, interim, notice, interrupt })

  // Envía lo escrito. Si Nova está respondiendo, primero la interrumpe.
  const submit = (event: FormEvent) => {
    event.preventDefault()
    if (!connected) return
    const text = draft.trim()
    if (busy) interrupt()
    if (!text) return
    setDraft('')
    send(text)
  }

  // El personaje, igual en las dos pantallas salvo si mira al cuadro de texto.
  const sprite = (lookAtInput: boolean) => <Character nova={nova} camera={camera} activity={activity} lookAtInput={lookAtInput} />

  // La ventana flotante solo muestra a Nova, su estado y lo último que dijo.
  if (IS_WIDGET) {
    return (
      <WidgetScreen presence={presence} isTakingPhoto={nova.isTakingPhoto} listenEnabled={listenEnabled} notice={notice} busy={busy} onInterrupt={interrupt} sprite={sprite(false)} />
    )
  }

  return (
    <main className="mx-auto flex h-dvh max-w-2xl flex-col px-4 pb-4">
      {/* Personaje y estado; el lienzo se adapta al espacio que queda sobre el texto de estado */}
      <section className="flex h-[56dvh] min-h-64 shrink-0 flex-col items-center justify-end pt-4">
        <div className="min-h-0 w-full flex-1">{sprite(Boolean(draft) && phase === 'idle')}</div>
        <StatusBar
          connected={connected}
          busy={busy}
          activity={activity}
          blend={nova.blend}
          camera={camera}
          listenButton={nova.capabilities?.microphone && <ListenButton listenEnabled={listenEnabled} listenState={listenState} onToggle={() => void nova.toggleListening()} />}
          onOpenBrain={() => { nova.requestBrain(); setBrainOpen(true) }}
          onOpenVisual={() => { nova.requestVisualProfile(); setVisualOpen(true) }}
          onOpenUsage={() => { requestUsage(); setUsageOpen(true) }}
          onCalm={nova.calm}
        />
      </section>

      {/* Su memoria, sus gastos y lo que ha notado de cómo te ves, a pantalla completa */}
      {brainOpen && <BrainView brain={nova.brain} recall={nova.recall} mood={nova.blend} onForget={nova.forgetMemory} onClose={() => setBrainOpen(false)} />}
      {usageOpen && <UsageView usage={nova.usage} onClose={() => setUsageOpen(false)} />}
      {visualOpen && <VisualView profile={nova.visualProfile} onForget={nova.forgetVisual} onForgetFace={nova.forgetFace} onClose={() => setVisualOpen(false)} />}
      {camera.active && <CameraPreview video={video} photosRemaining={nova.photosRemaining} />}

      <Transcript ref={transcript} messages={nova.messages} interim={interim} />
      {IS_EXTENSION && <PairingForm />}
      {nova.confirmation && <BrowserConfirmation question={nova.confirmation} onAnswer={nova.confirmBrowserAction} />}
      {/* Errores de conexión o del micrófono */}
      {notice && <p role="alert" className="mb-2 text-sm text-alert">{notice}</p>}
      <MessageForm
        draft={draft}
        connected={connected}
        busy={busy}
        dictation={dictation}
        onDraftChange={setDraft}
        onSubmit={submit}
        onDictate={() => {
          nova.unlockAudio()
          // Empezar a hablar mientras ella habla también es interrumpirla.
          if (busy && !dictation.conversing) interrupt()
          dictation.toggle()
        }}
      />
    </main>
  )
}
