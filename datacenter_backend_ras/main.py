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
TEMP_LIMIT = 23	              # Límite crítico de temperatura en °C (según especificaciones)
HUM_LIMIT = 70                 # Límite crítico de humedad en % (según especificaciones)
SENSOR_UPDATE_INTERVAL = 10    # Intervalo de lectura de sensores en segundos (según especificaciones)
MQTT_UPDATE_INTERVAL = 10      # Intervalo de publicación MQTT en segundos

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
current_door_open_id = None

last_sensor_read = time.time()
last_mqtt_publish = time.time()

# ---------------- INICIALIZAR COMPONENTES ----------------
print("="*50)
print("SISTEMA DE MONITOREO DE DATACENTER FIUSAC")
print("="*50)

# Configuraciones
mongo = MongoDBManager()
mqtt = MQTTManager()

# Sensores
dht = DHTSensor()
pir = PIRSensor(pin=17, cooldown_time=2.0, active_window=5.0)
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

# Esperar a tener primera lectura válida
print("[SYSTEM] Esperando primera lectura válida del sensor DHT11...")
while True:
    temp, hum = dht.read()
    if temp is not None and hum is not None:
        print(f"[SYSTEM] Primera lectura obtenida: T={temp}C, H={hum}%")
        break
    time.sleep(2)

# ---------------- CALLBACK MQTT ----------------
def handle_mqtt_message(topic, payload):
    global maintenance_mode, current_door_open_id  # Agregar current_door_open_id
    
    print(f"[MQTT] Mensaje recibido - Topic: {topic}, Payload: {payload}")
    
    try:
        # Control de puerta
        if topic == mqtt.TOPIC_ACCESS:
            if payload == "OPEN":
                if door.open():
                    # Guardar ID del registro de apertura
                    current_door_open_id = mongo.save_door_opened()
                    lcd.write("PUERTA ABIERTA", 1)
                    
            elif payload == "CLOSED":
                if door.close():
                    # Actualizar con el ID específico
                    mongo.update_door_closed(current_door_open_id)
                    current_door_open_id = None  # Limpiar ID después de cerrar
                    lcd.write("PUERTA CERRADA", 1)
        
        # Control de modo mantenimiento
        elif topic == mqtt.TOPIC_MAINTENANCE:
            if payload == "YES":
                maintenance_mode = True
                print("[MAINTENANCE] Modo mantenimiento activado")
                lcd.display_maintenance()
            elif payload == "NOT":
                maintenance_mode = False
                print("[MAINTENANCE] Modo mantenimiento desactivado")
        
        # Control manual del ventilador - SOLO si no hay alarma de temperatura activa
        elif topic == mqtt.TOPIC_FAN:
            if not alarm_temperature_active:
                if payload == "ON":
                    fan.set_manual_override(True)
                    print("[FAN] Control manual activado: ON")
                elif payload == "OFF":
                    fan.set_manual_override(False)
                    print("[FAN] Control manual desactivado: OFF")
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
        
        # IMPORTANTE: Forzar ventilador encendido INMEDIATAMENTE
        fan.forced_by_alarm = True
        fan.manual_override = False  # Desactivar control manual durante alarma
        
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
        print("[FAN] Ventilador APAGADO - Control restaurado")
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

try:
    while True:
        now = time.time()
        
        # ---- LECTURA DE SENSORES ----
        if now - last_sensor_read >= SENSOR_UPDATE_INTERVAL:
            temperature, humidity = dht.read()
            
            # Siempre tendremos valores válidos gracias al DHT11 mejorado
            # pero validamos que no sean None antes de guardar
            if temperature is not None and humidity is not None:
                # Guardar en MongoDB (con validación interna adicional)
                mongo.save_temperature(temperature)
                mongo.save_humidity(humidity)
                
                print(f"[SENSOR] Temp: {temperature:.1f}C, Hum: {humidity:.1f}% - Guardado en MongoDB")
                
                # Publicar en MQTT
                mqtt.publish_temperature(temperature)
                mqtt.publish_humidity(humidity)
                
                last_sensor_read = now
        
        # Obtener últimas lecturas válidas
        current_temp, current_hum = dht.get_last_valid_readings()
        
        # Verificar si tenemos lecturas iniciales
        if current_temp is None or current_hum is None:
            print("[SENSOR] Esperando primera lectura válida...")
            time.sleep(0.5)
            continue
        
        # ---- CONTROL DE VENTILADOR ----
        if alarm_temperature_active:
            # Durante alarma: asegurar que el ventilador está encendido
            if fan.get_status() != "ON":
                fan.forced_by_alarm = True
                fan.manual_override = False
                fan.turn_on()
                print("[FAN] Re-encendiendo ventilador por alarma activa")
                mqtt.publish_fan("ON")
        else:
            # Sin alarma: control automático por temperatura (24°C según especificaciones)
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
        
        # ---- ALARMA DE TEMPERATURA (28°C según especificaciones) ----
        if current_temp >= TEMP_LIMIT:
            activate_alarm_temperature(current_temp)
        else:
            deactivate_alarm_temperature(current_temp)
        
        # ---- ALARMA DE HUMEDAD (70% según especificaciones) ----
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
                lcd.display_personnel_detected()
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
            # Construir lista de alertas activas
            active_alerts = []
            if alarm_temperature_active:
                active_alerts.append("temperature")
            if alarm_humidity_active:
                active_alerts.append("humidity")
            if alarm_intrusion_active:
                active_alerts.append("intrusion")
            
            # Si hay alertas activas, tienen PRIORIDAD
            if len(active_alerts) > 0:
                lcd.set_active_alerts(active_alerts)
                lcd.update_alert_display()
            else:
                # Sin alertas: mostrar información normal
                lcd.set_active_alerts([])
                lcd.display_temp_humidity(current_temp, current_hum)
                lcd.display_door_status(door.get_status())
                
        except OSError as e:
            print(f"[LCD] Error I2C: {e}")
        except Exception as e:
            print(f"[LCD] Error: {e}")
        
        # ---- ACTUALIZAR ESTADO EN MONGODB Y MQTT ----
        if now - last_mqtt_publish >= MQTT_UPDATE_INTERVAL:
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
