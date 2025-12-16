import time
import json
import RPi.GPIO as GPIO
from datetime import datetime, timedelta

# Importar configuraciones
from config.mongo_config import MongoDBManager
from config.mqtt_config import MQTTManager

# Importar sensores
from sensores.dht11 import DHTSensor
from sensores.pir import PIRSensor
from sensores.lcd import LCDDisplay

# Importar actuadores
from actuadores.servo_puerta import ServoDoor
from actuadores.motor import FanControl
from actuadores.buzzer import BuzzerControl
from actuadores.led_rgb import RGBLed
from actuadores.leds_blanco import WhiteLEDs

# ---------------- CONFIGURACIÓN GPIO ----------------
GPIO.setmode(GPIO.BCM)
GPIO.setwarnings(False)

# ---------------- VARIABLES DE CONFIGURACIÓN ----------------
TEMP_LIMIT = 28  # Límite crítico de temperatura en °C (según instrucciones: ≥28°C)
HUM_LIMIT = 70   # Límite crítico de humedad en % (según instrucciones: ≥70%)
SENSOR_UPDATE_INTERVAL = 30  # Intervalo de lectura de sensores en segundos (según instrucciones)
MQTT_UPDATE_INTERVAL = 10    # Intervalo de publicación MQTT en segundos

# ---------------- VARIABLES GLOBALES ----------------
maintenance_mode = False
alarm_temperature_active = False
alarm_humidity_active = False
alarm_intrusion_active = False
alarm_temp_start_time = None
alarm_hum_start_time = None
alarm_intrusion_start_time = None
alarm_intrusion_end_time = None
intrusion_motion_detected = False

last_sensor_read = time.time()
last_mqtt_publish = time.time()

# Variables para lecturas de sensores - inicializar con valores por defecto
current_temp = 21.0
current_hum = 50.0
sensor_readings_initialized = False

# ---------------- INICIALIZAR COMPONENTES ----------------
print("="*50)
print("SISTEMA DE MONITOREO DE DATACENTER FIUSAC")
print("="*50)

# Configuraciones
mongo = MongoDBManager()
mqtt = MQTTManager()

# Sensores
dht = DHTSensor()
pir = PIRSensor()
lcd = LCDDisplay()

# Actuadores
door = ServoDoor()
fan = FanControl()
buzzer = BuzzerControl()
rgb = RGBLed()
white_leds = WhiteLEDs()

# ---------------- CONECTAR SERVICIOS ----------------
if not mongo.connect():
    print("[ERROR] No se pudo conectar a MongoDB. Saliendo...")
    exit(1)

if not mqtt.connect():
    print("[ERROR] No se pudo conectar a MQTT. Saliendo...")
    exit(1)

# ---------------- CALLBACK MQTT ----------------
def handle_mqtt_message(topic, payload):
    global maintenance_mode
    
    print(f"[MQTT] Mensaje recibido - Topic: {topic}, Payload: {payload}")
    
    try:
        # Control de puerta
        if topic == mqtt.TOPIC_ACCESS:
            if payload == "OPEN":
                if door.open():
                    mongo.save_door_opened()
                    lcd.write("PUERTA ABIERTA", 1)
                    
            elif payload == "CLOSED":
                if door.close():
                    mongo.update_door_closed()
                    lcd.write("PUERTA CERRADA", 1)
        
        # Control de modo mantenimiento
        elif topic == mqtt.TOPIC_MAINTENANCE:
            if payload == "YES":
                maintenance_mode = True
                print("[MAINTENANCE] Modo mantenimiento activado")
            elif payload == "NOT":
                maintenance_mode = False
                print("[MAINTENANCE] Modo mantenimiento desactivado")
        
        # Control manual del ventilador - SOLO si no hay alarma de temperatura activa
        elif topic == mqtt.TOPIC_FAN:
            if not alarm_temperature_active:
                if payload == "ON":
                    result = fan.set_manual_override(True)
                    if result:
                        print("[FAN] Control manual activado: ON")
                        mqtt.publish_fan("ON")
                    else:
                        print("[FAN] Control manual bloqueado")
                elif payload == "OFF":
                    result = fan.set_manual_override(False)
                    if result:
                        print("[FAN] Control manual desactivado: OFF")
                        mqtt.publish_fan("OFF")
                    else:
                        print("[FAN] Control manual bloqueado")
            else:
                print("[FAN] Control manual bloqueado - Alarma de temperatura activa")
                
    except Exception as e:
        print(f"[MQTT] Error procesando mensaje: {e}")

