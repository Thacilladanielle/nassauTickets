// "2026-12-06T10:17:11" -> "06/12/2026 10:17:11". Vazio fica em branco.
export function dataHora(iso) {
  return iso ? new Date(iso).toLocaleString('pt-BR') : ''
}

// 200 -> "3 min 20 s"; null fica como traço.
export function duracao(segundos) {
  if (segundos == null) return '-'
  const total = Math.round(segundos)
  const min = Math.floor(total / 60)
  const seg = total % 60
  return min > 0 ? `${min} min ${seg} s` : `${seg} s`
}

export const ESTADOS = {
  ATENDIDA: 'Atendida',
  NAO_COMPARECEU: 'Não compareceu',
  DESCARTADA: 'Descartada',
  AGUARDANDO: 'Aguardando',
  CHAMADA: 'Chamada',
  CHAMADA_NOVAMENTE: 'Chamada novamente',
  EM_ATENDIMENTO: 'Em atendimento',
}
