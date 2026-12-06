import { TIPOS, sequencia } from './tipos'

// Anuncia a chamada: prioridade, sequencial e guichê.
// Na segunda chamada, o áudio é precedido por "Última chamada".
export function falarChamada({ tipo, numero, guiche, ultima_chamada: ultima }) {
  if (!('speechSynthesis' in window)) return

  const partes = []
  if (ultima) partes.push('Última chamada.')
  partes.push(`Senha ${TIPOS[tipo].nome}, número ${Number(sequencia(numero))}.`)
  partes.push(`Guichê ${guiche}.`)

  const fala = new SpeechSynthesisUtterance(partes.join(' '))
  fala.lang = 'pt-BR'
  window.speechSynthesis.cancel()
  window.speechSynthesis.speak(fala)
}
