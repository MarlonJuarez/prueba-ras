import os
from pymongo import MongoClient
from datetime import datetime
from dotenv import load_dotenv

load_dotenv()

class MongoDBManager:
    def __init__(self):
        self.uri = os.getenv("MONGODB_URI")
        self.db_name = os.getenv("MONGODB_DB")
        
        # CORREGIDO: ACCESS_COLECCION (con doble S)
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
        if not self.TEMPERATURE_COLECTION:
            print("[MongoDB] Error: TEMPERATURE_COLECTION no está configurada en .env")
            return False
        # VALIDACIÓN: No guardar valores None o 0
        if temperature is None or temperature <= 0:
            print(f"[MongoDB] Temperatura inválida, no se guarda: {temperature}")
            return False
        try:
            self.db[self.TEMPERATURE_COLECTION].insert_one({
                "timestamp": datetime.now(),
                "temperature": float(temperature),
                "unit": "celsius"
            })
            return True
        except Exception as e:
            print(f"[MongoDB] Error guardando temperatura: {e}")
            return False
    
    def save_humidity(self, humidity):
        if not self.HUMIDITY_COLECTION:
            print("[MongoDB] Error: HUMIDITY_COLECTION no está configurada en .env")
            return False
        # VALIDACIÓN: No guardar valores None o 0
        if humidity is None or humidity <= 0:
            print(f"[MongoDB] Humedad inválida, no se guarda: {humidity}")
            return False
        try:
            self.db[self.HUMIDITY_COLECTION].insert_one({
                "timestamp": datetime.now(),
                "humidity": float(humidity),
                "unit": "percent"
            })
            return True
        except Exception as e:
            print(f"[MongoDB] Error guardando humedad: {e}")
            return False
    
    def save_door_opened(self):
        try:
            result = self.db[self.ACCESS_COLECCION].insert_one({
                "timestamp": datetime.now(),
                "action": "door_opened"
                # NO incluir duration_open_seconds ni closed_at aquí
            })
            print(f"[MongoDB] Puerta abierta registrada con ID: {result.inserted_id}")
            return result.inserted_id  # Retornar el ID para poder actualizar después
        except Exception as e:
            print(f"[MongoDB] Error guardando apertura de puerta: {e}")
            return None

    def update_door_closed(self, door_open_id=None):
        try:
            # Si se proporciona un ID específico, usarlo
            if door_open_id:
                last_access = self.db[self.ACCESS_COLECCION].find_one({"_id": door_open_id})
            else:
                # Buscar el último registro de puerta abierta SIN closed_at
                last_access = self.db[self.ACCESS_COLECCION].find_one(
                    {
                        "action": "door_opened",
                        "closed_at": {"$exists": False}  # Solo buscar registros sin closed_at
                    },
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
                print(f"[MongoDB] Puerta cerrada. Duración: {int(duration)}s")
                return True
            else:
                print("[MongoDB] No se encontró registro de apertura sin cerrar")
                return False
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
            self.db[self.INTRUSION_COLECTION].insert_one({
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
        try:
            self.db[self.FAN_COLECTION].insert_one({
                "timestamp": start_time,
                "action": "fan_activated",
                "temperature": temperature,
                "duration_seconds": int(duration),
                "deactivated_at": datetime.now()
            })
            return True
        except Exception as e:
            print(f"[MongoDB] Error guardando log de ventilador: {e}")
            return False
    
    def update_system_status(self, status_data):
        try:
            self.db[self.STATUS_COLECTION].update_one(
                {"_id": "current"},
                {"$set": status_data},
                upsert=True
            )
            return True
        except Exception as e:
            print(f"[MongoDB] Error actualizando estado del sistema: {e}")
            return False
