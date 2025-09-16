import pyodbc
import time
import logging
from email_service import sendalert

logger = logging.getLogger('vozatext')

class DatabaseService:
    def __init__(self, config):
        self.config = config
        self.conexion = None
        self.connect()

    def connect(self):
        try:
            self.conexion = pyodbc.connect(f'DRIVER=SQL Server;SERVER={self.config.direccion_servidor};DATABASE={self.config.nombre_bd};UID={self.config.nombre_usuario};PWD={self.config.password};Trusted_Connection=no')
            logger.info("Conexión a la base de datos establecida correctamente")
            return self.conexion
        except Exception as e:
            logger.error(f"Error en la conexión base de datos: {e}")
            sendalert(e, 'Error conexión base de datos', self.config.sender_email, self.config.password2)
            return None

    def get_medios(self, instancias_lista):
        placeholders = ','.join(['?' for _ in instancias_lista])
        query = f"SELECT [NombreMedio],[ID_Medio],[linkStreaming],[RutaGrabacion] FROM [Videoteca_dev].[dbo].[VT_Horarios] WHERE [CercaDe] != 'Deshabilitado' and [Instancia] in ({placeholders})"
        medios = []
        try:
            with self.conexion.cursor() as cursor:
                cursor.execute(query, instancias_lista)
                medios = cursor.fetchall()
                logger.info(f"Se encontraron {len(medios)} medios para procesar")
        except Exception as e:
            logger.error(f"Error al consultar los medios en la db: {e}")
            sendalert(e, "Error al consultar medios vt", self.config.sender_email, self.config.password2)
            self.conexion.rollback()
        return medios

    def get_horarios(self, idMedio, placeholders, instancias_lista):
        query = f"SELECT [Start_Time],[End_Time],[Dias] FROM [Videoteca_dev].[dbo].[VT_Horarios] WHERE ID_Medio = ? and [Instancia] in ({placeholders})"
        horarios = []
        try:
            with self.conexion.cursor() as cursor:
                cursor.execute(query, [idMedio] + instancias_lista)
                horarios = cursor.fetchall()
        except Exception as e:
            logger.error(f"Error al consultar los horarios: {e}")
            self.conexion.rollback()
        return horarios

    def insert_transcript(self, nombreArchivo, linkStreamming, listtext, medio_nombre, medio_id):
        log_prefix = f"MEDIO {medio_id}:{medio_nombre} | ARCHIVO {nombreArchivo}"
        idseñal = nombreArchivo.split("202")[0]
        fecha = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime())
        
        nombreArchivo = nombreArchivo.replace(".aac", "")
        nombreArchivo = nombreArchivo.replace(".mp4", "")
        nombreArchivo = nombreArchivo.replace(".mp3", "")
        nombreArchivo = nombreArchivo.replace(".wav", "")
            
        try:
            logger.info(f"¦ Insertando en BD: {idseñal} | Texto: {listtext[:50]}...")
            
            with self.conexion.cursor() as cursor:
                cursor.execute("INSERT INTO dev_voicetotext(IdMedio, NombreMedio, FechaCorte, Texto, FechaInsersion, LinkStreamming) VALUES (?, ?, ?, ?, ?, ?)",
                              (idseñal, nombreArchivo, fecha, listtext, fecha, linkStreamming))
            self.conexion.commit()
            return True
        except Exception as e:    
            logger.error(f"¦ Error al insertar transcripción en la BD: {e}")
            sendalert(e, f"Error al insertar transcripción de {medio_nombre} - {nombreArchivo}", self.config.sender_email, self.config.password2)
            self.conexion.rollback()
            return False

    def insert_transcript_individual(self, nombreArchivo, linkStreamming, listtext, medio_nombre, medio_id, archivo_original):
        log_prefix = f"MEDIO {medio_id}:{medio_nombre} | ARCHIVO {nombreArchivo}"
        
        nombreArchivo_clean = nombreArchivo
        for ext in [".aac", ".mp4", ".mp3", ".wav"]:
            if nombreArchivo_clean.endswith(ext):
                nombreArchivo_clean = nombreArchivo_clean[:-len(ext)]
                break
        
        try:
            import re
            
            match = re.match(r'^(\d+)(\d{8})_(\d{6})_part_(\d+)$', nombreArchivo_clean)
            
            if match:
                idseñal = match.group(1)
                fecha_parte = match.group(2)
                hora_parte = match.group(3)
                numero_parte = match.group(4)
                
                logger.info(f"¦ ID Señal extraído: {idseñal}")
                logger.info(f"¦ Parte número: {numero_parte}")
            else:
                base_part = nombreArchivo_clean.replace('_part_1', '').replace('_part_2', '')
                idseñal = base_part.split("202")[0] if "202" in base_part else base_part[:5]
                logger.warning(f"¦ Usando método fallback para extraer ID señal: {idseñal}")
        
        except Exception as e:
            base_part = nombreArchivo_clean.replace('_part_1', '').replace('_part_2', '')
            idseñal = base_part.split("202")[0] if "202" in base_part else base_part[:5]
            logger.warning(f"¦ Error extrayendo ID señal, usando fallback: {idseñal}")
        
        fecha = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime())
        
        try:
            logger.info(f"¦ Insertando parte individual en BD:")
            logger.info(f"¦   - ID Señal: {idseñal}")
            logger.info(f"¦   - Nombre Archivo (con part): {nombreArchivo_clean}")  
            logger.info(f"¦   - Texto (primeros 50 chars): {listtext[:50]}...")
            
            with self.conexion.cursor() as cursor:
                cursor.execute("INSERT INTO dev_voicetotext(IdMedio, NombreMedio, FechaCorte, Texto, FechaInsersion, LinkStreamming) VALUES (?, ?, ?, ?, ?, ?)",
                              (idseñal, nombreArchivo_clean, fecha, listtext, fecha, linkStreamming))
            self.conexion.commit()
            return True
        except Exception as e:    
            logger.error(f"¦ Error al insertar transcripción individual en la BD: {e}")
            sendalert(e, f"Error al insertar transcripción individual de {medio_nombre} - {nombreArchivo_clean}", self.config.sender_email, self.config.password2)
            self.conexion.rollback()
            return False

    def check_exists(self, nombre_sin_extension):
        try:
            with self.conexion.cursor() as cursor:
                cursor.execute("SELECT [NombreMedio] FROM dev_voicetotext WHERE NombreMedio = ?", nombre_sin_extension)
                return cursor.fetchone() is not None
        except:
            return False