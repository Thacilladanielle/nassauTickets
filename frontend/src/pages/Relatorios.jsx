import { useState } from 'react'
import { api } from '../services/api'
import { TIPOS } from '../utils/tipos'
import { dataHora, duracao, ESTADOS } from '../utils/formatar'
import Aviso from '../components/Aviso'

const hoje = () => new Date().toLocaleDateString('sv-SE') // AAAA-MM-DD

export default function Relatorios() {
  const [tipo, setTipo] = useState('diario')
  const [data, setData] = useState(hoje)
  const [mes, setMes] = useState(() => hoje().slice(0, 7))
  const [relatorio, setRelatorio] = useState(null)
  const [erro, setErro] = useState(null)
  const [carregando, setCarregando] = useState(false)

  async function gerar(evento) {
    evento.preventDefault()
    setCarregando(true)
    setErro(null)
    try {
      setRelatorio(
        tipo === 'diario' ? await api.relatorioDiario(data) : await api.relatorioMensal(mes),
      )
    } catch (e) {
      setRelatorio(null)
      setErro(e.message)
    } finally {
      setCarregando(false)
    }
  }

  return (
    <section aria-labelledby="titulo-relatorios">
      <h1 id="titulo-relatorios">Relatórios</h1>

      <form className="filtro" onSubmit={gerar}>
        <div className="campo">
          <label htmlFor="tipo-relatorio">Tipo</label>
          <select id="tipo-relatorio" value={tipo} onChange={(e) => setTipo(e.target.value)}>
            <option value="diario">Diário</option>
            <option value="mensal">Mensal</option>
          </select>
        </div>
        <div className="campo">
          <label htmlFor="periodo">{tipo === 'diario' ? 'Dia' : 'Mês'}</label>
          {tipo === 'diario' ? (
            <input id="periodo" type="date" value={data} onChange={(e) => setData(e.target.value)} required />
          ) : (
            <input id="periodo" type="month" value={mes} onChange={(e) => setMes(e.target.value)} required />
          )}
        </div>
        <button type="submit" className="botao primario" disabled={carregando}>
          {carregando ? 'Gerando…' : 'Gerar relatório'}
        </button>
      </form>

      {erro && <Aviso>{erro}</Aviso>}
      {relatorio && <Resultado relatorio={relatorio} />}
    </section>
  )
}

function Resultado({ relatorio }) {
  const { resumo, desempenho, detalhado, auditoria } = relatorio

  if (resumo.emitidas === 0) {
    return <p className="vazio">Nenhuma senha emitida neste período.</p>
  }

  return (
    <>
      <h2>Resumo</h2>
      <div className="tabela-rolagem">
        <table>
          <thead>
            <tr>
              <th scope="col">Tipo</th>
              <th scope="col">Emitidas</th>
              <th scope="col">Atendidas</th>
            </tr>
          </thead>
          <tbody>
            {Object.entries(resumo.por_tipo).map(([tipo, v]) => (
              <tr key={tipo}>
                <th scope="row">{TIPOS[tipo].nome}</th>
                <td>{v.emitidas}</td>
                <td>{v.atendidas}</td>
              </tr>
            ))}
          </tbody>
          <tfoot>
            <tr>
              <th scope="row">Total</th>
              <td>{resumo.emitidas}</td>
              <td>{resumo.atendidas}</td>
            </tr>
          </tfoot>
        </table>
      </div>
      <p className="nota">
        Não compareceram: {resumo.nao_compareceu}. Descartadas no fim do expediente:{' '}
        {resumo.descartadas}.
      </p>

      <h2>Desempenho</h2>
      <dl className="indicadores">
        <div>
          <dt>Taxa de atendimento</dt>
          <dd>{desempenho.taxa_atendimento_pct}%</dd>
        </div>
        <div>
          <dt>Tempo médio de atendimento</dt>
          <dd>{duracao(desempenho.tempo_medio_atendimento_s)}</dd>
        </div>
        <div>
          <dt>Tempo médio de espera</dt>
          <dd>{duracao(desempenho.tempo_medio_espera_s)}</dd>
        </div>
        {Object.entries(desempenho.tempo_medio_atendimento_por_tipo_s).map(([tipo, s]) => (
          <div key={tipo}>
            <dt>Atendimento {TIPOS[tipo].nome}</dt>
            <dd>{duracao(s)}</dd>
          </div>
        ))}
      </dl>

      <h2>Senhas emitidas</h2>
      <div className="tabela-rolagem">
        <table>
          <thead>
            <tr>
              <th scope="col">Senha</th>
              <th scope="col">Tipo</th>
              <th scope="col">Situação</th>
              <th scope="col">Emissão</th>
              <th scope="col">Atendimento</th>
              <th scope="col">Guichê</th>
            </tr>
          </thead>
          <tbody>
            {detalhado.map((d) => (
              <tr key={d.numero}>
                <th scope="row">{d.numero}</th>
                <td>{TIPOS[d.tipo].nome}</td>
                <td>{ESTADOS[d.estado] ?? d.estado}</td>
                <td>{dataHora(d.emitida_em)}</td>
                <td>{dataHora(d.atendimento_em)}</td>
                <td>{d.guiche ?? ''}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <h2>Auditoria</h2>
      {auditoria.length === 0 ? (
        <p className="vazio">Nenhuma chamada registrada neste período.</p>
      ) : (
        <div className="tabela-rolagem">
          <table>
            <thead>
              <tr>
                <th scope="col">Atendente</th>
                <th scope="col">Guichê</th>
                <th scope="col">Senha</th>
                <th scope="col">1ª chamada</th>
                <th scope="col">2ª chamada</th>
                <th scope="col">Início</th>
                <th scope="col">Fim</th>
              </tr>
            </thead>
            <tbody>
              {auditoria.map((a) => (
                <tr key={a.senha}>
                  <td>{a.atendente}</td>
                  <td>{a.guiche}</td>
                  <th scope="row">{a.senha}</th>
                  <td>{dataHora(a.primeira_chamada)}</td>
                  <td>{dataHora(a.segunda_chamada)}</td>
                  <td>{dataHora(a.inicio_atendimento)}</td>
                  <td>{dataHora(a.fim_atendimento)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  )
}
