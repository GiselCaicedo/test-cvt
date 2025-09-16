import os
import re
import logging
from datetime import datetime, timedelta, date

logger = logging.getLogger('vozatext')

def get_base_filename(filename):
    name_without_ext = os.path.splitext(filename)[0]
    base_name = re.sub(r'_part_\d+$', '', name_without_ext)
    return base_name

def validate_filename_format(filename, medio_id):
    try:
        base_name = get_base_filename(filename)
        pattern = rf"^{medio_id}\d{{8}}_\d{{6}}$"
        
        if re.match(pattern, base_name):
            return True
        else:
            return False
            
    except Exception as e:
        logger.warning(f"Error validando formato de archivo {filename}: {e}")
        return False

def extract_date_time_from_filename(filename):
    try:
        base_name = get_base_filename(filename)
        match = re.search(r'(\d{8})_(\d{6})', base_name)
        
        if match:
            fecha_str = match.group(1)
            hora_str = match.group(2)
            
            fecha = datetime.strptime(fecha_str, "%Y%m%d").date()
            hora = datetime.strptime(hora_str, "%H%M%S").time()
            
            return fecha, hora
        else:
            return None, None
            
    except Exception as e:
        logger.warning(f"Error extrayendo fecha/hora de {filename}: {e}")
        return None, None

def is_latest_file_in_folder(file_path):
    try:
        directory = os.path.dirname(file_path)
        if not directory:
            directory = "."
        
        all_files = []
        for f in os.listdir(directory):
            if f.endswith((".aac", ".mp3", ".mp4", ".wav")):
                full_path = os.path.join(directory, f)
                all_files.append((full_path, os.path.getmtime(full_path)))
        
        all_files.sort(key=lambda x: x[1], reverse=True)
        
        if all_files and all_files[0][0] == file_path:
            return True
            
        return False
    except Exception as e:
        logging.error(f"Error al verificar si es el archivo más reciente: {e}")
        return False

def get_related_parts(filename, directory):
    base_name = get_base_filename(filename)
    related_files = []
    
    try:
        for f in os.listdir(directory):
            if f.endswith((".aac", ".mp3", ".mp4", ".wav")):
                if get_base_filename(f) == base_name:
                    related_files.append(f)
        
        related_files.sort()
        return related_files
    except Exception as e:
        logger.warning(f"Error obteniendo archivos relacionados para {filename}: {e}")
        return [filename]

def combine_audio_parts(file_paths, output_path):
    try:
        import subprocess
        
        if len(file_paths) == 1:
            return file_paths[0]
        
        input_list = "|".join(file_paths)
        cmd = [
            'ffmpeg', '-y', '-i', f'concat:{input_list}', 
            '-c', 'copy', output_path
        ]
        
        subprocess.run(cmd, check=True, capture_output=True)
        return output_path
    except Exception as e:
        logger.warning(f"Error combinando archivos de audio: {e}")
        return file_paths[0]