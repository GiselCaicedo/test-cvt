from datetime import datetime, timedelta, date

def is_file_in_schedule(fecha_archivo, hora_archivo, horarios, current_day):
    today = date.today()
    yesterday = today - timedelta(days=1)

    for horario in horarios:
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

        if dias:
            dias_lista = [int(d.strip()) for d in dias.split(',') if d.strip().isdigit()]
            if dias_lista:
                if fecha_archivo == yesterday:
                    day_to_check = (current_day - 1) if current_day > 1 else 7
                else:
                    day_to_check = current_day

                if day_to_check not in dias_lista:
                    continue

        if hora_inicio > hora_fin:
            if fecha_archivo == today and hora_archivo < hora_fin:
                return True
            elif fecha_archivo == yesterday and hora_archivo >= hora_inicio:
                return True
        else:
            if fecha_archivo == today and hora_inicio <= hora_archivo < hora_fin:
                return True

    return False

def is_schedule_active_now(horarios, current_time, current_day):
    for horario in horarios:
        hora_inicio_str = datetime.strptime(horario[0], "%H:%M:%S").time()
        tiempo_extra = timedelta(minutes=15)

        hora_datetime_inicio = datetime.combine(datetime.today(), hora_inicio_str)
        hora_inicio_datetime = hora_datetime_inicio - tiempo_extra
        hora_inicio = hora_inicio_datetime.time()

        print('Hora después de restar 15 min:', hora_inicio)
        hora_fin_str = datetime.strptime(horario[1], "%H:%M:%S").time()
        hora_datetime_fin = datetime.combine(datetime.today(), hora_fin_str)
        hora_fin_datetime = hora_datetime_fin + tiempo_extra
        hora_fin = hora_fin_datetime.time()

        print('Hora después de sumar 15 min:', hora_fin)
     
        dias = str(horario[2]) if len(horario) > 2 else ''
        
        if dias:
            dias_lista = [int(d.strip()) for d in dias.split(',') if d.strip().isdigit()]
            if dias_lista and current_day not in dias_lista:
                continue
        
        if hora_inicio > hora_fin:
            if current_time >= hora_inicio or current_time <= hora_fin:
                return True, horario
        else:
            if hora_inicio <= current_time <= hora_fin:
                return True, horario
    
    return False, None