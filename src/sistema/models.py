from abc import ABC, abstractmethod
from datetime import datetime

class EntidadeBase(ABC):
    def __init__(self, id_str: str):
        self._id = id_str

    @property
    def id(self) -> str:
        return self._id

    @abstractmethod
    def to_dict(self) -> dict:
        pass


class Pessoa(ABC):
    def __init__(self, nome: str, telefone: str):
        self._nome = nome
        self._telefone = telefone

    @property
    def nome(self) -> str:
        return self._nome

    @nome.setter
    def nome(self, valor: str):
        if not valor.strip():
            raise ValueError("O nome não pode ser vazio.")
        self._nome = valor

    @property
    def telefone(self) -> str:
        return self._telefone

    @telefone.setter
    def telefone(self, valor: str):
        self._telefone = valor


class Cliente(Pessoa):
    def __init__(self, id_cliente: str, nome: str, telefone: str, endereco: str, referencia: str = ""):
        super().__init__(nome, telefone)
        self._id_cliente = id_cliente
        self._endereco = endereco
        self._referencia = referencia

    @property
    def id_cliente(self) -> str:
        return self._id_cliente

    @property
    def endereco(self) -> str:
        return self._endereco

    @endereco.setter
    def endereco(self, valor: str):
        self._endereco = valor

    @property
    def referencia(self) -> str:
        return self._referencia

    @referencia.setter
    def referencia(self, valor: str):
        self._referencia = valor

    def __str__(self):
        return f"Cliente: {self.nome} | Tel: {self.telefone} | Endereço: {self.endereco}"

    def __repr__(self):
        return f"Cliente(id_cliente='{self._id_cliente}', nome='{self.nome}')"

    def __eq__(self, outro):
        if isinstance(outro, Cliente):
            return self._id_cliente == outro._id_cliente
        return False

    def to_dict(self):
        return {
            "id_cliente": self._id_cliente,
            "nome": self.nome,
            "telefone": self.telefone,
            "endereco": self._endereco,
            "referencia": self._referencia
        }


class ItemPedido:
    def __init__(self, id_item: str, produto: str, quantidade: int, valor_unitario: float, observacao: str = ""):
        self._id_item = id_item
        self._produto = produto
        self._quantidade = quantidade
        self._valor_unitario = valor_unitario
        self._observacao = observacao

    @property
    def id_item(self) -> str:
        return self._id_item

    @property
    def quantidade(self) -> int:
        return self._quantidade

    @quantidade.setter
    def quantidade(self, valor: int):
        if valor <= 0:
            raise ValueError("A quantidade deve ser maior que zero.")
        self._quantidade = valor

    @property
    def subtotal(self) -> float:
        return self._quantidade * self._valor_unitario

    def to_dict(self):
        return {
            "id_item": self._id_item,
            "produto": self._produto,
            "quantidade": self._quantidade,
            "valor_unitario": self._valor_unitario,
            "observacao": self._observacao,
            "subtotal": self.subtotal
        }


class Pedido:
    def __init__(self, id_pedido: str, cliente: Cliente, canal: str, modalidade: str):
        self._id_pedido = id_pedido
        self._cliente = cliente
        self._canal = canal  # Balcão, Salão, WhatsApp, Instagram
        self._modalidade = modalidade  # Retirada, Local, Entrega
        self._status = "Aguardando Preparo"
        self._itens = []
        self._data_hora = datetime.now().isoformat()

        # RN04: Bloqueio de entrega sem endereço
        if self._modalidade == "Entrega" and not self._cliente.endereco.strip():
            raise ValueError("RN04: Pedidos na modalidade Entrega exigem endereço válido do cliente.")

    @property
    def id_pedido(self) -> str:
        return self._id_pedido

    @property
    def cliente(self) -> Cliente:
        return self._cliente

    @property
    def status(self) -> str:
        return self._status

    @status.setter
    def status(self, novo_status: str):
        status_permitidos = ["Aguardando Preparo", "Em Preparo", "Pronto", "Saiu para Entrega", "Finalizado", "Cancelado"]
        if novo_status not in status_permitidos:
            raise ValueError(f"Status inválido: {novo_status}")
        self._status = novo_status

    @property
    def modalidade(self) -> str:
        return self._modalidade

    def adicionar_item(self, item: ItemPedido):
        self._itens.append(item)

    @property
    def valor_total(self) -> float:
        return sum(item.subtotal for item in self._itens)

    def __str__(self):
        return f"Pedido #{self._id_pedido} [{self._canal}/{self._modalidade}] - Status: {self._status} - Total: R$ {self.valor_total:.2f}"

    def __repr__(self):
        return f"Pedido(id_pedido='{self._id_pedido}', status='{self._status}')"

    def __eq__(self, outro):
        if isinstance(outro, Pedido):
            return self._id_pedido == outro._id_pedido
        return False

    def to_dict(self):
        return {
            "id_pedido": self._id_pedido,
            "cliente": self._cliente.to_dict(),
            "canal": self._canal,
            "modalidade": self._modalidade,
            "status": self._status,
            "data_hora": self._data_hora,
            "itens": [i.to_dict() for i in self._itens],
            "valor_total": self.valor_total
        }


class MovimentacaoCaixa:
    def __init__(self, id_movimentacao: str, tipo: str, valor: float, descricao: str, categoria: str):
        if tipo not in ["Entrada", "Saida"]:
            raise ValueError("O tipo da movimentação deve ser 'Entrada' ou 'Saida'.")
        if valor <= 0:
            raise ValueError("O valor da movimentação deve ser maior que zero.")
        self._id_movimentacao = id_movimentacao
        self._tipo = tipo
        self._valor = valor
        self._descricao = descricao
        self._categoria = categoria
        self._data_hora = datetime.now().isoformat()

    @property
    def id_movimentacao(self) -> str:
        return self._id_movimentacao

    @property
    def tipo(self) -> str:
        return self._tipo

    @property
    def valor(self) -> float:
        return self._valor

    def __str__(self):
        return f"Caixa [{self._tipo}] R$ {self._valor:.2f} - {self._descricao}"

    def __repr__(self):
        return f"MovimentacaoCaixa(id='{self._id_movimentacao}', tipo='{self._tipo}', valor={self._valor})"

    def to_dict(self):
        return {
            "id_movimentacao": self._id_movimentacao,
            "tipo": self._tipo,
            "valor": self._valor,
            "descricao": self._descricao,
            "categoria": self._categoria,
            "data_hora": self._data_hora
        }
