"""Interface web (Streamlit) do Sistema de Gestão Integrada - Restaurante Temperô.

Execução:  streamlit run app.py
Esta interface só chama os serviços de src/sistema (domínio, regras e persistência);
nenhuma regra de negócio fica aqui.
"""
import importlib.util
import json
import sqlite3
import sys
from datetime import date, datetime, time
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

import streamlit as st

RAIZ = Path(__file__).resolve().parent
sys.path.insert(0, str(RAIZ / "src"))

from sistema.models.base import (  # noqa: E402
    Canal, ErroDeDominio, Modalidade, SituacaoCaixa, StatusEntrega, StatusPagamento,
    StatusPedido, TipoMovimentacao, dinheiro,
)
from sistema.models.pessoas import Funcionario  # noqa: E402
from sistema.persistence.database import conectar, criar_esquema  # noqa: E402
from sistema.persistence.repositorios import (  # noqa: E402
    ClienteRepository, EntregaRepository, FechamentoRepository, FuncionarioRepository,
    MovimentacaoRepository, PagamentoRepository, PedidoRepository, UsuarioRepository,
)
from sistema.services.caixa_service import CaixaService  # noqa: E402
from sistema.services.pedido_service import EntregaService, PedidoService  # noqa: E402

CAMINHO_BANCO = RAIZ / "data" / "restaurante.db"
CAMINHO_DADOS = RAIZ / "data" / "dados_iniciais.json"
PASTA_COMPROVANTES = RAIZ / "data" / "comprovantes"

CARNES = ["Panelada", "Assado de Panela", "Costela", "Chambaril", "Frango Grelhado", "Peixe Frito"]
CARDAPIO = {f"Marmita - {carne}": "20.00" for carne in CARNES}
CARDAPIO.update({
    "Suco de Acerola (copo 300 ml)": "7.00", "Suco de Acerola (jarra 1 L)": "14.00",
    "Suco de Cajá (copo 300 ml)": "9.00", "Suco de Cajá (jarra 1 L)": "18.00",
    "Suco de Maracujá (copo 300 ml)": "10.00", "Suco de Maracujá (jarra 1 L)": "20.00",
    "Coca-Cola lata 300 ml": "6.00", "Fanta lata 300 ml": "6.00", "Água mineral 500 ml": "4.00",
})

st.set_page_config(page_title="Restaurante Temperô", page_icon="🍽️", layout="centered")


# ------------------------------------------------------------- infraestrutura
def estilo() -> None:
    st.markdown("""
        <style>
        .app-header {background: linear-gradient(135deg, #059669 0%, #10b981 100%);
            padding: 18px; border-radius: 16px; color: white; text-align: center;
            margin-bottom: 14px;}
        .app-header h1 {color: #ffffff !important; font-size: 1.6rem; margin: 0;}
        .app-header p {color: #e6f4ea; font-size: 0.9rem; margin: 4px 0 0 0;}
        .stButton>button {border-radius: 12px; font-weight: 700; width: 100%;}
        </style>
        <div class='app-header'><h1>🍽️ Restaurante Temperô</h1>
        <p>Sistema de Gestão Integrada</p></div>
    """, unsafe_allow_html=True)


def garantir_dados_iniciais(conn) -> None:
    """Na primeira execução, aplica a mesma carga inicial do scripts/seed.py."""
    if UsuarioRepository(conn).obter_por_login("gestor") is None:
        spec = importlib.util.spec_from_file_location("seed", RAIZ / "scripts" / "seed.py")
        seed = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(seed)
        with open(CAMINHO_DADOS, encoding="utf-8") as arquivo:
            seed.carregar_dados_iniciais(conn, json.load(arquivo))


def montar(conn) -> SimpleNamespace:
    clientes = ClienteRepository(conn)
    funcionarios = FuncionarioRepository(conn)
    pedidos = PedidoRepository(conn, clientes)
    entregas = EntregaRepository(conn, pedidos, funcionarios)
    movs = MovimentacaoRepository(conn)
    fechs = FechamentoRepository(conn)
    pagamentos = PagamentoRepository(conn, funcionarios, movs)
    return SimpleNamespace(
        clientes=clientes, funcionarios=funcionarios, usuarios=UsuarioRepository(conn),
        svc_pedidos=PedidoService(pedidos, clientes),
        svc_entregas=EntregaService(entregas, pedidos),
        svc_caixa=CaixaService(movs, fechs, pagamentos),
    )


