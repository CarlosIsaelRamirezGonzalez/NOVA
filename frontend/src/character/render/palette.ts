/** Los colores de Nova, tomados de su hoja del personaje, y las figuras en pixel art que dibuja. */

import { hex, pack } from '@/character/pixelBuffer'

// Colores fijos del personaje, que no cambian con la emoción.
export const OUTLINE = pack(hex('#16123F'))
export const WHITE = pack(hex('#F3F3FF'))
export const WHITE_SOFT = pack(hex('#D9D9F7'))
export const LAVENDER = pack(hex('#ABA8E8'))
export const LAVENDER_DARK = pack(hex('#7E73D6'))
export const TAIL = pack(hex('#5B46C4'))
export const TAIL_DARK = pack(hex('#3A2A9C'))
export const VISOR = pack(hex('#0D0C33'))
export const VISOR_EDGE = pack(hex('#262268'))
export const CHEST = pack(hex('#3A2A9C'))

// Colores de la compu: la luz de su pantalla, que ilumina a Nova.
export const SCREEN_LIGHT = hex('#7FE3FF')
export const LAPTOP_LID = pack(hex('#4A4296'))
export const LAPTOP_LID_LIGHT = pack(hex('#6C63C4'))

// Colores base del portal; se mezclan con los de la emoción.
export const PORTAL_DARK = hex('#2B1E7A')
export const PORTAL_MID = hex('#4A3DE0')
export const PORTAL_BRIGHT = hex('#8FA2FF')

// Mapas de bits de la letra del pecho y de algunas partículas.
export const LETTER_N = ['##   ##', '###  ##', '###  ##', '## # ##', '## # ##', '##  ###', '##  ###', '##   ##']
// Señales que acompañan a cada emoción, como en un cómic.
export const CLOUD = ['   ###    ', ' ####### ', '##########', '##########', ' ######## ']
export const ANGER_MARK = ['## ##', '#   #', '     ', '#   #', '## ##']
export const EXCLAMATION = ['##', '##', '##', '##', '  ', '##']
export const SWEAT = ['  #  ', ' ### ', '#####', '#####', ' ### ']
export const TANGLE = [' ###### ', '# ##  ##', '##  ## #', ' ## ### ', '  ####  ']
export const SCRIBBLE = [' ## # ', '#  # #', ' # ## ', '#  #  ']
export const MAGNIFIER = ['  ###  ', ' #   # ', ' #   # ', ' #   # ', '  ###  ', '     # ', '      #']
export const DIZZY_STAR = ['  #  ', ' ### ', '#####', ' ### ', ' # # ']
export const NOTE = ['  ## ', '  # #', '  #  ', '  #  ', '###  ', '###  ']
export const QUESTION = [' ### ', '#   #', '    #', '  ## ', '  #  ', '     ', '  #  ']
