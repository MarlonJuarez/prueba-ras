import time
import json
import RPi.GPIO as GPIO
from datetime import datetime

# Importar configuraciones
from config.mongo_config import MongoDBManager
from config.mqtt_config import MQTTManager

# Importar sensores
from sensors.dht11 import DHTSensor
from sensors.pir import PIRSensor
from sensors.lcd import LCDDisplay

# Importar actuadores
from actuators.servo_puerta import ServoDoor
from actuators.motor import FanControl
from actuators.buzzer import BuzzerControl
from actuators.led_rgb import RGBLed
from actuators.leds_blancos import WhiteLEDs

# ---------------- CONFIGURACIÓN GPIO ----------------
GPIO.setmode(GPIO.BCM)
GPIO.setwarnings(False)

# ---------------- VARIABLES GLOBALES ----------------
maintenance_mode = False
alarm_temperature_active = False
alarm_humidity_active = False
alarm_intrusion_active = False
alarm_temp_start_time = None
alarm_hum_start_time = None
alarm_intrusion_start_time = None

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
                lcd.display_maintenance()
            elif payload == "NOT":
                maintenance_mode = False
                print("[MAINTENANCE] Modo mantenimiento desactivado")
        
        # Control manual del ventilador
        elif topic == mqtt.TOPIC_FAN:
            if payload == "ON":
                fan.set_manual_override(True)
            elif payload == "OFF":
                fan.set_manual_override(False)
                
    except Exception as e:
        print(f"[MQTT] Error procesando mensaje: {e}")

mqtt.set_message_callback(handle_mqtt_message)

# ---------------- FUNCIONES DE ALARMA ----------------
def activate_alarm_temperature(temperature):
    global alarm_temperature_active, alarm_temp_start_time
    
    if not alarm_temperature_active:
        alarm_temperature_active = True
        alarm_temp_start_time = datetime.now()
        print(f"[ALARM] Alarma de temperatura activada - Temp: {temperature}C")
        
        mqtt.publish_alert(f"temperatura-on,ALERTA: TEMP CRITICA {temperature}C")
        lcd.display_alert("temperature")

def deactivate_alarm_temperature(temperature):
    global alarm_temperature_active, alarm_temp_start_time
    
    if alarm_temperature_active:
        duration = (datetime.now() - alarm_temp_start_time).total_seconds()
        
        mongo.save_event(
            "alarm_temperature",
            "Alarma de temperatura crítica activada",
            temperature=temperature,
            duration_seconds=int(duration),
            resolved_at=datetime.now()
        )
        
        alarm_temperature_active = False
        print(f"[ALARM] Alarma de temperatura desactivada - Duración: {int(duration)}s")
        
        mqtt.publish_alert("temperatura-off")

def activate_alarm_humidity(humidity):
    global alarm_humidity_active, alarm_hum_start_time
    
    if not alarm_humidity_active:
        alarm_humidity_active = True
        alarm_hum_start_time = datetime.now()
        print(f"[ALARM] Alarma de humedad activada - Hum: {humidity}%")
        
        mqtt.publish_alert(f"humedad-on,ALERTA: HUMEDAD ALTA {humidity}%")
        lcd.display_alert("humidity")

def deactivate_alarm_humidity(humidity):
    global alarm_humidity_active, alarm_hum_start_time
    
    if alarm_humidity_active:
        duration = (datetime.now() - alarm_hum_start_time).total_seconds()
        
        mongo.save_event(
            "alarm_humidity",
            "Alarma de humedad crítica activada",
            humidity=humidity,
            duration_seconds=int(duration),
            resolved_at=datetime.now()
        )
        
        alarm_humidity_active = False
        print(f"[ALARM] Alarma de humedad desactivada - Duración: {int(duration)}s")
        
        mqtt.publish_alert("humedad-off")

def activate_alarm_intrusion():
    global alarm_intrusion_active, alarm_intrusion_start_time
    
    if not alarm_intrusion_active and not maintenance_mode:
        alarm_intrusion_active = True
        alarm_intrusion_start_time = datetime.now()
        print("[ALARM] Alarma de intrusión activada")
        
        mqtt.publish_alert("intrusion-on,ALERTA: INTRUSION DETECTADA")
        
        mongo.save_intrusion(door.get_status(), True, True)
        
        lcd.display_alert("intrusion")

