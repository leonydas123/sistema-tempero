class ItemEstoque:
    def __init__(self, id, item, categoria, subcategoria, qtd, unidade, preco_unitario, ordem, imagem_path):
        self.id = id
        self.item = item
        self.categoria = categoria
        self.subcategoria = subcategoria
        self.qtd = qtd
        self.unidade = unidade
        self.preco_unitario = preco_unitario
        self.ordem = ordem
        self.imagem_path = imagem_path

class Pedido:
    def __init__(self, id, data, cliente, telefone, horario_retirada, pedido, total, pagamento, estado):
        self.id = id
        self.data = data
        self.cliente = cliente
        self.telefone = telefone
        self.horario_retirada = horario_retirada
        self.pedido = pedido
        self.total = total
        self.pagamento = pagamento
        self.estado = estado
