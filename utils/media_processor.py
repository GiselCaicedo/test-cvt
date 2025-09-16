import os
import logging
from datetime import datetime, timedelta, date
from file_utils import validate_filename_format, get_base_filename, extract_date_time_from_filename, get_related_parts
from schedule_utils import is_file_in_schedule, is_schedule_active_now
from services.email_service import sendalert

logger = logging.getLogger('vozatext')

def verificar_archivo_procesado_individual(database_service, filename, directory):
    related_files = get_related_parts(filename, directory)
    
    if len(related_files) <= 1:
        nombre_sin_extension = get_base_filename(filename)
        return database_service.check_exists(nombre_sin_extension)
    
    partes_procesadas = 0
    for part_file in related_files:
        part_name_without_ext = os.path.splitext(part_file)[0]
        if database_service.check_exists(part_name_without_ext):
            partes_procesadas += 1
    
    return partes_procesadas == len(related_files)

def check_time_range_files(idMedio, rutaGrabacion, linkStreamming, start_time, end_time, medio_nombre, transcription_service, database_service, listadoTraducidos, config):
    logger.info("+-----------------------------------------------------")
    logger.info(f"¦ VERIFICACIÓN ESPECIAL | MEDIO {idMedio}:{medio_nombre}")
    logger.info(f"¦ Franja horaria: {start_time} - {end_time}")
    logger.info("+-----------------------------------------------------")
    
    today = date.today()
    fecha_str = today.strftime("%Y%m%d")
    
    if idMedio == 31111:
        with os.scandir(rutaGrabacion) as ficheros:
            archivos_franja = []
            processed_base_names = set()
            
            patron_base = f"{idMedio}{fecha_str}_"
            hora_inicio_str = datetime.strptime(start_time, "%H:%M:%S").time()
            tiempo_extra = timedelta(minutes=15)

            hora_datetime_inicio = datetime.combine(datetime.today(), hora_inicio_str)
            hora_inicio_datetime = hora_datetime_inicio - tiempo_extra
            hora_inicio = hora_inicio_datetime.time()

            print('Hora después de sumar 15 min:', hora_fin)
            cruza_medianoche = hora_inicio > hora_fin
            
            for fichero in ficheros:
                if fichero.name.endswith((".aac", ".mp4", ".mp3", ".wav")):
                    base_name = get_base_filename(fichero.name)
                    
                    if base_name in processed_base_names:
                        continue
                    
                    try:
                        if patron_base in base_name:
                            hora_str = base_name.split('_')[1]
                            if len(hora_str) == 6:
                                hora_archivo = datetime.strptime(hora_str, "%H%M%S").time()
                                
                                en_franja = False
                                if cruza_medianoche:
                                    en_franja = hora_archivo >= hora_inicio or hora_archivo <= hora_fin
                                else:
                                    en_franja = hora_inicio <= hora_archivo <= hora_fin
                                
                                if en_franja:
                                    related_files = get_related_parts(fichero.name, rutaGrabacion)
                                    if related_files:
                                        first_file = related_files[0]
                                        ruta_completa = os.path.join(rutaGrabacion, first_file)
                                        link_completo = f"{linkStreamming.rsplit('/', 1)[0]}/{first_file}"
                                        nombre_sin_extension = get_base_filename(first_file)
                                        
                                        if first_file not in listadoTraducidos:
                                            if not database_service.check_exists(nombre_sin_extension):
                                                logger.info(f"¦ Encontrado archivo en franja horaria: {first_file} (con {len(related_files)} partes)")
                                                archivos_franja.append((ruta_completa, link_completo, nombre_sin_extension))
                                                processed_base_names.add(base_name)
                    except (ValueError, IndexError) as e:
                        logger.warning(f"¦ Error al procesar nombre de archivo {fichero.name}: {e}")
            
            archivos_procesados = 0
            for archivo in archivos_franja:
                ruta, link, nombre = archivo
                try:
                    logger.info(f"¦ Procesando archivo especial: {nombre}")
                    resultado = transcription_service.transcribe_file(ruta, link, database_service, nombre, medio_nombre, idMedio)
                    if resultado:
                        archivos_procesados += 1
                        listadoTraducidos.append(os.path.basename(ruta))
                except Exception as e:
                    logger.error(f"¦ Error en la transcripción de {ruta}: {e}")
                    sendalert(e, f"Error durante la transcripción de {ruta}", config.sender_email, config.password2)
            
            if not archivos_franja:
                logger.info(f"¦ No se encontraron archivos por procesar en la franja horaria")
            else:
                logger.info(f"¦ Se procesaron {archivos_procesados} de {len(archivos_franja)} archivos en la franja horaria")
            
            logger.info("+-----------------------------------------------------")
            return archivos_procesados > 0

