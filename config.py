import os
import logging
from dotenv import load_dotenv

load_dotenv()

class Config:
    def __init__(self):
        self.direccion_servidor = os.getenv('DB_SERVER')
        self.nombre_bd = os.getenv('DB_NAME')
        self.nombre_usuario = os.getenv('DB_USER')
        self.password = os.getenv('DB_PASSWORD')
        self.instancia = os.getenv('VT_INSTANCE')
        self.sender_email = os.getenv('USER')
        self.password2 = os.getenv('PASSWORD')
        self.model_size = "large-v3-turbo"

def setup_logging():
    logging.basicConfig(
        filename='vozatext.log', 
        level=logging.INFO,
        format='%(asctime)s | %(levelname)7s | %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )

    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.INFO)
    console_formatter = logging.Formatter('%(message)s')
    console_handler.setFormatter(console_formatter)

    logger = logging.getLogger('vozatext')
    logger.addHandler(console_handler)
    logger.propagate = False
    
    return logger