import pytest
from sistema.models import Cliente, ItemPedido, Pedido, MovimentacaoCaixa
from sistema.services import RestauranteService

def test_cliente_criacao_e_propriedades():
    c = Cliente("c1", "João Silva", "99999-9999", "Rua A, 123", "Próximo à praça")
    assert c.nome == "João Silva"
    assert c.telefone == "99999-9999"
    assert c.endereco == "Rua A, 123"
    assert "João Silva" in str(c)

def test_pedido_entrega_sem_endereco_falha():
    c = Cliente("c2", "Maria", "88888-8888", "")
    with pytest.raises(ValueError, match="RN04"):
        Pedido("p1", c, "WhatsApp", "Entrega")

def test_movimentacao_caixa_invalida():
    with pytest.raises(ValueError):
        MovimentacaoCaixa("m1", "Invalido", 100.0, "Teste", "Outros")

    with pytest.raises(ValueError):
        MovimentacaoCaixa("m2", "Entrada", -50.0, "Teste", "Outros")

def test_service_pagamento_funcionario_gera_caixa(tmp_path):
    d = tmp_path / "data"
    service = RestauranteService(data_dir=str(d) + "/")
    service.registrar_pagamento_funcionario("p01", "Carlos", 1500.0, realizado=True)
    
    caixa_data = service.caixa_repo.carregar()
    assert len(caixa_data) == 1
    assert caixa_data[0]["tipo"] == "Saida"
    assert caixa_data[0]["valor"] == 1500.0