mqtt.set_message_callback(handle_mqtt_message)

# ---------------- FUNCIONES DE ALARMA ----------------
def activate_alarm_temperature(temperature):
    global alarm_temperature_active, alarm_temp_start_time
    
    if not alarm_temperature_active:
        alarm_temperature_active = True
        alarm_temp_start_time = datetime.now()
        
        print(f"[ALARM] Alarma de temperatura activada - Temp: {temperature:.1f}C")
        
        # Publicar alerta
        mqtt.publish_alert(f"temperatura-on, ALERTA: TEMP CRITICA {temperature:.1f}C")
        
        # IMPORTANTE: Desactivar control manual y forzar encendido
        fan.manual_override = False  # Desactivar control manual PRIMERO
        fan.forced_by_alarm = True   # Activar flag de alarma
        
        if fan.turn_on():
            print("[FAN] Ventilador FORZADO encendido por alarma de temperatura")
            mqtt.publish_fan("ON")
        
        # Guardar evento
        mongo.save_event(
            "alarm_temperature_activated",
            f"Alarma de temperatura activada: {temperature:.1f}C",
            temperature=temperature
        )

def deactivate_alarm_temperature(temperature):
    global alarm_temperature_active, alarm_temp_start_time
    
    if alarm_temperature_active:
        duration = (datetime.now() - alarm_temp_start_time).total_seconds()
        
        print(f"[ALARM] Alarma de temperatura desactivada - Duración: {int(duration)}s")
        
        # Guardar evento con duración
        mongo.save_event(
            "alarm_temperature",
            "Alarma de temperatura crítica desactivada",
            temperature=temperature,
            duration_seconds=int(duration),
            resolved_at=datetime.now()
        )
        
        # Publicar desactivación
        mqtt.publish_alert("temperatura-off")
        
        # IMPORTANTE: Primero liberar el flag de alarma
        fan.forced_by_alarm = False
        
        # LUEGO apagar el ventilador forzosamente (sin respetar flags)
        fan.force_turn_off()
        print("[FAN] Ventilador APAGADO - Control restaurado a automático/manual")
        mqtt.publish_fan("OFF")
        
        # Finalmente marcar alarma como inactiva
        alarm_temperature_active = False

def activate_alarm_humidity(humidity):
    global alarm_humidity_active, alarm_hum_start_time
    
    if not alarm_humidity_active:
        alarm_humidity_active = True
        alarm_hum_start_time = datetime.now()
        print(f"[ALARM] Alarma de humedad activada - Hum: {humidity:.1f}%")
        
        mqtt.publish_alert(f"humedad-on, ALERTA: HUMEDAD ALTA {humidity:.1f}%")

def deactivate_alarm_humidity(humidity):
    global alarm_humidity_active, alarm_hum_start_time
    
    if alarm_humidity_active:
        duration = (datetime.now() - alarm_hum_start_time).total_seconds()
        
        mongo.save_event(
            "alarm_humidity",
            "Alarma de humedad crítica desactivada",
            humidity=humidity,
            duration_seconds=int(duration),
            resolved_at=datetime.now()
        )
        
        alarm_humidity_active = False
        print(f"[ALARM] Alarma de humedad desactivada - Duración: {int(duration)}s")
        
        mqtt.publish_alert("humedad-off")

