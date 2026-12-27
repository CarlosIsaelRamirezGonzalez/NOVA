"""Un turno en curso: arma lo que se le manda a Claude, responde, usa la herramienta y guarda.

`AgentManager` crea un `TurnRun` por cada mensaje. Lo que dura más que un turno, como el ánimo, la
memoria o lo que Nova alcanzó a decir antes de que la interrumpiera, vive en el `AgentManager`.
"""

import asyncio
import random
from typing import TYPE_CHECKING

from pydantic import BaseModel

from services.agents.turn.channel import TurnChannel, TurnInput
from services.agents.turn.context import TurnContext, turn_notes
from services.agents.turn.forgetting import Forgetter
from services.agents.turn.intents import is_farewell, is_gesture, wants_to_look
from services.agents.turn.notes import (
    FORGET_REQUEST_STAND_IN,
    FORGOTTEN_NOTE,
    INTERRUPTED_NOTE,
    forget_result_note,
    time_context,
)
from services.agents.turn.phrases import EMAIL_PHRASES, MOVE_FIXED_PHRASES, MOVE_PHRASES
from services.agents.turn.speech import SpeechPipeline
from services.agents.turn.tool_notes import EMAIL_NOTE
from services.agents.turn.tool_steps import (
    BrowseStep,
    LearnFaceStep,
    PhotoStep,
    SearchStep,
    ToolStep,
    WriteStep,
)
from services.agents.turn.tools import AvailableTools, ToolPermissions, choose_tools
from services.chunk.emotion_filter import strip_tags
from services.schemas import ChatMessage, ChatRequest, MoveEvent, StreamedReply

# El orquestador importa este módulo; aquí solo se necesita su tipo.
if TYPE_CHECKING:
    from services.agents.agm import AgentManager


class TurnAnswer(BaseModel):
    """Lo que se respondió en un turno.

    Attributes:
        first_reply: Lo que dijo antes de usar una herramienta, si usó una.
        reply: La respuesta final.
        history_note: Lo que queda en el historial sobre la herramienta.
    """

    first_reply: StreamedReply | None = None
    reply: StreamedReply
    history_note: str = ""


