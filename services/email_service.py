import smtplib
from email.mime.text import MIMEText
import logging

logger = logging.getLogger('vozatext')

def sendalert(e, title, sender_email, password2):
    html = f"""
        <html>
            <body>
                <h1>ERROR EN EL VOZ A TEXTO - {title}</h1>
                <p>Se ha generado un error en el proceso de transcripción de voz a texto</p>
                <p>Favor de revisar el estado del voz a texto 198</p>
                <p>error: {e}</p>
                <p>Gracias</p>
            </body>
        </html>
        """

    msg = MIMEText(html, "html")
    msg['From'] = "Voz a Texto<" + sender_email + ">"
    msg['To'] = "gisel.caicedo.td@globalnews.com.co"
    msg['Subject'] = "ERROR EN VOZ A TEXTO SERVIDOR 198"

    try:
        server = smtplib.SMTP('mail.globalnews.com.co', 25)
        server.login(sender_email, password2)
        server.send_message(msg)
        server.quit()
        logger.info(f"Alerta enviada: {title}")
    except Exception as mail_error:
        logger.error(f"Error al enviar correo: {mail_error}")
        print(f"Error al enviar correo: {mail_error}")