from __future__ import annotations
import sys
import argparse
import json
import logging
from pathlib import Path
from model.input import Input
from engine.presentation_engine import PresentationEngine
from paths import resource_path, DEFAULT_TEMPLATE, DEFAULT_CATALOG, DEFAULT_BIBLE

LOG_FORMAT = "%(asctime)s | %(levelname)s | %(name)s | %(message)s"
CONFIG_PATH = "config.json"
TEMPLATE_PATH = DEFAULT_TEMPLATE
CATALOG_PATH = DEFAULT_CATALOG
BIBLE_PATH = DEFAULT_BIBLE

def load_input_model(json_file: str) -> tuple[Input, dict]:
    json_path = Path(json_file)
    if not json_path.exists():
        raise FileNotFoundError(f"Ficheiro de configuração não encontrado: {json_file}")
    with json_path.open(mode="r", encoding="utf-8") as file:
        data = json.load(file)
    if not isinstance(data, dict):
        raise ValueError(f"Formato inválido no ficheiro de configuração: {json_file}")
    if "data" not in data:
        raise KeyError(f"Chave 'data' ausente no ficheiro de configuração: {json_file}")
    if "files" not in data:
        raise KeyError(f"Chave 'files' ausente no ficheiro de configuração: {json_file}")
    return (Input.from_dict(data["data"]), data["files"])

def parse_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Gerador automático de apresentações ICPC.")
    parser.add_argument("--config", default=CONFIG_PATH, help="Caminho para o ficheiro JSON de configuração.")
    return parser.parse_args()

def _resolve_file(entry: str) -> str:
    candidate = Path(entry)
    if candidate.is_absolute() and candidate.exists():
        return str(candidate)
    if (Path.cwd() / candidate).exists():
        return str(candidate)
    resolved = resource_path(entry)
    return str(resolved)


def add_arguments(args, additional) -> argparse.Namespace:
    args.template = _resolve_file(additional["template"])
    args.catalog = _resolve_file(additional["songs"])
    args.bible = _resolve_file(additional["bible"])

def close_splash():
    if getattr(sys, 'frozen', False):
        import pyi_splash
        pyi_splash.close()

def main() -> None:
    close_splash()
    logging.basicConfig(level=logging.INFO, format=LOG_FORMAT)
    args = parse_arguments()
    data, files = load_input_model(args.config)
    add_arguments(args, files)
    engine = PresentationEngine(args)
    engine.generate(data)
    logging.info("Apresentação gerada com sucesso: %s", data.output_file)

if __name__ == "__main__":
    main()