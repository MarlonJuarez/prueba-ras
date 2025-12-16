import os
from pymongo import MongoClient
from datetime import datetime
from dotenv import load_dotenv

load_dotenv()

class MongoDBManager:
    def __init__(self):
        self.uri = os.getenv("MONGODB_URI")
        self.db_name = os.getenv("MONGODB_DB")
        
        self.ACCESS_COLECCION = os.getenv("ACCESS_COLECCION")
        self.STATUS_COLECTION = os.getenv("STATUS_COLECTION")
        self.EVENTS_COLECTION = os.getenv("EVENTS_COLECTION")
        self.FAN_COLECTION = os.getenv("FAN_COLECTION")
        self.HUMIDITY_COLECTION = os.getenv("HUMEDITY_COLECCION")  # Nota: typo en .env pero mantenemos compatibilidad
        self.TEMPERATURE_COLECTION = os.getenv("TEMPERATURE_COLECTION")
        self.INTRUSION_COLECTION = os.getenv("INTRUSION_COLECCION")
        
        self.client = None
        self.db = None
        
    def connect(self):
        print("[MongoDB] Conectando a MongoDB...")
        try:
            self.client = MongoClient(self.uri)
            self.db = self.client[self.db_name]
            print(f"[MongoDB] Conectado a base de datos: {self.db_name}")
            return True
        except Exception as e:
            print(f"[MongoDB] Error al conectar: {e}")
            return False
    
    def disconnect(self):
        if self.client:
            self.client.close()
            print("[MongoDB] Conexión cerrada")
    
    def save_temperature(self, temperature):
        """
        Guarda temperatura en MongoDB
        IMPORTANTE: Valida que temperature NO sea None antes de guardar
        """
        if not self.TEMPERATURE_COLECTION:
            print("[MongoDB] Error: TEMPERATURE_COLECTION no está configurada en .env")
            return False
        
        # VALIDACIÓN CRÍTICA: No guardar si es None
        if temperature is None:
            print("[MongoDB] Error: Intento de guardar temperatura None - RECHAZADO")
            return False
        
        try:
            self.db[self.TEMPERATURE_COLECTION].insert_one({
                "timestamp": datetime.now(),
                "temperature": float(temperature),  # Convertir a float por seguridad
                "unit": "celsius"
            })
            return True
        except Exception as e:
            print(f"[MongoDB] Error guardando temperatura: {e}")
            return False
    
    def save_humidity(self, humidity):
        """
        Guarda humedad en MongoDB
        IMPORTANTE: Valida que humidity NO sea None antes de guardar
        """
        if not self.HUMIDITY_COLECTION:
            print("[MongoDB] Error: HUMIDITY_COLECTION no está configurada en .env")
            return False
        
        # VALIDACIÓN CRÍTICA: No guardar si es None
        if humidity is None:
            print("[MongoDB] Error: Intento de guardar humedad None - RECHAZADO")
            return False
        
        try:
            self.db[self.HUMIDITY_COLECTION].insert_one({
                "timestamp": datetime.now(),
                "humidity": float(humidity),  # Convertir a float por seguridad
                "unit": "percent"
            })
            return True
        except Exception as e:
            print(f"[MongoDB] Error guardando humedad: {e}")
            return False
    
    def save_door_opened(self):
        try:
            self.db[self.ACCESS_COLECCION].insert_one({
                "timestamp": datetime.now(),
                "action": "door_opened"
            })
            return True
        except Exception as e:
            print(f"[MongoDB] Error guardando apertura de puerta: {e}")
            return False
    
    def update_door_closed(self):
        try:
            last_access = self.db[self.ACCESS_COLECCION].find_one(
                {"action": "door_opened"},
                sort=[("timestamp", -1)]
            )
            if last_access:
                duration = (datetime.now() - last_access["timestamp"]).total_seconds()
                self.db[self.ACCESS_COLECCION].update_one(
                    {"_id": last_access["_id"]},
                    {"$set": {
                        "closed_at": datetime.now(),
                        "duration_open_seconds": int(duration)
                    }}
                )
            return True
        except Exception as e:
            print(f"[MongoDB] Error actualizando cierre de puerta: {e}")
            return False
    
    def save_event(self, event_type, description, **kwargs):
        try:
            event = {
                "timestamp": datetime.now(),
                "type": event_type,
                "description": description
            }
            event.update(kwargs)
            self.db[self.EVENTS_COLECTION].insert_one(event)
            return True
        except Exception as e:
            print(f"[MongoDB] Error guardando evento: {e}")
            return False
    
    def save_intrusion(self, door_status, motion_detected, alarm_activated):
        try:
            self.db[self.INTRUSION_COLECCION].insert_one({
                "timestamp": datetime.now(),
                "door_status": door_status,
                "motion_detected": motion_detected,
                "alarm_activated": alarm_activated
            })
            return True
        except Exception as e:
            print(f"[MongoDB] Error guardando intrusión: {e}")
            return False
    
    def save_fan_log(self, start_time, temperature, duration):
        """
        Guarda log del ventilador
        Valida que temperature NO sea None
        """
        if temperature is None:
            print("[MongoDB] Advertencia: Intento de guardar fan_log con temperatura None - usando valor por defecto")
            temperature = 0.0
        
        try:
            self.db[self.FAN_COLECTION].insert_one({
                "timestamp": start_time,
                "action": "fan_activated",
                "temperature": float(temperature),
                "duration_seconds": int(duration),
                "deactivated_at": datetime.now()
            })
            return True
        except Exception as e:
            print(f"[MongoDB] Error guardando log de ventilador: {e}")
            return False
    
    def update_system_status(self, status_data):
        """
        Actualiza el estado general del sistema
        Valida que temperature y humidity NO sean None
        """
        # Validar campos críticos
        if status_data.get("temperature") is None or status_data.get("humidity") is None:
            print("[MongoDB] Error: Intento de actualizar system_status con valores None - RECHAZADO")
            return False
        
        try:
            # Asegurar que los valores sean float
            status_data["temperature"] = float(status_data["temperature"])
            status_data["humidity"] = float(status_data["humidity"])
            
            self.db[self.STATUS_COLECTION].update_one(
                {"_id": "current"},
                {"$set": status_data},
                upsert=True
            )
            return True
        except Exception as e:
            print(f"[MongoDB] Error actualizando estado del sistema: {e}")
            return False