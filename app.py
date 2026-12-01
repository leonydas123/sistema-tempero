"""Demonstração em console do Sistema de Gestão Integrada - Restaurante Temperô.

Executa o fluxo completo do SRS: pedido -> cozinha -> entrega (offline) -> caixa -> folha.
Pré-requisito:  python scripts/seed.py   |   Execução:  python app.py
"""
import sys
from datetime import date, datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
sys.path.insert(0, str(RAIZ / "src"))

from sistema.models.base import (  # noqa: E402
    Canal, Modalidade, StatusPedido, TipoMovimentacao,
)
from sistema.persistence.database import conectar, criar_esquema  # noqa: E402
from sistema.persistence.repositorios import (  # noqa: E402
    ClienteRepository, EntregaRepository, FechamentoRepository, FuncionarioRepository,
    MovimentacaoRepository, PagamentoRepository, PedidoRepository, UsuarioRepository,
)
from sistema.services.caixa_service import CaixaService  # noqa: E402
from sistema.services.pedido_service import EntregaService, PedidoService  # noqa: E402

CAMINHO_BANCO = RAIZ / "data" / "restaurante.db"


def titulo(texto: str) -> None:
    print(f"\n=== {texto} ===")


def main() -> None:
    if not CAMINHO_BANCO.exists():
        sys.exit("Banco não encontrado. Rode primeiro:  python scripts/seed.py")

    conn = conectar(str(CAMINHO_BANCO))
    criar_esquema(conn)
    clientes, funcionarios, usuarios = (
        ClienteRepository(conn), FuncionarioRepository(conn), UsuarioRepository(conn))
    pedidos = PedidoRepository(conn, clientes)
    movs, fechs = MovimentacaoRepository(conn), FechamentoRepository(conn)
    pagamentos = PagamentoRepository(conn, funcionarios, movs)
    entregas = EntregaRepository(conn, pedidos, funcionarios)
    servico_pedidos = PedidoService(pedidos, clientes)
    servico_entregas = EntregaService(entregas, pedidos)
    servico_caixa = CaixaService(movs, fechs, pagamentos)

    titulo("1. Autenticação (RF22)")
    gestor = usuarios.autenticar("gestor", "gestor123")
    cozinheira = usuarios.autenticar("cozinha", "cozinha123")
    if gestor is None or cozinheira is None:
        sys.exit("Usuários de demonstração não encontrados. Rode: python scripts/seed.py")
    print(gestor)
    print(cozinheira)

    titulo("2. Atendente registra pedido de entrega via WhatsApp (RF12, RF15)")
    cliente = servico_pedidos.buscar_clientes("99981370792")[0]
    pedido = servico_pedidos.registrar_pedido(
        Canal.WHATSAPP, Modalidade.ENTREGA,
        [{"produto": "Costela", "quantidade": 2, "valor_unitario": "20.00"},
         {"produto": "Suco de Cajá (jarra)", "quantidade": 1, "valor_unitario": "18.00"}],
        cliente)
    print(pedido)
    for item in pedido.itens:
        print("  -", item)

    titulo("3. Cozinha atualiza o status (RF13, RF14, RF23)")
    servico_pedidos.atualizar_status(pedido, StatusPedido.EM_PREPARO, cozinheira)
    servico_pedidos.atualizar_status(pedido, StatusPedido.PRONTO, cozinheira)
    print("Fila de produção:", [str(p) for p in servico_pedidos.fila_producao()])

    titulo("4. Logística: triagem, entregador e confirmação offline (RF17-RF20)")
    print("Triagem:", [str(p) for p in servico_entregas.triar_pedidos_para_entrega()])
    entregador = next(f for f in funcionarios.listar(apenas_ativos=True) if f.eh_entregador())
    entrega = servico_entregas.atribuir_entregador(pedido, entregador)
    servico_entregas.iniciar_rota(entrega)
    print(entrega)
    servico_entregas.confirmar_entrega(entrega, datetime.now(), online=False)
    print("Pendentes de sincronização:", len(servico_entregas.pendentes_de_sincronizacao()))
    resultado = servico_entregas.sincronizar(
        [{"id_pedido": pedido.id_pedido, "timestamp_local": datetime.now()}])
    print("Sincronização (RN03):", resultado)
    reenvio = servico_entregas.sincronizar(
        [{"id_pedido": pedido.id_pedido, "timestamp_local": datetime.now()}])
    print("Reenvio do mesmo registro:", reenvio)

    titulo("5. Caixa e folha de pagamento (RF01, RF08, RN01)")
    servico_caixa.registrar_movimentacao(
        TipoMovimentacao.ENTRADA, pedido.total, f"Pedido #{pedido.id_pedido}", "Vendas")
    pagamento = servico_caixa.registrar_pagamento(
        entregador, "30.00", date.today(), "Diária de entrega")
    servico_caixa.realizar_pagamento(pagamento)
    print(pagamento)
    print("Saldo esperado em caixa: R$", servico_caixa.saldo_esperado())

    titulo("6. Fechamento de caixa (RF03-RF05, RN02)")
    fechamento = servico_caixa.fechar_caixa(servico_caixa.saldo_esperado(), gestor)
    print(fechamento)
    print("Saldo do novo período:", servico_caixa.saldo_esperado())
    conn.close()


if __name__ == "__main__":
    main()