def tentar(funcao):
    """Executa uma ação; regra de negócio violada vira mensagem, sem derrubar a tela."""
    try:
        return True, funcao()
    except (ErroDeDominio, sqlite3.IntegrityError) as erro:
        st.error(str(erro))
        return False, None


def avisar(mensagem: str, nivel: str = "success") -> None:
    """Guarda um aviso para aparecer após o st.rerun()."""
    st.session_state["avisos"] = st.session_state.get("avisos", []) + [(nivel, mensagem)]


def mostrar_avisos() -> None:
    avisos = st.session_state.get("avisos", [])
    st.session_state["avisos"] = []
    for nivel, mensagem in avisos:
        (st.warning if nivel == "warning" else st.success)(mensagem)


# ----------------------------------------------------------------- telas
def tela_login(s) -> None:
    with st.form("form_login"):
        login = st.text_input("Usuário", key="login_usuario")
        senha = st.text_input("Senha", type="password", key="login_senha")
        entrar = st.form_submit_button("Entrar")
    if entrar:
        usuario = s.usuarios.autenticar(login, senha)
        if usuario is None:
            st.error("Usuário ou senha inválidos.")
        else:
            st.session_state["login"] = usuario.login
            st.rerun()
    st.caption("Demonstração: gestor/gestor123 · caixa/caixa123 · atendente/atend123 · "
               "cozinha/cozinha123 · entregador/entrega123")


def aba_novo_pedido(s, usuario) -> None:
    st.subheader("Novo pedido")
    canal = Canal(st.selectbox("Canal de origem", [c.value for c in Canal], key="novo_canal"))
    modalidade = Modalidade(st.radio("Modalidade", [m.value for m in Modalidade],
                                     horizontal=True, key="novo_modalidade"))

    busca = st.text_input("Buscar cliente (telefone ou nome)", key="novo_busca")
    cliente = None
    encontrados = s.svc_pedidos.buscar_clientes(busca) if busca.strip() else []
    if encontrados:
        rotulos = {c.id_cliente: f"{c.nome} - {c.telefone}" for c in encontrados}
        escolhido = st.selectbox("Cliente", list(rotulos), format_func=rotulos.get,
                                 key="novo_cliente")
        cliente = s.clientes.obter(escolhido)
        if modalidade is Modalidade.ENTREGA and not cliente.possui_endereco_valido():
            st.warning("Cliente sem endereço válido: a entrega não poderá ser concluída (RN04).")
    elif busca.strip():
        st.info("Nenhum cliente encontrado. Cadastre abaixo.")

    with st.expander("➕ Cadastrar novo cliente"):
        with st.form("form_cliente", clear_on_submit=True):
            nome = st.text_input("Nome", key="cli_nome")
            telefone = st.text_input("Telefone com DDD", key="cli_telefone")
            endereco = st.text_input("Endereço completo", key="cli_endereco")
            referencia = st.text_input("Ponto de referência", key="cli_referencia")
            if st.form_submit_button("Cadastrar cliente"):
                ok, _ = tentar(lambda: s.svc_pedidos.cadastrar_cliente(
                    nome, telefone, endereco, referencia))
                if ok:
                    avisar(f"Cliente {nome} cadastrado. Busque pelo telefone para usá-lo.")
                    st.rerun()

    itens = st.session_state.setdefault("itens_novo", [])
    col_produto, col_qtd = st.columns([3, 1])
    produto = col_produto.selectbox("Produto", list(CARDAPIO), key="novo_produto")
    quantidade = col_qtd.number_input("Qtd", min_value=1, value=1, step=1, key="novo_qtd")
    obs_item = st.text_input("Observação do item (opcional)", key="novo_obs_item")
    if st.button("➕ Adicionar item"):
        itens.append({"produto": produto, "quantidade": int(quantidade),
                      "valor_unitario": CARDAPIO[produto], "observacao": obs_item})
        st.rerun()

    total = Decimal("0.00")
    for i, item in enumerate(itens):
        col_texto, col_remover = st.columns([5, 1])
        subtotal = dinheiro(item["valor_unitario"]) * item["quantidade"]
        col_texto.write(f"{item['quantidade']}x {item['produto']} — R$ {subtotal:.2f}")
        if col_remover.button("🗑️", key=f"remover_{i}"):
            itens.pop(i)
            st.rerun()
        total += subtotal
    if itens:
        st.markdown(f"**Total: R$ {total:.2f}**")

    mesa = st.text_input("Mesa (salão/balcão)", key="novo_mesa")
    observacoes = st.text_input("Observações para a cozinha", key="novo_observacoes")
    if st.button("✅ Registrar pedido", type="primary"):
        ok, pedido = tentar(lambda: s.svc_pedidos.registrar_pedido(
            canal, modalidade, list(itens), cliente, mesa, observacoes))
        if ok:
            st.session_state["itens_novo"] = []
            avisar(f"Pedido #{pedido.id_pedido} registrado — R$ {pedido.total:.2f}")
            st.rerun()


