from sistema.models import Pedido, MovimentacaoCaixa
from sistema.persistence import JsonRepository

class RestauranteService:
    def __init__(self, data_dir="data/"):
        self.pedido_repo = JsonRepository(f"{data_dir}pedidos.json")
        self.caixa_repo = JsonRepository(f"{data_dir}caixa.json")

    def registrar_pedido(self, pedido: Pedido):
        pedidos = self.pedido_repo.carregar()
        pedidos.append(pedido.to_dict())
        self.pedido_repo.salvar(pedidos)
        return True

    def registrar_pagamento_funcionario(self, id_pagamento: str, funcionario_nome: str, valor: float, realizado: bool):
        # RN01: Pagamento de funcionário realizado gera saída automática no Caixa
        if realizado:
            mov = MovimentacaoCaixa(
                id_movimentacao=f"mov_{id_pagamento}",
                tipo="Saida",
                valor=valor,
                descricao=f"Pagamento funcionário: {funcionario_nome}",
                categoria="Folha de Pagamento"
            )
            movimentacoes = self.caixa_repo.carregar()
            movimentacoes.append(mov.to_dict())
            self.caixa_repo.salvar(movimentacoes)
        return True