class TurnRun:
    """Un mensaje y todo lo que pasa hasta responderlo."""

    def __init__(self, agent: "AgentManager", turn: TurnInput, channel: TurnChannel) -> None:
        """Prepara el turno.

        Args:
            agent: Los servicios de Nova y lo que dura más que un turno.
            turn: Lo que se pidió.
            channel: Por dónde sale lo que produce el turno.
        """
        self.agent = agent
        self.turn = turn
        self.channel = channel
        # La voz se crea ya armada la petición, como el resto de lo que se responde.
        self.speech: SpeechPipeline | None = None
        # Mi mensaje en la base: los recuerdos del turno salen de él, y al olvidarlos se borra.
        self.source_id: int | None = None

    async def begin(self) -> tuple[ChatRequest, ToolPermissions, str]:
        """Registra mi mensaje y arma la primera petición a Claude.

        Returns:
            La petición, las herramientas delicadas que se aceptan y las notas de sistema.
        """
        agent = self.agent
        # Lee cuándo hablaron por última vez antes de guardar este mensaje.
        time_note = time_context(agent.store)
        agent.conversation.add_user_message(self.turn.text)
        self.source_id = agent.store.last_message_id() if agent.store else None
        agent.said_goodbye = not self.turn.is_gesture and is_farewell(self.turn.text)
        agent.partial_reply = ""
        known = TurnContext(
            time_note=time_note,
            recollections=await agent.memory.recall(self.turn.text) if agent.memory else None,
            mood=agent.emotional_state.describe(),
            interruptions=agent.interruptions.describe(),
            visual=agent.visual.describe_for_model() if agent.visual else None,
            surroundings=agent.surroundings.describe_for_model() if agent.surroundings else None,
            browser=self._has_browser(),
            farewell=agent.said_goodbye,
        )
        context = turn_notes(self.turn, known)
        request = agent.conversation.build_request(agent.model, context)
        request.tools, permissions = choose_tools(self.turn.text, self._available_tools())
        return request, permissions, context

    async def answer(
        self, request: ChatRequest, permissions: ToolPermissions, context: str, speech: SpeechPipeline
    ) -> TurnAnswer | None:
        """Responde, con la herramienta que pida Claude si pide una.

        Args:
            request: Primera petición a Claude, con sus herramientas.
            permissions: Herramientas delicadas que se aceptan.
            context: Notas de sistema del turno. Ejemplo:
                `"Current local date and time, ...\\n\\nBefore you answer: ..."`.
            speech: Voz del turno.

        Returns:
            Lo que se respondió, o `None` si pedí olvidar algo: ese turno no se guarda.
        """
        self.speech = speech
        # Si pido que mire, no se le pregunta al modelo: se toma la foto y luego responde.
        must_look = not self.turn.is_gesture and wants_to_look(self.turn.text)
        reply = StreamedReply(photo_requested=True) if must_look else await self._stream(request, permissions)
        if reply.move_place:
            await self._move(reply)
        # Olvidar: borra de verdad y deja que Nova lo confirme con lo que realmente se borró.
        if reply.forget_requested and self.agent.memory:
            await self._forget_and_confirm(reply, context)
            return None

        answer = TurnAnswer(reply=reply)
        if step := self._tool_step(reply, must_look):
            answer = await self._use_tool(step, reply, context)
        elif reply.email_request and self.agent.reports:
            answer = TurnAnswer(reply=await self._start_report(reply))

        # Al despedirme se oculta en cuanto termina de hablar.
        if self.agent.said_goodbye and answer.reply.move_place != "hide":
            await self.channel.activity(MoveEvent(place="hide"))
        return answer

    def after_failure(self) -> None:
        """Decide qué queda en el historial de un turno que no terminó.

        Si la interrumpieron, recuerda hasta dónde llegó; si fue otra cosa, como una desconexión,
        el turno no queda en el historial.
        """
        agent = self.agent
        if agent.is_interrupting:
            agent.is_interrupting = False
            if agent.partial_reply.strip():
                agent.conversation.add_assistant_message(agent.partial_reply)
            agent.conversation.add_system_note(INTERRUPTED_NOTE)
            self._remember_later(agent.partial_reply)
        else:
            agent.conversation.discard_last_user_message()

    def keep(self, answer: TurnAnswer) -> None:
        """Guarda el turno en el historial y pide formar recuerdos de él.

        El historial conserva las etiquetas, para que el modelo las siga usando, pero nunca la foto.

        Args:
            answer: Lo que se respondió.
        """
        conversation = self.agent.conversation
        if answer.first_reply is not None:
            if answer.first_reply.raw_text:
                conversation.add_assistant_message(answer.first_reply.raw_text)
            if answer.history_note:
                conversation.add_system_note(answer.history_note)
        conversation.add_assistant_message(answer.reply.raw_text)
        self._remember_later(answer.reply.raw_text)

    def _has_browser(self) -> bool:
        """Dice si Nova puede usar un navegador en este turno.

        Returns:
            Si hay navegador conectado y agente que lo use. Ejemplo: `False` sin la extensión.
        """
        return self.channel.can_browse and self.agent.browser is not None

    def _available_tools(self) -> AvailableTools:
        """Dice qué herramientas existen en este turno.

        Returns:
            Las herramientas disponibles.
        """
        agent = self.agent
        return AvailableTools(
            web_search=agent.web_search is not None,
            reports=agent.reports is not None,
            writer=agent.writer is not None,
            faces=agent.faces is not None,
            browser=self._has_browser(),
        )

    def _tool_step(self, reply: StreamedReply, must_look: bool) -> ToolStep | None:
        """Prepara la herramienta que pidió Claude, si necesita responder otra vez con el resultado.

        Args:
            reply: Primera respuesta del turno.
            must_look: Si pedí que mirara. Ejemplo: `True` para `"Nova, mírame"`.

        Returns:
            La herramienta lista para ejecutarse, o `None` si no pidió ninguna de estas.
        """
        agent = self.agent
        if reply.learn_face_requested:
            return LearnFaceStep(agent.faces)
        if reply.photo_requested:
            return PhotoStep(self.turn, must_look, agent.check_face, agent.visual)
        if reply.search_query:
            return SearchStep(reply.search_query, agent.web_search)
        # El correo no responde otra vez: se prepara aparte, en `_start_report`.
        if reply.email_request and agent.reports:
            return None
        if reply.write_instructions:
            return WriteStep(reply.write_instructions, agent.writer)
        if reply.browse_task and self.channel.can_browse:
            return BrowseStep(reply.browse_task, agent.browser)
        return None

    async def _use_tool(self, step: ToolStep, reply: StreamedReply, context: str) -> TurnAnswer:
        """Ejecuta la herramienta y hace que Claude responda otra vez con el resultado.

        Args:
            step: La herramienta.
            reply: Lo que dijo al pedirla.
            context: Notas de sistema del turno. Ejemplo:
                `"Current local date and time, ...\\n\\nBefore you answer: ..."`.

        Returns:
            La respuesta final, con lo dicho antes y lo que queda en el historial.
        """
        # Si no dijo nada antes de pedirla, avisa con unas palabras para no quedarse callada.
        if not strip_tags(reply.raw_text):
            await self._say(step.phrase())
        follow_up = await step.run(self.channel)
        # Sin frase previa no se manda un mensaje vacío: la API exige que tengan texto.
        said = [ChatMessage(role="assistant", content=reply.raw_text)] if reply.raw_text else []
        request = self.agent.conversation.build_request(self.agent.model, context, said + follow_up.messages)
        return TurnAnswer(first_reply=reply, reply=await self._stream(request), history_note=follow_up.history_note)

    async def _stream(self, request: ChatRequest, tools: ToolPermissions | None = None) -> StreamedReply:
        """Hace una llamada a Claude y guarda lo que va llegando, por si lo interrumpo.

        Args:
            request: Petición para Claude.
            tools: Herramientas delicadas que se aceptan; `None` si ya no se puede pedir ninguna.

        Returns:
            La respuesta.
        """
        return await self.agent.streamer.stream(request, self.speech, self.channel, self._keep_partial, tools)

    def _keep_partial(self, text: str) -> None:
        """Junta lo que va diciendo Nova, para guardarlo si la interrumpo.

        Args:
            text: Lo último que llegó. Ejemplo: `"Ahorita lo "`.
        """
        self.agent.partial_reply += text

    async def _say(self, text: str) -> None:
        """Dice una frase fija dentro del turno, en pantalla y en voz.

        Args:
            text: La frase. Ejemplo: `"Déjame buscarlo."`.
        """
        await self.channel.token(text)
        self.speech.enqueue(text)

    async def _move(self, reply: StreamedReply) -> None:
        """Mueve la ventana de inmediato y, si no dijo nada, lo confirma con una frase.

        Args:
            reply: Respuesta con el lugar a donde ir.
        """
        await self.channel.activity(MoveEvent(place=reply.move_place))
        if not strip_tags(reply.raw_text):
            phrase = next(
                (text for place, text in MOVE_FIXED_PHRASES if place == reply.move_place),
                random.choice(MOVE_PHRASES),
            )
            await self._say(phrase)

    async def _start_report(self, reply: StreamedReply) -> StreamedReply:
        """Empieza un reporte por correo en segundo plano y lo confirma sin otra llamada a Claude.

        Args:
            reply: Respuesta con lo que pedí en el reporte.

        Returns:
            La respuesta del turno: la misma, o la frase de confirmación si no dijo nada.
        """
        request = reply.email_request
        self.agent.reports.start(request, self.agent.recent_conversation())
        if not strip_tags(reply.raw_text):
            phrase = random.choice(EMAIL_PHRASES)
            await self._say(phrase)
            reply = StreamedReply(raw_text=phrase)
        self.agent.conversation.add_system_note(EMAIL_NOTE.format(request=request))
        return reply

    async def _forget_and_confirm(self, reply: StreamedReply, context: str) -> None:
        """Borra lo que pedí olvidar y hace que Nova lo confirme.

        Este turno no se guarda: su propio mensaje podría contener lo que quiere olvidar.

        Args:
            reply: Lo que Nova alcanzó a decir antes de la etiqueta.
            context: Notas de sistema de este turno. Ejemplo:
                `"Current local date and time, ...\\n\\nBefore you answer: ..."`.
        """
        agent = self.agent
        forgetter = Forgetter(agent.memory, agent.store, agent.visual, agent.faces, agent.voices)
        erased = await forgetter.forget(self.turn.text)
        agent.conversation.discard_last_user_message()
        agent.conversation.reload()
        # Lo olvidado también debe desaparecer de la pantalla.
        if agent.memory.on_forget:
            await agent.memory.on_forget()
        # Lo olvidado se borra también de la nube y de los archivos locales de sincronización.
        if agent.store:
            await asyncio.to_thread(agent.store.sync, True)
        # La confirmación usa los mensajes de este turno sin añadirlos al historial.
        extra_messages = [
            ChatMessage(role="user", content=FORGET_REQUEST_STAND_IN),
            ChatMessage(role="assistant", content=strip_tags(reply.raw_text) or "..."),
            ChatMessage(role="system", content=forget_result_note(erased)),
        ]
        await self._stream(agent.conversation.build_request(agent.model, context, extra_messages))
        agent.conversation.add_system_note(FORGOTTEN_NOTE)

    def _remember_later(self, reply: str) -> None:
        """Pide formar recuerdos de este turno, en segundo plano.

        Args:
            reply: Respuesta de Nova, posiblemente interrumpida. Ejemplo:
                `"[[happy]] ¡Qué buena noticia! Cuéntame"`.
        """
        # Un gesto no es algo que yo haya dicho.
        if self.agent.memory and not is_gesture(self.turn.text):
            self.agent.memory.remember_later(self.turn.text, strip_tags(reply), self.source_id)
