import os
import ssl
import paho.mqtt.client as mqtt
from dotenv import load_dotenv

load_dotenv()

class MQTTManager:
    def __init__(self):
        self.broker = os.getenv("MQTT_BROKER")
        self.username = os.getenv("MQTT_USERNAME")
        self.password = os.getenv("MQTT_PASSWORD")
        
        self.TOPIC_TEMPERATURE = os.getenv("MQTT_TOPIC_TEMPERATURE")
        self.TOPIC_HUMIDITY = os.getenv("MQTT_TOPIC_HUMIDITY")
        self.TOPIC_ACCESS = os.getenv("MQTT_TOPIC_ACCESS")
        self.TOPIC_ALERT = os.getenv("MQTT_TOPIC_ALERT")
        self.TOPIC_PIR = os.getenv("MQTT_TOPIC_PIR")
        self.TOPIC_MAINTENANCE = os.getenv("MQTT_TOPIC_MAINTENANCE")
        self.TOPIC_STATUS = os.getenv("MQTT_TOPIC_STATUS")
        self.TOPIC_FAN = os.getenv("MQTT_TOPIC_FAN")
        
        self.client = None
        self.message_callback = None
        
    def on_connect(self, client, userdata, flags, rc):
        if rc == 0:
            print("[MQTT] Conectado al broker HiveMQ")
            client.subscribe(self.TOPIC_ACCESS)
            client.subscribe(self.TOPIC_MAINTENANCE)
            client.subscribe(self.TOPIC_FAN)
            print("[MQTT] Suscrito a topics de control")
        else:
            print(f"[MQTT] Error de conexión. Código: {rc}")
    
    def on_message(self, client, userdata, msg):
        if self.message_callback:
            self.message_callback(msg.topic, msg.payload.decode('utf-8').strip())
    
    def on_disconnect(self, client, userdata, rc):
        if rc != 0:
            print(f"[MQTT] Desconexión inesperada. Código: {rc}")
    
    def set_message_callback(self, callback):
        self.message_callback = callback
    
    def connect(self):
        print("[MQTT] Conectando al broker HiveMQ...")
        try:
            self.client = mqtt.Client()
            self.client.username_pw_set(self.username, self.password)
            self.client.tls_set(cert_reqs=ssl.CERT_REQUIRED, tls_version=ssl.PROTOCOL_TLSv1_2)
            
            self.client.on_connect = self.on_connect
            self.client.on_message = self.on_message
            self.client.on_disconnect = self.on_disconnect
            
            self.client.connect(self.broker, 8883, 60)
            self.client.loop_start()
            print("[MQTT] Conexión iniciada")
            return True
        except Exception as e:
            print(f"[MQTT] Error al conectar: {e}")
            return False
    
    def disconnect(self):
        if self.client:
            self.client.loop_stop()
            self.client.disconnect()
            print("[MQTT] Desconectado")
    
    def publish(self, topic, message):
        if self.client:
            try:
                self.client.publish(topic, message)
                return True
            except Exception as e:
                print(f"[MQTT] Error publicando: {e}")
                return False
        return False
    
    def publish_temperature(self, temperature):
        return self.publish(self.TOPIC_TEMPERATURE, str(temperature))
    
    def publish_humidity(self, humidity):
        return self.publish(self.TOPIC_HUMIDITY, str(humidity))
    
    def publish_pir(self, status):
        return self.publish(self.TOPIC_PIR, status)
    
    def publish_alert(self, message):
        return self.publish(self.TOPIC_ALERT, message)
    
    def publish_fan(self, status):
        return self.publish(self.TOPIC_FAN, status)
    
    def publish_status(self, status_json):
        return self.publish(self.TOPIC_STATUS, status_json)