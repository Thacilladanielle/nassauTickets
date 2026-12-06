export const TIPOS = {
  SP: { nome: 'Prioritária', classe: 'sp' },
  SG: { nome: 'Geral', classe: 'sg' },
  SE: { nome: 'Exames', classe: 'se' },
}

// "261206-SP001" -> "001"
export function sequencia(numero) {
  return numero.split('-')[1].slice(2)
}
