// Áudio da chamada usando a síntese de voz do navegador (Web Speech API).
const NOMES_TIPO = { SP: 'prioritária', SG: 'geral', SE: 'exames' }

export function falarChamada({ tipo, numero, guiche, ultimaChamada }) {
  if (!('speechSynthesis' in window)) return

  const sequencial = Number(numero.slice(-3))
  const partes = []
  if (ultimaChamada) partes.push('Última chamada.')
  partes.push(`Senha ${NOMES_TIPO[tipo]} ${sequencial}.`)
  partes.push(`Guichê ${guiche}.`)

  const fala = new SpeechSynthesisUtterance(partes.join(' '))
  fala.lang = 'pt-BR'
  window.speechSynthesis.cancel()
  window.speechSynthesis.speak(fala)
}
