/** En qué va el turno de conversación, tal como lo ve la interfaz. */

/** Fase del turno: esperando, pensando la respuesta o hablando. */
export type Phase = 'idle' | 'thinking' | 'speaking'

/** Qué herramienta está usando: buscar, contar lo que encontró, escribir o navegar. */
export type WebSearchStage = 'none' | 'searching' | 'reading' | 'writing' | 'browsing'
