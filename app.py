import sys
from pathlib import Path

# Adiciona a pasta raiz e src ao caminho do Python
root_path = Path(__file__).parent
sys.path.append(str(root_path))
sys.path.append(str(root_path / "src"))

from src import services

if __name__ == "__main__":
    services.main()