def activate_alarm_intrusion():
    global alarm_intrusion_active, alarm_intrusion_start_time, alarm_intrusion_end_time, intrusion_motion_detected
    
    if not alarm_intrusion_active and not maintenance_mode:
        alarm_intrusion_active = True
        alarm_intrusion_start_time = datetime.now()
        alarm_intrusion_end_time = datetime.now() + timedelta(seconds=5)
        intrusion_motion_detected = True
        print("[ALARM] Alarma de intrusión activada por 5 segundos")
        
        mqtt.publish_alert("intrusion-on, ALERTA: INTRUSION DETECTADA")
        
        mongo.save_intrusion(door.get_status(), True, True)

def check_intrusion_alarm_completion():
    global alarm_intrusion_active, alarm_intrusion_end_time, intrusion_motion_detected
    
    if alarm_intrusion_active and alarm_intrusion_end_time:
        now = datetime.now()
        
        if now >= alarm_intrusion_end_time:
            motion_detected = pir.detect_motion()
            
            if motion_detected and door.is_closed():
                alarm_intrusion_end_time = now + timedelta(seconds=5)
                intrusion_motion_detected = True
                print("[ALARM] Intrusión detectada nuevamente, extendiendo alarma 5 segundos")
            else:
                deactivate_alarm_intrusion()
                intrusion_motion_detected = False

def deactivate_alarm_intrusion():
    global alarm_intrusion_active, alarm_intrusion_start_time, alarm_intrusion_end_time, intrusion_motion_detected
    
    if alarm_intrusion_active:
        duration = (datetime.now() - alarm_intrusion_start_time).total_seconds()
        
        mongo.save_event(
            "alarm_intrusion",
            "Intrusión detectada con puerta cerrada - Finalizada",
            duration_seconds=int(duration),
            resolved_at=datetime.now()
        )
        
        alarm_intrusion_active = False
        alarm_intrusion_end_time = None
        intrusion_motion_detected = False
        print(f"[ALARM] Alarma de intrusión desactivada - Duración: {int(duration)}s")
        
        mqtt.publish_alert("intrusion-off")

# ---------------- LOOP PRINCIPAL ----------------
print("\n[SYSTEM] Sistema iniciado")
lcd.write("SISTEMA", 1)
lcd.write("INICIADO", 2)
time.sleep(2)

# Hacer una lectura inicial inmediata del sensor
print("[SYSTEM] Realizando lectura inicial del sensor...")
initial_temp, initial_hum = dht.read()
if initial_temp is not None and initial_hum is not None:
    current_temp = initial_temp
    current_hum = initial_hum
    sensor_readings_initialized = True
    print(f"[SYSTEM] Lectura inicial: T={current_temp:.1f}C, H={current_hum:.1f}%")
    
    # Guardar lectura inicial en MongoDB
    mongo.save_temperature(current_temp)
    mongo.save_humidity(current_hum)
    
    # Publicar en MQTT
    mqtt.publish_temperature(current_temp)
    mqtt.publish_humidity(current_hum)
else:
    # Esto nunca debería pasar con el DHT11 mejorado, pero por seguridad
    print("[SYSTEM] Advertencia: Lectura inicial retornó None, usando valores por defecto")
    current_temp = 21.0
    current_hum = 50.0
    sensor_readings_initialized = True