def process_media(medio, database_service, transcription_service, listadoTraducidos, config, force_process_pending=False):
    nombremedio = medio[0]
    idMedio = medio[1]
    linkStreamming = medio[2]
    rutaGrabacion = medio[3]
    
    logger.info("================================================")
    logger.info(f"PROCESANDO MEDIO: {idMedio}:{nombremedio}")
    if force_process_pending:
        logger.info("MODO: Procesamiento forzado de archivos pendientes")
    logger.info("================================================")
    
    linkStreamming_original = linkStreamming
    instancias_lista = config.instancia.split(',')
    placeholders = ','.join(['?' for _ in instancias_lista])
    
    horarios = database_service.get_horarios(idMedio, placeholders, instancias_lista)
    
    if horarios:
        horarios_str = []
        for h in horarios:
            dias_str = f" (días: {h[2]})" if len(h) > 2 and h[2] else ""
            horarios_str.append(f'{h[0]}-{h[1]}{dias_str}')
        logger.info(f"Horarios: {', '.join(horarios_str)}")
    else:
        logger.info(f"No se encontraron horarios específicos, usando predeterminados")

    if len(horarios) == 0:
        horarios = [('04:00:00', '10:00:00', ''), ('11:00:00', '14:00:00', '')]
        logger.info(f"Usando horarios predeterminados: 04:00-10:00, 11:00-14:00")
    
    now = datetime.now()
    hora_actual = now.time()
    dia_actual = now.isoweekday()
    
    total_archivos_procesados = 0
    
    if force_process_pending:
        horarios_a_procesar = horarios
        logger.info(f"Procesando todos los horarios en modo forzado")
    else:
        horarios_activos = []
        for horario in horarios:
            activo, _ = is_schedule_active_now([horario], hora_actual, dia_actual)
            if activo:
                horarios_activos.append(horario)
        
        if not horarios_activos:
            logger.info(f"No hay horarios activos para este medio en este momento")
            return False
        
        horarios_a_procesar = horarios_activos
        
    for horario in horarios_a_procesar:
        hora_inicio_str = datetime.strptime(horario[0], "%H:%M:%S").time()
        tiempo_extra = timedelta(minutes=15)

        hora_datetime_inicio = datetime.combine(datetime.today(), hora_inicio_str)
        hora_inicio_datetime = hora_datetime_inicio - tiempo_extra
        hora_inicio = hora_inicio_datetime.time()

        hora_fin_str = datetime.strptime(horario[1], "%H:%M:%S").time()
        hora_datetime_fin = datetime.combine(datetime.today(), hora_fin_str)
        hora_fin_datetime = hora_datetime_fin + tiempo_extra
        hora_fin = hora_fin_datetime.time()

        dias = str(horario[2]) if len(horario) > 2 else ''
        
        if force_process_pending:
            logger.info(f"Procesando franja pendiente: {hora_inicio} - {hora_fin} (días: {dias})")
        else:
            logger.info(f"Franja activa: {hora_inicio} - {hora_fin} (días: {dias})")
        
        if len(listadoTraducidos) > 15:
            listadoTraducidos.pop(0)
        
        lista = []
        processed_base_names = set()
        
        try:
            with os.scandir(rutaGrabacion) as ficheros:
                for fichero in ficheros:
                    if fichero.name.endswith((".aac", ".mp4", ".mp3", ".wav")):
                        if validate_filename_format(fichero.name, idMedio):
                            base_name = get_base_filename(fichero.name)
                            if base_name not in processed_base_names:
                                lista.append(fichero.name)
                                processed_base_names.add(base_name)
                            
            lista.sort(reverse=True)
            
            log_prefix = f"MEDIO {idMedio}:{nombremedio}"
            logging.info(f"{log_prefix} Se encontraron {len(lista)} archivos únicos válidos en la carpeta")
            
            if not lista:
                print(f"{log_prefix} No se encontraron archivos válidos en la carpeta {rutaGrabacion}")
                logging.warning(f"{log_prefix} No se encontraron archivos válidos en la carpeta {rutaGrabacion}")
        except Exception as e:
            log_prefix = f"MEDIO {idMedio}:{nombremedio}"
            logging.error(f"{log_prefix} Error al leer archivos de la carpeta {rutaGrabacion}: {e}")
            continue
                
        archivos_procesados = 0
        
        for i in range(min(100, len(lista))):
            nombreArchivo = lista[i]
            
            fecha_archivo, hora_archivo = extract_date_time_from_filename(nombreArchivo)
            
            if not fecha_archivo or not hora_archivo:
                logger.warning(f"MEDIO {idMedio}:{nombremedio} [ARCHIVO: {nombreArchivo}] No se pudo extraer fecha/hora")
                continue
            
            file_log_prefix = f"{log_prefix} [ARCHIVO: {nombreArchivo}]"
            if force_process_pending:
                logging.info(f"{file_log_prefix} Evaluando archivo pendiente para transcripción")
            else:
                logging.info(f"{file_log_prefix} Evaluando archivo para transcripción")
            
            logging.info(f"{file_log_prefix} Fecha archivo: {fecha_archivo}, Hora archivo: {hora_archivo}")
            
            archivo_en_horario = is_file_in_schedule(fecha_archivo, hora_archivo, [horario], dia_actual)
            logging.info(f"{file_log_prefix} ¿archivo en horario {hora_inicio}-{hora_fin}?: {archivo_en_horario}")
            
            if not archivo_en_horario:
                logging.info(f"{file_log_prefix} Archivo fuera del horario programado {hora_inicio}-{hora_fin}")
                continue
            
            if not force_process_pending:
                activo, _ = is_schedule_active_now([horario], hora_actual, dia_actual)
                logging.info(f"{file_log_prefix} ¿Horario activo ahora?: {activo}")
                if not activo:
                    logging.info(f"{file_log_prefix} Horario no activo en este momento")
                    continue
            
            linkStreamming = linkStreamming_original + "/" + nombreArchivo
            rutaArchivo = rutaGrabacion + nombreArchivo
            
            if nombreArchivo in listadoTraducidos:
                print(f"{file_log_prefix} Ya fue procesado")
                logging.info(f"{file_log_prefix} Archivo ya procesado")
                continue
            
            try:
                ya_procesado = verificar_archivo_procesado_individual(database_service, nombreArchivo, rutaGrabacion)
                
                if ya_procesado:
                    print(f"{file_log_prefix} Ya existe en la base de datos (todos los cortes procesados)")
                    logging.info(f"{file_log_prefix} Archivo ya existe en la base de datos (todos los cortes procesados)")
                    listadoTraducidos.append(nombreArchivo)
                    continue
                else:
                    logging.info(f"{file_log_prefix} NO existe en la base de datos - DEBE PROCESARSE")
            except Exception as e:
                logger.error(f"{file_log_prefix} Error verificando BD: {e}")
                continue
            
            try:
                if force_process_pending:
                    print(f"{file_log_prefix} Transcribiendo archivo pendiente")
                    logging.info(f"{file_log_prefix} Transcribiendo archivo pendiente")
                else:
                    print(f"{file_log_prefix} Transcribiendo")
                    logging.info(f"{file_log_prefix} Transcribiendo archivo")
                
                resultado = transcription_service.transcribe_file(rutaArchivo, linkStreamming, database_service, 
                                      get_base_filename(nombreArchivo), nombremedio, idMedio)
                
                if resultado:
                    listadoTraducidos.append(nombreArchivo)
                    archivos_procesados += 1
                    print(f"{file_log_prefix} Transcripción completada con éxito")
                    logging.info(f"{file_log_prefix} Transcripción completada con éxito")
                else:
                    print(f"{file_log_prefix} El archivo no pudo ser transcrito")
                    logging.info(f"{file_log_prefix} El archivo no pudo ser transcrito")
                    
            except Exception as e:
                logging.error(f"{file_log_prefix} Error en la transcripción: {e}")
                sendalert(e, f"Error durante la transcripción de {rutaArchivo}", config.sender_email, config.password2)
         
        if archivos_procesados > 0:
            if force_process_pending:
                print(f"{log_prefix} Se procesaron {archivos_procesados} archivos pendientes en la franja {hora_inicio} - {hora_fin}")
                logging.info(f"{log_prefix} Se procesaron {archivos_procesados} archivos pendientes en la franja {hora_inicio} - {hora_fin}")
            else:
                print(f"{log_prefix} Se procesaron {archivos_procesados} archivos en la franja {hora_inicio} - {hora_fin}")
                logging.info(f"{log_prefix} Se procesaron {archivos_procesados} archivos en la franja {hora_inicio} - {hora_fin}")
        else:
            if force_process_pending:
                print(f"{log_prefix} No se procesaron archivos pendientes en la franja {hora_inicio} - {hora_fin}")
                logging.info(f"{log_prefix} No se procesaron archivos pendientes en la franja {hora_inicio} - {hora_fin}")
            else:
                print(f"{log_prefix} No se procesaron archivos en la franja {hora_inicio} - {hora_fin}")
                logging.info(f"{log_prefix} No se procesaron archivos en la franja {hora_inicio} - {hora_fin}")
        
        total_archivos_procesados += archivos_procesados
        
        if archivos_procesados == 0 and idMedio == 31111:
            if force_process_pending:
                print(f"{log_prefix} No hay archivos regulares pendientes para procesar, verificando franja horaria...")
                logging.info(f"{log_prefix} No hay archivos regulares pendientes para procesar, verificando franja horaria...")
            else:
                print(f"{log_prefix} No hay archivos regulares para procesar, verificando franja horaria...")
                logging.info(f"{log_prefix} No hay archivos regulares para procesar, verificando franja horaria...")
            
            if check_time_range_files(idMedio, rutaGrabacion, linkStreamming_original, hora_inicio, hora_fin, nombremedio, transcription_service, database_service, listadoTraducidos, config):
                total_archivos_procesados += 1
    
    return total_archivos_procesados > 0 