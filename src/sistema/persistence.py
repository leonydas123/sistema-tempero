import json
import os

class JsonRepository:
    def __init__(self, filepath: str):
        self._filepath = filepath
        self._garantir_arquivo()

    def _garantir_arquivo(self):
        diretorio = os.path.dirname(self._filepath)
        if diretorio and not os.path.exists(diretorio):
            os.makedirs(diretorio, exist_ok=True)
        if not os.path.exists(self._filepath):
            with open(self._filepath, 'w', encoding='utf-8') as f:
                json.dump([], f)

    def carregar(self) -> list:
        if not os.path.exists(self._filepath):
            return []
        with open(self._filepath, 'r', encoding='utf-8') as f:
            try:
                return json.load(f)
            except json.JSONDecodeError:
                return []

    def salvar(self, dados: list):
        with open(self._filepath, 'w', encoding='utf-8') as f:
            json.dump(dados, f, ensure_ascii=False, indent=4)