try:
    while True:
        now = time.time()
        
        # ---- LECTURA DE SENSORES ----
        if now - last_sensor_read >= SENSOR_UPDATE_INTERVAL:
            temperature, humidity = dht.read()
            
            # Validación estricta: NUNCA aceptar None
            if temperature is not None and humidity is not None:
                # Actualizar valores actuales
                current_temp = temperature
                current_hum = humidity
                sensor_readings_initialized = True
                
                # Guardar en MongoDB - SOLO si los valores son válidos
                mongo.save_temperature(current_temp)
                mongo.save_humidity(current_hum)
                
                print(f"[SENSOR] Temp: {current_temp:.1f}C, Hum: {current_hum:.1f}% - Guardado en MongoDB")
                
                # Publicar en MQTT
                mqtt.publish_temperature(current_temp)
                mqtt.publish_humidity(current_hum)
            else:
                # Esto NO debería pasar con el DHT11 mejorado
                print(f"[SENSOR] Advertencia: Lectura retornó None, manteniendo valores anteriores: T={current_temp:.1f}C, H={current_hum:.1f}%")
            
            last_sensor_read = now
        
        # Verificar que tenemos lecturas inicializadas
        if not sensor_readings_initialized:
            print("[SENSOR] Esperando inicialización de lecturas...")
            time.sleep(0.5)
            continue
        
        # ---- ALARMA DE TEMPERATURA (≥28°C según instrucciones) ----
        if current_temp >= TEMP_LIMIT:
            activate_alarm_temperature(current_temp)
        else:
            deactivate_alarm_temperature(current_temp)
        
        # ---- CONTROL DE VENTILADOR ----
        # El ventilador se enciende automáticamente a ≥24°C (según instrucciones)
        # PERO si hay alarma de temperatura (≥28°C), tiene prioridad absoluta
        if alarm_temperature_active:
            # Durante alarma: asegurar que el ventilador está encendido
            if fan.get_status() != "ON":
                fan.forced_by_alarm = True
                fan.manual_override = False
                fan.turn_on()
                print("[FAN] Re-encendiendo ventilador por alarma activa")
                mqtt.publish_fan("ON")
        else:
            # Sin alarma: control automático por temperatura (≥24°C) o manual
            result = fan.control_by_temperature(current_temp)
            
            if result[0]:  # Si hubo cambio
                action = result[1]
                if action == "ON":
                    mqtt.publish_fan("ON")
                    print(f"[FAN] Encendido automático por temperatura: {current_temp:.1f}C")
                elif action == "OFF":
                    duration = result[2] if len(result) > 2 else None
                    if duration:
                        mongo.save_fan_log(fan.get_start_time(), current_temp, duration)
                    mqtt.publish_fan("OFF")
                    print(f"[FAN] Apagado automático por temperatura: {current_temp:.1f}C")
        
        # ---- ALARMA DE HUMEDAD (≥70% según instrucciones) ----
        if current_hum >= HUM_LIMIT:
            activate_alarm_humidity(current_hum)
        else:
            deactivate_alarm_humidity(current_hum)
        
        # ---- SENSOR PIR Y CONTROL DE LUCES ----
        motion_detected = pir.detect_motion()
        
        white_leds.update_with_motion(motion_detected)
        
        if motion_detected:
            mqtt.publish_pir("YES")
        else:
            mqtt.publish_pir("NOT")
        
        # ---- LÓGICA DE INTRUSIÓN ----
        if motion_detected and not alarm_intrusion_active:
            if door.is_open():
                # Personal técnico trabajando - no mostrar en LCD si hay alertas activas
                pass
            else:
                activate_alarm_intrusion()
        
        if alarm_intrusion_active:
            check_intrusion_alarm_completion()
        
        # ---- CONTROL DE BUZZER Y RGB SEGÚN ALARMAS ----
        if alarm_temperature_active:
            buzzer.turn_on_continuous()
            rgb.start_blink("GREEN")
            
        elif alarm_humidity_active:
            buzzer.turn_on_intermittent()
            rgb.start_blink("YELLOW")
            
        elif alarm_intrusion_active:
            buzzer.turn_on_alarm()
            rgb.start_blink("RED_BLUE")
            
        else:
            buzzer.turn_off()
            
            if maintenance_mode:
                rgb.start_blink("YELLOW")
            else:
                rgb.set_green()
        
        buzzer.update()
        rgb.update()
        
        # ---- ACTUALIZAR LCD CON PRIORIDAD DE ALERTAS ----
        try:
            # Preparar lista de alertas activas
            active_alerts = []
            if alarm_temperature_active:
                active_alerts.append("temperature")
            if alarm_humidity_active:
                active_alerts.append("humidity")
            if alarm_intrusion_active:
                active_alerts.append("intrusion")
            
            # Actualizar alertas activas en el LCD
            lcd.set_active_alerts(active_alerts)
            
            # Mostrar alertas si hay, sino mostrar información normal
            if not lcd.update_alert_display():
                # No hay alertas, mostrar información normal
                if motion_detected and door.is_open():
                    lcd.display_personnel_detected()
                else:
                    lcd.display_temp_humidity(current_temp, current_hum)
                    lcd.display_door_status(door.get_status())
                    
                    if maintenance_mode:
                        lcd.display_maintenance()
                        
        except OSError as e:
            print(f"[LCD] Error I2C: {e}")
        except Exception as e:
            print(f"[LCD] Error: {e}")
        
        # ---- ACTUALIZAR ESTADO EN MONGODB Y MQTT ----
        if now - last_mqtt_publish >= MQTT_UPDATE_INTERVAL:
            # Asegurar que NO se publiquen valores None
            if current_temp is not None and current_hum is not None:
                status_doc = {
                    "temperature": current_temp,
                    "humidity": current_hum,
                    "doorStatus": door.get_status().lower(),
                    "systemStatus": "alarm" if (alarm_temperature_active or alarm_humidity_active or alarm_intrusion_active) else ("maintenance" if maintenance_mode else "normal"),
                    "fanActive": fan.get_status() == "ON",
                    "fanForcedByAlarm": alarm_temperature_active,
                    "maintenanceMode": maintenance_mode,
                    "activeAlerts": [],
                    "last_updated": datetime.now()
                }
                
                if alarm_temperature_active:
                    status_doc["activeAlerts"].append({
                        "type": "temperature",
                        "message": f"Temperatura crítica: {current_temp:.1f}C - Ventilador forzado ON",
                        "timestamp": alarm_temp_start_time
                    })
                
                if alarm_humidity_active:
                    status_doc["activeAlerts"].append({
                        "type": "humidity",
                        "message": f"Humedad alta: {current_hum:.1f}%",
                        "timestamp": alarm_hum_start_time
                    })
                
                if alarm_intrusion_active:
                    remaining_time = max(0, (alarm_intrusion_end_time - datetime.now()).total_seconds()) if alarm_intrusion_end_time else 0
                    status_doc["activeAlerts"].append({
                        "type": "intrusion",
                        "message": f"Intrusión detectada (restan: {remaining_time:.1f}s)",
                        "timestamp": alarm_intrusion_start_time
                    })
                
                mongo.update_system_status(status_doc)
                mqtt.publish_status(json.dumps(status_doc, default=str))
                
                last_mqtt_publish = now
            else:
                print("[SYSTEM] Advertencia: Saltando publicación MQTT/MongoDB - valores None detectados")
        
        time.sleep(0.1)

except KeyboardInterrupt:
    print("\n[SYSTEM] Deteniendo sistema...")

finally:
    print("[SYSTEM] Limpiando recursos...")
    
    try:
        lcd.cleanup()
    except Exception as e:
        print(f"[SYSTEM] Error limpiando LCD: {e}")
    
    try:
        door.cleanup()
    except Exception as e:
        print(f"[SYSTEM] Error limpiando puerta: {e}")
    
    try:
        fan.cleanup()
    except Exception as e:
        print(f"[SYSTEM] Error limpiando ventilador: {e}")
    
    try:
        buzzer.cleanup()
    except Exception as e:
        print(f"[SYSTEM] Error limpiando buzzer: {e}")
    
    try:
        rgb.cleanup()
    except Exception as e:
        print(f"[SYSTEM] Error limpiando RGB: {e}")
    
    try:
        white_leds.cleanup()
    except Exception as e:
        print(f"[SYSTEM] Error limpiando LEDs: {e}")
    
    try:
        dht.cleanup()
    except Exception as e:
        print(f"[SYSTEM] Error limpiando DHT: {e}")
    
    GPIO.cleanup()
    
    mqtt.disconnect()
    mongo.disconnect()
    
    print("[SYSTEM] Sistema detenido correctamente")