def aba_cozinha(s, usuario) -> None:
    st.subheader("Fila de produção")
    fila = s.svc_pedidos.fila_producao()
    if not fila:
        st.info("Nenhum pedido ativo.")
        return
    pode_atualizar = usuario.tem_permissao("pedidos.atualizar_status")
    for pedido in fila:
        with st.container(border=True):
            minutos = int((datetime.now() - pedido.data_hora).total_seconds() // 60)
            origem = pedido.cliente.nome if pedido.cliente else f"Mesa {pedido.mesa}"
            st.markdown(f"**#{pedido.id_pedido} · {pedido.status.value}** — "
                        f"{pedido.canal.value} · {pedido.modalidade.value}")
            st.caption(f"{origem} · há {minutos} min · R$ {pedido.total:.2f}")
            for item in pedido.itens:
                st.write(f"• {item}" + (f" ({item.observacao})" if item.observacao else ""))
            if pedido.observacoes:
                st.write(f"📝 {pedido.observacoes}")
            if not pode_atualizar:
                continue
            for novo in sorted(pedido.transicoes_permitidas(), key=lambda x: x.value):
                if novo is StatusPedido.SAIU_PARA_ENTREGA:
                    continue  # quem coloca em rota é a aba Entregas
                rotulo = "✖ Cancelar" if novo is StatusPedido.CANCELADO else f"→ {novo.value}"
                if st.button(rotulo, key=f"pedido_{pedido.id_pedido}_{novo.name}"):
                    ok, _ = tentar(lambda: s.svc_pedidos.atualizar_status(pedido, novo, usuario))
                    if ok:
                        st.rerun()


def aba_entregas(s, usuario) -> None:
    st.subheader("Entregas")
    if usuario.tem_permissao("entregas.atribuir"):
        st.markdown("##### 1. Triagem e atribuição")
        triagem = s.svc_entregas.triar_pedidos_para_entrega()
        entregadores = {f.id_funcionario: f.nome for f in s.funcionarios.listar(apenas_ativos=True)
                        if f.eh_entregador()}
        if not triagem:
            st.caption("Nenhum pedido de entrega aguardando entregador.")
        for pedido in triagem:
            with st.container(border=True):
                endereco = (pedido.cliente.endereco if pedido.cliente and pedido.cliente.endereco
                            else "SEM ENDEREÇO")
                st.markdown(f"**#{pedido.id_pedido}** · {pedido.status.value} · {endereco}")
                if not entregadores:
                    st.warning("Cadastre um funcionário com cargo 'Entregador'.")
                    continue
                escolhido = st.selectbox("Entregador", list(entregadores),
                                         format_func=entregadores.get,
                                         key=f"entregador_{pedido.id_pedido}")
                if st.button("Atribuir entregador", key=f"atribuir_{pedido.id_pedido}"):
                    ok, _ = tentar(lambda: s.svc_entregas.atribuir_entregador(
                        pedido, s.funcionarios.obter(escolhido)))
                    if ok:
                        avisar(f"Entregador atribuído ao pedido #{pedido.id_pedido}.")
                        st.rerun()

    st.markdown("##### 2. Fila de pendências")
    pode_operar = usuario.tem_permissao("entregas.confirmar")
    pendencias = s.svc_entregas.fila_pendencias()
    if not pendencias:
        st.caption("Nenhuma entrega aguardando coleta ou em rota.")
    for entrega in pendencias:
        with st.container(border=True):
            quem = entrega.entregador.nome if entrega.entregador else "—"
            st.markdown(f"**#{entrega.pedido.id_pedido}** · {entrega.status.value} · {quem}")
            if not pode_operar:
                continue
            chave = entrega.pedido.id_pedido
            if entrega.status is StatusEntrega.AGUARDANDO_COLETA:
                if st.button("🛵 Iniciar rota", key=f"rota_{chave}"):
                    ok, _ = tentar(lambda: s.svc_entregas.iniciar_rota(entrega))
                    if ok:
                        st.rerun()
            elif entrega.status is StatusEntrega.EM_ROTA:
                if st.button("✅ Confirmar entrega (online)", key=f"online_{chave}"):
                    ok, _ = tentar(lambda: s.svc_entregas.confirmar_entrega(entrega, online=True))
                    if ok:
                        st.rerun()
                if st.button("📴 Confirmar OFFLINE", key=f"offline_{chave}"):
                    ok, _ = tentar(lambda: s.svc_entregas.confirmar_entrega(entrega, online=False))
                    if ok:
                        avisar("Confirmação salva localmente (pendente de sincronização).", "warning")
                        st.rerun()
                if st.button("⚠️ Registrar ocorrência", key=f"ocorrencia_{chave}"):
                    ok, _ = tentar(lambda: s.svc_entregas.registrar_ocorrencia(entrega))
                    if ok:
                        st.rerun()

    st.markdown("##### 3. Sincronização offline")
    pendentes = s.svc_entregas.pendentes_de_sincronizacao()
    st.caption(f"{len(pendentes)} confirmação(ões) offline aguardando sincronização.")
    if pendentes and pode_operar and st.button("🔄 Sincronizar agora"):
        registros = [{"id_pedido": e.pedido.id_pedido, "timestamp_local": e.data_hora}
                     for e in pendentes]
        ok, resultado = tentar(lambda: s.svc_entregas.sincronizar(registros))
        if ok:
            avisar(f"Sincronizadas: {resultado['aplicados']} · duplicadas ignoradas: "
                   f"{resultado['duplicados']}")
            st.rerun()


def aba_caixa(s, usuario) -> None:
    st.subheader("Caixa")
    st.metric("Saldo esperado (período aberto)", f"R$ {s.svc_caixa.saldo_esperado():.2f}")

    if usuario.tem_permissao("caixa.registrar"):
        with st.form("form_movimentacao", clear_on_submit=True):
            tipo = st.radio("Tipo", [t.value for t in TipoMovimentacao], horizontal=True, key="mov_tipo")
            valor = st.text_input("Valor (R$)", key="mov_valor")
            descricao = st.text_input("Descrição", key="mov_descricao")
            categoria = st.text_input("Categoria (ex.: Vendas, Insumos)", key="mov_categoria")
            if st.form_submit_button("Registrar movimentação"):
                ok, _ = tentar(lambda: s.svc_caixa.registrar_movimentacao(
                    TipoMovimentacao(tipo), valor, descricao, categoria))
                if ok:
                    avisar("Movimentação registrada.")
                    st.rerun()

    st.markdown("##### Extrato")
    col_de, col_ate = st.columns(2)
    inicio = col_de.date_input("De", value=date.today().replace(day=1), key="extrato_de")
    fim = col_ate.date_input("Até", value=date.today(), key="extrato_ate")
    col_tipo, col_cat = st.columns(2)
    tipo_filtro = col_tipo.selectbox("Tipo", ["Todos"] + [t.value for t in TipoMovimentacao],
                                     key="filtro_tipo")
    categoria_filtro = col_cat.text_input("Categoria", key="filtro_categoria")
    extrato = s.svc_caixa.consultar_extrato(
        datetime.combine(inicio, time.min), datetime.combine(fim, time(23, 59, 59)),
        None if tipo_filtro == "Todos" else TipoMovimentacao(tipo_filtro),
        categoria_filtro.strip() or None)
    if extrato:
        st.dataframe([{"Data/hora": f"{m.data_hora:%d/%m/%Y %H:%M}", "Tipo": m.tipo.value,
                       "Valor": f"R$ {m.valor:.2f}", "Descrição": m.descricao,
                       "Categoria": m.categoria, "Período fechado": "Sim" if m.fechada else "Não"}
                      for m in extrato], hide_index=True)
    else:
        st.caption("Nenhuma movimentação no filtro.")

    if usuario.tem_permissao("caixa.fechar"):
        st.markdown("##### Fechamento de caixa")
        with st.form("form_fechamento"):
            fisico = st.text_input("Saldo físico apurado (R$)", key="fisico")
            if st.form_submit_button("🔒 Fechar caixa"):
                ok, fechamento = tentar(lambda: s.svc_caixa.fechar_caixa(fisico, usuario))
                if ok:
                    nivel = ("success" if fechamento.situacao is SituacaoCaixa.CONFERIDO
                             else "warning")
                    avisar(str(fechamento), nivel)
                    st.rerun()
    fechamentos = s.svc_caixa.consultar_fechamentos()
    if fechamentos:
        st.markdown("##### Fechamentos anteriores")
        st.dataframe([{"Data/hora": f"{f.data_hora:%d/%m/%Y %H:%M}", "Responsável": f.responsavel,
                       "Esperado": f"R$ {f.saldo_esperado:.2f}", "Físico": f"R$ {f.saldo_fisico:.2f}",
                       "Diferença": f"R$ {f.diferenca:.2f}", "Situação": f.situacao.value}
                      for f in fechamentos], hide_index=True)


def aba_folha(s, usuario) -> None:
    st.subheader("Funcionários e pagamentos")
    with st.expander("➕ Cadastrar funcionário"):
        with st.form("form_funcionario", clear_on_submit=True):
            nome = st.text_input("Nome completo", key="func_nome")
            cargo = st.text_input("Cargo (ex.: Entregador, Cozinheira)", key="func_cargo")
            if st.form_submit_button("Cadastrar funcionário"):
                ok, _ = tentar(lambda: s.funcionarios.salvar(Funcionario(nome, cargo)))
                if ok:
                    avisar(f"Funcionário {nome} cadastrado.")
                    st.rerun()

    funcionarios = s.funcionarios.listar()
    for func in funcionarios:
        col_info, col_acao = st.columns([3, 1])
        col_info.write(f"{func.nome} — {func.cargo} ({func.status.value})")
        if col_acao.button("Inativar" if func.ativo else "Ativar", key=f"func_{func.id_funcionario}"):
            if func.ativo:
                func.inativar()
            else:
                func.ativar()
            s.funcionarios.salvar(func)
            st.rerun()

    ativos = {f.id_funcionario: f.nome for f in funcionarios if f.ativo}
    if ativos:
        st.markdown("##### Registrar pagamento")
        with st.form("form_pagamento", clear_on_submit=True):
            id_func = st.selectbox("Funcionário", list(ativos), format_func=ativos.get, key="pag_func")
            valor = st.text_input("Valor (R$)", key="pag_valor")
            competencia = st.date_input("Competência", value=date.today(), key="pag_competencia")
            descricao = st.text_input("Descrição (diária, salário, adiantamento)", key="pag_descricao")
            if st.form_submit_button("Registrar (fica Pendente)"):
                ok, _ = tentar(lambda: s.svc_caixa.registrar_pagamento(
                    s.funcionarios.obter(id_func), valor, competencia, descricao))
                if ok:
                    avisar("Pagamento registrado como Pendente.")
                    st.rerun()

    if funcionarios:
        st.markdown("##### Histórico de pagamentos")
        todos = {f.id_funcionario: f.nome for f in funcionarios}
        id_hist = st.selectbox("Funcionário", list(todos), format_func=todos.get, key="hist_func")
        status_hist = st.selectbox("Status", ["Todos"] + [x.value for x in StatusPagamento],
                                   key="hist_status")
        filtro = None if status_hist == "Todos" else StatusPagamento(status_hist)
        for pg in s.svc_caixa.historico_pagamentos(s.funcionarios.obter(id_hist), filtro):
            with st.container(border=True):
                st.write(f"{pg} · competência {pg.competencia:%d/%m/%Y}")
                if pg.comprovante:
                    st.caption(f"📎 {pg.comprovante}")
                if pg.status is StatusPagamento.PENDENTE:
                    if st.button("Marcar como realizado (gera saída no caixa)",
                                 key=f"realizar_{pg.id_pagamento}"):
                        ok, _ = tentar(lambda: s.svc_caixa.realizar_pagamento(pg))
                        if ok:
                            avisar("Pagamento realizado e saída lançada no caixa (RN01).")
                            st.rerun()
                arquivo = st.file_uploader("Comprovante (PDF, JPG ou PNG)",
                                           type=["pdf", "jpg", "jpeg", "png"],
                                           key=f"upload_{pg.id_pagamento}")
                if arquivo is not None and st.button("Anexar comprovante",
                                                     key=f"anexar_{pg.id_pagamento}"):
                    PASTA_COMPROVANTES.mkdir(parents=True, exist_ok=True)
                    destino = PASTA_COMPROVANTES / f"pagamento_{pg.id_pagamento}_{Path(arquivo.name).name}"
                    destino.write_bytes(arquivo.getvalue())
                    ok, _ = tentar(lambda: s.svc_caixa.anexar_comprovante(
                        pg, destino.relative_to(RAIZ).as_posix()))
                    if ok:
                        avisar("Comprovante anexado.")
                        st.rerun()


def aba_historico(s, usuario) -> None:
    st.subheader("Histórico de pedidos")
    col_canal, col_status = st.columns(2)
    canal = col_canal.selectbox("Canal", ["Todos"] + [c.value for c in Canal], key="hist_canal")
    status = col_status.selectbox("Status final", ["Todos", StatusPedido.FINALIZADO.value,
                                                   StatusPedido.CANCELADO.value], key="hist_ped_status")
    termo = st.text_input("Cliente (nome ou telefone)", key="hist_cliente")
    usar_data = st.checkbox("Filtrar por data", key="hist_usar_data")
    data = st.date_input("Data", value=date.today(), key="hist_data") if usar_data else None
    pedidos = s.svc_pedidos.historico(
        data, None, None if canal == "Todos" else Canal(canal),
        None if status == "Todos" else StatusPedido(status))
    if termo.strip():
        ids = {c.id_cliente for c in s.svc_pedidos.buscar_clientes(termo)}
        pedidos = [p for p in pedidos if p.cliente and p.cliente.id_cliente in ids]
    if not pedidos:
        st.caption("Nenhum pedido encontrado.")
        return
    st.dataframe([{"Pedido": f"#{p.id_pedido}", "Data": f"{p.data_hora:%d/%m/%Y %H:%M}",
                   "Cliente/Mesa": p.cliente.nome if p.cliente else f"Mesa {p.mesa}",
                   "Canal": p.canal.value, "Modalidade": p.modalidade.value,
                   "Status": p.status.value, "Total": f"R$ {p.total:.2f}"}
                  for p in pedidos], hide_index=True)


# ------------------------------------------------------------------- main
def main() -> None:
    estilo()
    conn = conectar(str(CAMINHO_BANCO))
    try:
        criar_esquema(conn)
        garantir_dados_iniciais(conn)
        s = montar(conn)
        mostrar_avisos()

        login = st.session_state.get("login")
        usuario = s.usuarios.obter_por_login(login) if login else None
        if usuario is None:
            tela_login(s)
            return

        col_nome, col_sair = st.columns([3, 1])
        col_nome.caption(f"👤 {usuario.descricao()}")
        if col_sair.button("Sair"):
            st.session_state["login"] = None
            st.rerun()

        abas = []
        if usuario.tem_permissao("pedidos.registrar"):
            abas.append(("🧾 Pedido", aba_novo_pedido))
        if usuario.tem_permissao("pedidos.consultar"):
            abas.append(("🍳 Cozinha", aba_cozinha))
        if usuario.tem_permissao("entregas.atribuir") or usuario.tem_permissao("entregas.consultar"):
            abas.append(("🛵 Entregas", aba_entregas))
        if usuario.tem_permissao("caixa.consultar"):
            abas.append(("💰 Caixa", aba_caixa))
        if usuario.tem_permissao("pagamentos.gerenciar"):
            abas.append(("👥 Folha", aba_folha))
        if usuario.tem_permissao("pedidos.consultar"):
            abas.append(("📜 Histórico", aba_historico))

        if not abas:
            st.warning("Seu perfil não tem telas disponíveis.")
            return
        for aba, (_, funcao) in zip(st.tabs([nome for nome, _ in abas]), abas):
            with aba:
                funcao(s, usuario)
    finally:
        conn.close()


if __name__ == "__main__":
    main()