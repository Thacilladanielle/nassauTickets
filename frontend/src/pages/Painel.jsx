import { api } from '../services/api'
import { usePolling } from '../hooks/usePolling'
import Aviso from '../components/Aviso'
import SenhaCard from '../components/SenhaCard'

export default function Painel() {
  const { dados, erro } = usePolling(api.painel, 3000)
  const ultimas = dados?.ultimas ?? []
  const [atual, ...anteriores] = ultimas

  return (
    <section aria-labelledby="titulo-painel">
      <h1 id="titulo-painel">Painel de chamadas</h1>

      {erro && dados && (
        <Aviso>Sem comunicação com o sistema. Exibindo a última informação recebida.</Aviso>
      )}
      {erro && !dados && (
        <Aviso>Painel temporariamente indisponível. Procure a recepção para ser atendido.</Aviso>
      )}

      {dados && ultimas.length === 0 && (
        <p className="vazio">Nenhuma senha chamada até o momento.</p>
      )}

      {atual && (
        <SenhaCard numero={atual.numero} tipo={atual.tipo} destaque>
          <p className="painel-guiche">Guichê {atual.guiche}</p>
          {atual.numero_chamada === 2 && <p className="painel-ultima">Última chamada</p>}
        </SenhaCard>
      )}

      {anteriores.length > 0 && (
        <>
          <h2>Chamadas anteriores</h2>
          <ul className="painel-lista">
            {anteriores.map((c) => (
              <li key={c.senha_id}>
                <SenhaCard numero={c.numero} tipo={c.tipo}>
                  <p className="painel-guiche">Guichê {c.guiche}</p>
                </SenhaCard>
              </li>
            ))}
          </ul>
        </>
      )}
    </section>
  )
}
