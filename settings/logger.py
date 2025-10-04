import logging

def init_logger(nombre="bot"):
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(message)s",
        handlers=[logging.FileHandler(f"{nombre}.log", encoding="utf-8"), logging.StreamHandler()]
    )
