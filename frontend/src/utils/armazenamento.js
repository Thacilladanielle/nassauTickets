// Guarda o estado da tela do atendente para sobreviver a um F5.
export function ler(chave) {
  try {
    return JSON.parse(localStorage.getItem(chave))
  } catch {
    return null
  }
}

export function gravar(chave, valor) {
  try {
    localStorage.setItem(chave, JSON.stringify(valor))
  } catch {
    // armazenamento indisponível: segue sem persistir
  }
}
