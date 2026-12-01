import sys
from pathlib import Path

# Garante que o Python consegue aceder aos módulos da pasta src
root_path = Path(__file__).parent.parent
sys.path.append(str(root_path / "src"))

from src import services, persistence

def test_parse_float():
    # Testa se a conversão de números (com vírgula ou ponto) funciona corretamente
    assert services.parse_float("10,5") == 10.5
    assert services.parse_float("20.0") == 20.0
    assert services.parse_float("texto_invalido") == 0.0

def test_configuracao_menu():
    # Testa se a base de dados carrega corretamente o menu diário padrão
    persistence.init_db()
    menu = persistence.carregar_config("menu_diario")
    
    assert isinstance(menu, dict)
    assert "carnes" in menu
    assert "preco_marmita" in menu
    assert menu["preco_marmita"] > 0