def deactivate_alarm_intrusion():
    global alarm_intrusion_active, alarm_intrusion_start_time
    
    if alarm_intrusion_active:
        duration = (datetime.now() - alarm_intrusion_start_time).total_seconds()
        
        mongo.save_event(
            "alarm_intrusion",
            "Intrusión detectada con puerta cerrada",
            duration_seconds=int(duration),
            resolved_at=datetime.now()
        )
        
        alarm_intrusion_active = False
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
        
        # ---- LECTURA DE SENSORES (cada 30 segundos) ----
        if now - last_sensor_read >= 30:
            temperature, humidity = dht.read()
            
            if temperature is not None and humidity is not None:
                # Guardar en MongoDB
                mongo.save_temperature(temperature)
                mongo.save_humidity(humidity)
                
                print(f"[SENSOR] Temp: {temperature}C, Hum: {humidity}% - Guardado en MongoDB")
                
                # Publicar en MQTT
                mqtt.publish_temperature(temperature)
                mqtt.publish_humidity(humidity)
                
                last_sensor_read = now
        
        # Obtener últimas lecturas válidas
        current_temp, current_hum = dht.get_last_valid_readings()
        
        # ---- CONTROL DE VENTILADOR ----
        if current_temp is not None:
            changed, action = fan.control_by_temperature(current_temp)
            
            if changed:
                if action == "ON":
                    mqtt.publish_fan("ON")
                elif action == "OFF":
                    duration = action[2] if len(action) > 2 else 0
                    if duration:
                        mongo.save_fan_log(fan.get_start_time(), current_temp, duration)
                    mqtt.publish_fan("OFF")
        
        # ---- ALARMA DE TEMPERATURA ----
        if current_temp is not None:
            if current_temp >= 28:
                activate_alarm_temperature(current_temp)
            else:
                deactivate_alarm_temperature(current_temp)
        
        # ---- ALARMA DE HUMEDAD ----
        if current_hum is not None:
            if current_hum >= 70:
                activate_alarm_humidity(current_hum)
            else:
                deactivate_alarm_humidity(current_hum)
        
        # ---- SENSOR PIR Y CONTROL DE LUCES ----
        motion_detected = pir.detect_motion()
        
        # Actualizar LEDs blancos
        white_leds.update_with_motion(motion_detected)
        
        # Publicar estado PIR en MQTT (cuando cambia)
        if motion_detected:
            mqtt.publish_pir("YES")
        else:
            mqtt.publish_pir("NOT")
        
        # Lógica de intrusión
        if motion_detected:
            if door.is_open():
                # Personal técnico trabajando
                lcd.display_personnel_detected()
            else:
                # Puerta cerrada - INTRUSIÓN
                activate_alarm_intrusion()
        else:
            # No hay movimiento - desactivar alarma de intrusión
            deactivate_alarm_intrusion()
        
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
            
            # LED de estado según modo
            if maintenance_mode:
                rgb.start_blink("YELLOW")
            else:
                rgb.set_green()
        
        # Actualizar componentes que necesitan update constante
        buzzer.update()
        rgb.update()
        
        # ---- ACTUALIZAR LCD ----
        if not alarm_temperature_active and not alarm_humidity_active and not alarm_intrusion_active:
            if current_temp is not None and current_hum is not None:
                lcd.display_temp_humidity(current_temp, current_hum)
            
            lcd.display_door_status(door.get_status())
        
        # ---- ACTUALIZAR ESTADO EN MONGODB Y MQTT ----
        if now - last_mqtt_publish >= 30:
            status_doc = {
                "temperature": current_temp,
                "humidity": current_hum,
                "doorStatus": door.get_status().lower(),
                "systemStatus": "alarm" if (alarm_temperature_active or alarm_humidity_active or alarm_intrusion_active) else ("maintenance" if maintenance_mode else "normal"),
                "fanActive": fan.get_status() == "ON",
                "maintenanceMode": maintenance_mode,
                "activeAlerts": [],
                "last_updated": datetime.now()
            }
            
            if alarm_temperature_active:
                status_doc["activeAlerts"].append({
                    "type": "temperature",
                    "message": f"Temperatura crítica: {current_temp}C",
                    "timestamp": alarm_temp_start_time
                })
            
            if alarm_humidity_active:
                status_doc["activeAlerts"].append({
                    "type": "humidity",
                    "message": f"Humedad alta: {current_hum}%",
                    "timestamp": alarm_hum_start_time
                })
            
            if alarm_intrusion_active:
                status_doc["activeAlerts"].append({
                    "type": "intrusion",
                    "message": "Intrusión detectada",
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
    
    # Limpiar todos los componentes
    lcd.cleanup()
    door.cleanup()
    fan.cleanup()
    buzzer.cleanup()
    rgb.cleanup()
    white_leds.cleanup()
    dht.cleanup()
    
    GPIO.cleanup()
    
    # Desconectar servicios
    mqtt.disconnect()
    mongo.disconnect()
    
    print("[SYSTEM] Sistema detenido correctamente")