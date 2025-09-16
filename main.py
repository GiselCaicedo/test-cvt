import os
import time
import logging
from datetime import datetime

from config import Config, setup_logging
from services.database_service import DatabaseService
from services.transcription_service import TranscriptionService
from utils.media_processor import process_media
from utils.schedule_utils import is_schedule_active_now
from services.email_service import sendalert

os.system("title Voz a texto openai")

print("**************************************")
print("*******____________________***********")
print("*******|VOZ_A_TEXTO_OPENAI|***********")
print("*******____________________***********")

logger = setup_logging()
config = Config()
database_service = DatabaseService(config)
transcription_service = TranscriptionService(config)

listadoTraducidos = []
listadoTraducidos.append("centinela1")
print(f"Instancia actual: {config.instancia}")
logging.info(f"Iniciando servicio de voz a texto en instancia: {config.instancia}")

instancias_lista = config.instancia.split(',')
placeholders = ','.join(['?' for _ in instancias_lista])
medios = database_service.get_medios(instancias_lista)

def job_continuous(force_process_pending=False):
    try:
        now = datetime.now()
        hora_actual = now.time()
        dia_actual = now.isoweekday()
        
        if force_process_pending:
            logging.info(f"Iniciando ciclo de procesamiento FORZADO - Hora actual: {hora_actual.strftime('%H:%M:%S')}, Día: {dia_actual}")
        else:
            logging.info(f"Iniciando ciclo de procesamiento - Hora actual: {hora_actual.strftime('%H:%M:%S')}, Día: {dia_actual}")
        
        total_procesados = 0
        medios_por_procesar = []
        
        if force_process_pending:
            medios_por_procesar = medios
            logger.info(f"Modo forzado: procesando todos los {len(medios)} medios")
        else:
            for medio in medios:
                nombremedio = medio[0]
                idMedio = medio[1]
                
                horarios = database_service.get_horarios(idMedio, placeholders, instancias_lista)

                if len(horarios) == 0:
                    horarios = [('04:00:00', '10:00:00', ''), ('11:00:00', '14:00:00', '')]

                horario_activo, horario_actual = is_schedule_active_now(horarios, hora_actual, dia_actual)
                
                if horario_activo:
                    medios_por_procesar.append(medio)
                    dias_str = f" (días: {horario_actual[2]})" if len(horario_actual) > 2 and horario_actual[2] else ""
                    logger.info(f"MEDIO {idMedio}:{nombremedio} activo (franja {horario_actual[0]}-{horario_actual[1]}{dias_str})")
                else:
                    logger.info(f"MEDIO {idMedio}:{nombremedio} inactivo (fuera de horario o día)")
            
            logger.info(f"Medios con horario activo: {len(medios_por_procesar)} de {len(medios)}")
        
        for medio in medios_por_procesar:
            try:
                if process_media(medio, database_service, transcription_service, listadoTraducidos, config, force_process_pending):
                    total_procesados += 1
            except Exception as e:
                logging.error(f"Error al procesar medio {medio[0]} (ID: {medio[1]}): {e}")
                print(f"Error al procesar medio {medio[0]}: {e}")
        
        if total_procesados > 0:
            if force_process_pending:
                logging.info(f"Ciclo forzado completado. Se procesaron archivos en {total_procesados} medios")
            else:
                logging.info(f"Ciclo completado. Se procesaron archivos en {total_procesados} medios")
        else:
            if force_process_pending:
                logging.info("Ciclo forzado completado. No se procesaron archivos en ningún medio")
            else:
                logging.info("Ciclo completado. No se procesaron archivos en ningún medio")
            
        print("\n**************************************")
        print("**************************************")
        print("*********voz_a_texto_open_ai**********")
        print("**************************************")

    except Exception as e:
        logging.error(f"Error en el proceso de transcripción: {e}")
        sendalert(e, f"Proceso de transcripción", config.sender_email, config.password2)
        print('Hubo un error en el proceso principal')
        print(e)

def run_continuous():
    logging.info("Iniciando ejecución continua")
    while True:
        try:
            start_time = time.time()
            job_continuous()
            elapsed_time = time.time() - start_time
            
            if elapsed_time < 60:
                wait_time = 60 - elapsed_time
                logging.info(f"Ciclo completado en {elapsed_time:.2f} segundos. Esperando {wait_time:.2f} segundos antes del siguiente ciclo")
                time.sleep(wait_time)
            else:
                logging.info(f"Ciclo completado en {elapsed_time:.2f} segundos. Iniciando siguiente ciclo inmediatamente")
                
        except KeyboardInterrupt:
            logging.info("Proceso interrumpido por el usuario")
            print("Proceso interrumpido por el usuario")
            break
        except Exception as e:
            logging.error(f"Error en el ciclo principal: {e}")
            print(f"Error en el ciclo principal: {e}")
            time.sleep(60)

if __name__ == "__main__":
    print("Iniciando el proceso de transcripción...")
    try:
        logging.info("PRIMERA EJECUCIÓN: Procesando archivos pendientes")
        job_continuous(force_process_pending=True)
        
        logging.info("Iniciando proceso continuo")
        run_continuous()
    except KeyboardInterrupt:
        print("Proceso interrumpido por el usuario")
        logging.info("Proceso interrumpido por el usuario")
    except Exception as e:
        print(f"Error fatal en el proceso principal: {e}")
        logging.critical(f"Error fatal en el proceso principal: {e}")
        sendalert(e, "Error fatal en el proceso principal", config.sender_email, config.password2)