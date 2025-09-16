import os
import time
import torch
import logging
from faster_whisper import WhisperModel
from file_utils import get_related_parts, is_latest_file_in_folder, get_base_filename
from email_service import sendalert

logger = logging.getLogger('vozatext')

class TranscriptionService:
    def __init__(self, config):
        self.config = config
        self.model = WhisperModel(config.model_size, device="cuda", compute_type="float16")
        logger.info("Modelo cargado correctamente")

    def transcribe_file(self, file_path, linkStreamming, database_service, nombreArchivo, medio_nombre, medio_id):
        log_prefix = f"MEDIO {medio_id}:{medio_nombre} | ARCHIVO {nombreArchivo}"
        
        logger.info("+-----------------------------------------------------")
        logger.info(f"¦ INICIANDO TRANSCRIPCIÓN | {log_prefix}")
        logger.info("+-----------------------------------------------------")
        
        tiempo_inicio = time.time()
        
        try:
            directory = os.path.dirname(file_path)
            filename = os.path.basename(file_path)
            
            related_files = get_related_parts(filename, directory)
            logger.info(f"¦ Archivos relacionados encontrados: {len(related_files)}")
            
            if len(related_files) > 1:
                logger.info(f"¦ Procesando archivo multi-parte con {len(related_files)} segmentos")
                logger.info(f"¦ MODO: Transcripciones individuales por parte")
                
                partes_procesadas = 0
                
                for part_file in related_files:
                    part_path = os.path.join(directory, part_file)
                    
                    if not os.path.exists(part_path):
                        logger.error(f"¦ El archivo parte no existe: {part_path}")
                        continue
                    
                    part_name_without_ext = os.path.splitext(part_file)[0]
                    
                    if database_service.check_exists(part_name_without_ext):
                        logger.info(f"¦ Parte ya existe en BD: {part_file}")
                        partes_procesadas += 1
                        continue
                    
                    logger.info(f"¦ Transcribiendo parte individual: {part_file}")
                    
                    try:
                        segments, info = self.model.transcribe(
                            part_path,
                            beam_size=5,
                            language='es',
                            vad_filter=False,
                            word_timestamps=True,
                            temperature=0,
                            condition_on_previous_text=True,
                            initial_prompt="Este es un programa de radio en español. Transcribir todo el contenido completo."
                        )
                        
                        segments_list = []
                        total_duration = 0
                        
                        for segment in segments:
                            total_duration = max(total_duration, segment.end)
                            segments_list.append(f"<{segment.start}> {segment.text} <{segment.end}>")
                        
                        transcript = "|".join(segments_list)
                        
                        part_link = f"{linkStreamming.rsplit('/', 1)[0]}/{part_file}"
                        
                        result = database_service.insert_transcript_individual(part_name_without_ext, part_link, transcript, medio_nombre, medio_id, part_file)
                        
                        if result:
                            logger.info(f"¦ Parte transcrita e insertada: {part_file}")
                            partes_procesadas += 1
                        else:
                            logger.error(f"¦ Error insertando parte: {part_file}")
                            
                    except Exception as e:
                        logger.error(f"¦ Error transcribiendo parte {part_file}: {e}")
                        continue
                
                tiempo_fin = time.time()
                tiempo_transcripcion = tiempo_fin - tiempo_inicio
                
                logger.info(f"¦ Procesamiento multi-parte completado en {tiempo_transcripcion:.2f} segundos")
                logger.info(f"¦ Partes procesadas exitosamente: {partes_procesadas}/{len(related_files)}")
                logger.info("+-----------------------------------------------------")
                
                return partes_procesadas > 0
                
            else:
                if not os.path.exists(file_path):
                    logger.error(f"¦ El archivo no existe en la ruta {file_path}")
                    logger.info("+-----------------------------------------------------")
                    return False
                
                file_size_mb = 0
                try:
                    file_size_bytes = os.path.getsize(file_path)
                    file_size_mb = file_size_bytes / (1024 * 1024)
                    logger.info(f"¦ Tamaño del archivo: {file_size_mb:.2f} MB")
                    
                    if file_size_mb < 7.0 and is_latest_file_in_folder(file_path):
                        logger.warning(f"¦ Archivo en grabación, omitiendo")
                        logger.info("+-----------------------------------------------------")
                        return False
                except Exception as e:
                    logger.warning(f"¦ No se pudo verificar el tamaño del archivo: {e}")
                
                logger.info(f"¦ Iniciando proceso con modelo Whisper")
                
                segments, info = self.model.transcribe(
                    file_path,
                    beam_size=5,
                    language='es',
                    vad_filter=False,
                    word_timestamps=True,
                    temperature=0,
                    condition_on_previous_text=True,
                    initial_prompt="Este es un programa de radio en español. Transcribir todo el contenido completo."
                )
                
                segments_list = []
                total_duration = 0
                segment_count = 0
                
                for segment in segments:
                    segment_count += 1
                    total_duration = max(total_duration, segment.end)
                    segments_list.append(f"<{segment.start}> {segment.text} <{segment.end}>")
                
                transcript = "|".join(segments_list)
                total_audio_duration = total_duration
                
                tiempo_fin = time.time()
                tiempo_transcripcion = tiempo_fin - tiempo_inicio
                
                logger.info(f"¦ Transcripción completada en {tiempo_transcripcion:.2f} segundos")
                logger.info(f"¦ Duración audio transcrito: {total_audio_duration:.2f}s ({total_audio_duration/60:.2f} min)")
                
                if total_audio_duration < 600:
                    mensaje = f"La transcripción duró menos de 10 minutos ({total_audio_duration/60:.2f} min)"
                    logger.warning(f"¦ {mensaje}")
                    sendalert(mensaje, f"Transcripción incompleta - {medio_nombre}", self.config.sender_email, self.config.password2)

                result = database_service.insert_transcript(nombreArchivo, linkStreamming, transcript, medio_nombre, medio_id)
                if result:
                    logger.info(f"¦ Transcripción insertada correctamente en la BD")
                logger.info("+-----------------------------------------------------")
                return result
       
        except Exception as e:
            logger.error(f"¦ Error en la transcripción: {e}")
            logger.info("+-----------------------------------------------------")
            sendalert(e, f"Error en la transcripción de {medio_nombre} - {nombreArchivo}", self.config.sender_email, self.config.password2)
            return False